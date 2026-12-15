"""Private two-command scan benchmark: build sees PDF only, score sees reference later."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import cv2
import numpy as np
import pymupdf
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from city_plans import index_pdf
from raster import extract
from raster_benchmark import score as wall_score, draw_overlay, passes
from raster_house import (assemble, measured_openings, perpendicular_swings, prune_scan_artifacts, recover_clear_scan_bands,
                          recover_scan_partition, recover_scan_compartments, scan_bands, scanned_swing,
                          split_scan_rooms, staggered_scan_swings, stitch_scan_bands)
from raster_plan import (_plan_regions, confirm_scan_resize, dominant_plan_runs, metric_scale,
                         ocr, printed_scales, read_wall_runs, wall_ink)
from round import dump, read, sha


def normalize_label(text):
    return re.sub(r'(?<=[A-Z])(?=\d)', ' ', ' '.join(text.upper().strip(' .:').split()))


def room_labels(lines):
    from parse_plan_pdf import classify_room
    from room_audit import OUTDOOR
    lines = [(normalize_label(t), b) for t,b in lines]
    combined = []
    for text, (a,b,c,d) in lines:
        if text != 'RETREAT' or c-a < d-b:
            continue
        peers = [(u,v,w,z) for s,(u,v,w,z) in lines if s == "OWNER'S" and
                 -.12*(d-b) <= b-z <= 1.5*(d-b) and min(c,w)-max(a,u) >= .75*(c-a)]
        if len(peers)==1:
            u,v,w,_ = peers[0]
            combined.append(("OWNER'S RETREAT",[min(a,u),v,max(c,w),d]))
    labels = []
    for text, (a,b,c,d) in lines + combined:
        if (c-a < d-b and text != "OWNER'S RETREAT") or len(text)>20 or OUTDOOR.search(text) or re.search(
                r'\b(?:GARAGE ENTRY|DOOR|STAIRS|SHOWER|THRESHOLD|OPTION|AREA|DATA|SEE)\b',text):
            continue
        kind = ('bedroom' if text == "OWNER'S RETREAT" else 'closet' if re.fullmatch(r'1\s*R\s*1\s*S|[2-6]\s+SH(?:ELVE|LV)S',text)
                else 'powder' if text=='PWDR' else classify_room(text))
        if kind and (re.fullmatch(r"[A-Z][A-Z0-9 .'/&-]+",text) or kind=='closet' and text[0].isdigit()):
            labels.append(dict(text=text,name=kind,at=[(a+c)/2,(b+d)/2],bbox_px=[a,b,c,d]))
    return labels


def reconcile_scan_labels(labels, ppf):
    result=[]
    for label in labels:
        text=label['text']
        canonical=re.sub(r'^(?:BEDRM|BDRM)\b', 'BEDROOM', text)
        display=re.sub(r"(?<=')S\b", 's', canonical.title())
        if any(l['display_name']==display and
               np.linalg.norm(np.subtract(l['at'], label['at']))<.95*ppf for l in result):
            continue
        result.append(label | dict(display_name=display))
    return result


def sheet_candidate(lines):
    from city_plans import LEVEL, classify
    texts = [normalize_label(t) for t,_ in lines]
    if any(re.fullmatch(r'(?:FLOOR|ROOF|WALL) FRAMING(?: PLAN)?',t) for t in texts):
        return None
    if any(re.fullmatch(r'(?:[A-Z0-9-]+ )?(?:ROOF|FRAMING|ELECTRICAL|SITE|FOUNDATION|BRACING|REFLECTED CEILING|LIGHTING|PLUMBING)(?: [A-Z]+){0,3} PLAN(?:S)?(?: [A-Z0-9]+)?',t) or
           re.fullmatch(r'(?:[A-Z]+ )?(?:ELEVATIONS?|SECTIONS?|SHEET INDEX)', t) for t in texts):
        return None
    titles = [t for t in texts if re.fullmatch(rf'{LEVEL} FLOOR(?: ["“][A-Z0-9]+["”])?',t)]
    evidence = classify('\n'.join(t if not re.fullmatch(rf'{LEVEL} FLOOR',t) else t+' PLAN'
                                  for t in titles+texts),False)
    labels = {normalize_label(t) for t,b in lines if room_labels([(t,[0,0,100,10])])}
    if evidence['kind'] != 'floor_plan' or len(labels)<2:
        return None
    return dict(title=evidence['title'],level=evidence['level'],room_label_count=len(labels),
                plan_sheet_id=any(re.fullmatch(r'(?:PLN[- ]?\d+|A\s*[12](?:\.\d+)?)',t.replace('PLN ','PLN')) for t in texts))


def room_match(truth, predicted):
    """One-to-one IoU matches. Spurious cells and misses stay in the denominator."""
    options = []
    for i,a in enumerate(truth):
        for j,b in enumerate(predicted):
            if not a.is_valid or not b.is_valid or not a.intersects(b):
                continue
            overlap = a.intersection(b).area
            iou = overlap/(a.area+b.area-overlap) if a.area+b.area>overlap else 0
            if iou >= .5:
                options.append((iou,i,j))
    used_truth, used_predictions, matches = set(), set(), []
    for iou,i,j in sorted(options,reverse=True):
        if i not in used_truth and j not in used_predictions:
            used_truth.add(i); used_predictions.add(j)
            matches.append(dict(reference=i,predicted=j,iou=iou,area_error_pct=100*(predicted[j].area/truth[i].area-1)))
    return matches


def scan_page(page):
    rect=page.rect
    return max(((rect & pymupdf.Rect(i['bbox'])).get_area()/rect.get_area()
                for i in page.get_image_info()), default=0) >= .9


def render(page, zoom, angle=0):
    pix=page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom).prerotate(angle),colorspace=pymupdf.csGRAY)
    return np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)


def native_ocr(scratch):
    if sys.platform!='darwin' or not shutil.which('swiftc'):
        return None
    binary=scratch/'scan-ocr'
    try:
        subprocess.run(['swiftc','-O',str(Path(__file__).with_name('scan_ocr.swift')),'-o',str(binary)],
                       capture_output=True,check=True,timeout=60)
    except (OSError,subprocess.SubprocessError):
        return None
    return binary


def local_read(images, native, scratch):
    if native is None:
        return [list(ocr(g,'tesseract',min_conf=25)) for g in images]
    paths=[]
    for i,g in enumerate(images):
        path=scratch/f'ocr{i}.png'
        if not cv2.imwrite(str(path),g):
            raise OSError('Cannot write local OCR raster')
        paths.append(str(path))
    proc=subprocess.run([str(native),*paths],capture_output=True,text=True,check=True,timeout=90)
    rows=proc.stdout.splitlines()
    if len(rows)!=len(paths):
        raise ValueError('Incomplete OCR output')
    return [[(x['text'],x['box']) for x in json.loads(line)] for line in rows]


def site_footprint(lines):
    """Only a labeled building footprint, not living area, lot area or coverage %."""
    pattern = re.compile(r'^\s*(?:TOTAL\s+)?BUILDING FOOTPRINT\s*[:=]?\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(?:S\.?F\.?|SQ\.?\s*FT\.?)\s*$',re.I)
    values = {float(m[1].replace(',','')) for t,_ in lines if (m:=pattern.fullmatch(t))}
    return next(iter(values)) if len(values)==1 and min(values)>0 else None


def discover(doc, native, scratch, deadline=float("inf")):
    from raster import deskew
    candidates=[]; audit=[]
    for page in doc:
        if time.monotonic()>=deadline:
            audit.append(dict(page=page.number+1, reason="Discovery time budget exhausted"))
            return [],audit
        if not scan_page(page):
            continue
        zoom=min(4,3900/max(page.rect.width,page.rect.height))
        gray,_=deskew(render(page,zoom))
        # Vision reads mixed orientations. On the portable path try both sheet axes.
        frames=[gray] if native else [gray,cv2.rotate(gray,cv2.ROTATE_90_CLOCKWISE)]
        try:
            readings=local_read(frames,native,scratch)
        except (OSError,subprocess.SubprocessError) as exc:
            audit.append(dict(page=page.number+1,reason=type(exc).__name__))
            continue
        evidence=[(k*90,row) for k,lines in enumerate(readings) if (row:=sheet_candidate(lines))]
        if evidence:
            angle,row=max(evidence,key=lambda v:v[1]['room_label_count'])
            candidates.append(dict(row,page=page.number+1,ocr_rotation=angle))
        from city_plans import classify
        areas = [site_footprint(lines) for lines in readings
                 if classify('\n'.join(t for t,_ in lines),False)['kind']=='site_plan']
        audit.append(dict(page=page.number+1,candidates=evidence,site_areas_sf=[a for a in areas if a is not None]))
    # Do not silently choose between competing sheets for the same level.
    by_level=defaultdict(list)
    for sheet in candidates:
        by_level[sheet['level']].append(sheet)
    selected=[]
    for group in by_level.values():
        best=[s for s in group if s['plan_sheet_id']] or group
        if len(best)==1:
            selected.extend(best)
    areas={area for row in audit for area in row.get('site_areas_sf',[])}
    if len(areas)==1:
        for sheet in selected:
            if sheet['level']==1:
                sheet['site_area_sf']=next(iter(areas))
    return sorted(selected,key=lambda s:s['page']),audit


def scan_model(page, sheet, out, native, scratch):
    from raster import deskew
    zoom = min(5, 6100/max(page.rect.width,page.rect.height))
    rotation = sheet.get('ocr_rotation') or 0
    gray,angle = deskew(render(page,zoom,rotation))
    h,w = gray.shape
    clockwise = cv2.rotate(gray,cv2.ROTATE_90_CLOCKWISE)
    counter = cv2.rotate(gray,cv2.ROTATE_90_COUNTERCLOCKWISE)
    readings = local_read([gray,clockwise,counter],native,scratch)
    upright, cw, ccw = readings
    rotations = [lambda b:b, lambda b:[b[1],h-b[2],b[3],h-b[0]],
                 lambda b:[w-b[3],b[0],w-b[1],b[2]]]
    lines = [(t,convert(b)) for group,convert in zip(readings,rotations) for t,b in group]
    stated = printed_scales(lines,(page.rect.width/72,page.rect.height/72))
    ppf = (stated[0] if len(stated)==1 else 9)*zoom
    # Keep the detector prior fixed until both axes pass. Read dimensions again
    # in crops around the wall network; full-sheet OCR omits small callouts.
    coarse_runs = dominant_plan_runs(read_wall_runs(gray,ppf),ppf)
    dimension_frames=[]
    for x0,y0,x1,y1 in _plan_regions(coarse_runs,ppf):
        pad=round(8*ppf)
        x,y=max(0,round(x0)-pad),max(0,round(y0)-pad)
        X,Y=min(w,round(x1)+pad),min(h,round(y1)+pad)
        roi=gray[y:Y,x:X]
        if min(roi.shape)<32:
            continue
        dimension_frames.extend([(0,x,y,roi), (1,h-Y,x,cv2.rotate(roi,cv2.ROTATE_90_CLOCKWISE)),
                                 (2,y,w-X,cv2.rotate(roi,cv2.ROTATE_90_COUNTERCLOCKWISE))])
    if dimension_frames:
        cropped=local_read([f[-1] for f in dimension_frames],native,scratch)
        for (j,x,y,_),group in zip(dimension_frames,cropped):
            readings[j].extend((t,[a+x,b+y,c+x,d+y]) for t,(a,b,c,d) in group)
    ink = wall_ink(gray)
    scale = metric_scale(gray,ink,upright,stated,zoom,'tesseract',vertical_readings=(cw,ccw))
    if scale['status']!='PASS':
        legacy = scale
        scale = metric_scale(gray,ink,upright,stated,zoom,'tesseract',vertical_readings=(cw,ccw),scanned=True)
        scale['legacy_line_end_controls'] = legacy.get('controls', [])
        # A second reader can supply missing stations, not override an
        # already witnessed contradiction in the first read.
        if scale['status']=='PASS' and legacy.get('agreement_spread_pct',0)>1:
            scale = legacy | dict(retry=scale)
    ppf = scale.get('px_per_ft') or ppf
    # Reconcile duplicate readouts in the same position, not different rooms with the same name.
    labels=[]
    for group,convert in zip(readings,rotations):
        for label in room_labels(group):
            a,b,c,d=convert(label['bbox_px']); at=[(a+c)/2,(b+d)/2]
            if not any(l['text']==label['text'] and np.linalg.norm(np.subtract(l['at'],at))<.4*ppf for l in labels):
                labels.append(label | dict(at=at,bbox_px=[a,b,c,d]))
    # Keep wall segmentation on its existing render budget. Higher-resolution OCR
    # must not change the wall detector's sampling or reported calibration frame.
    wall_zoom=min(300/72,5500/max(page.rect.width,page.rect.height),zoom)
    if wall_zoom!=zoom:
        wall_gray,wall_angle=deskew(render(page,wall_zoom,rotation))
        wh,ww=wall_gray.shape
        t=cv2.invertAffineTransform(frame([w,h],angle))
        s=frame([ww,wh],wall_angle)
        def convert_point(p):
            xy=t@[*p,1]*wall_zoom/zoom
            return (s@[*xy,1]).tolist()
        for label in labels:
            label['at']=convert_point(label['at'])
            a,b,c,d=label['bbox_px']
            coords=[convert_point((x,y)) for x in (a,c) for y in (b,d)]
            xs,ys=zip(*coords)
            label['bbox_px']=[min(xs),min(ys),max(xs),max(ys)]
        detector_ppf=ppf*wall_zoom/zoom
        gray=wall_gray
    else:
        ww,wh,wall_angle,detector_ppf=w,h,angle,ppf
    runs = dominant_plan_runs(read_wall_runs(gray,detector_ppf,[l['at'] for l in labels]),detector_ppf)
    # A region crop reduces competition from schedules and notes during OCR.
    for x0,y0,x1,y1 in _plan_regions(runs,detector_ppf):
        pad=round(2*detector_ppf)
        a,b=max(0,round(x0)-pad),max(0,round(y0)-pad)
        c,d=min(ww,round(x1)+pad),min(wh,round(y1)+pad)
        roi=gray[b:d,a:c]
        if not roi.size:
            continue
        try:
            cropped=local_read([roi,cv2.rotate(roi,cv2.ROTATE_90_CLOCKWISE)],native,scratch)
        except (OSError,subprocess.SubprocessError):
            continue
        for j,group in enumerate(cropped):
            for label in room_labels(group):
                x,y,z,t=label['bbox_px']
                box=[x+a,y+b,z+a,t+b] if j==0 else [y+a,d-z,t+a,d-x]
                at=[(box[0]+box[2])/2,(box[1]+box[3])/2]
                if not any(l['text']==label['text'] and np.linalg.norm(np.subtract(l['at'],at))<.9*detector_ppf for l in labels):
                    labels.append(label | dict(at=at,bbox_px=box))
    labels = reconcile_scan_labels(labels,detector_ppf)
    storage_marks = [l for l in labels if l['name'] in {'closet','powder'}]
    labels = [l for l in labels if l not in storage_marks]
    raw_runs = runs
    runs = stitch_scan_bands(scan_bands(gray,runs),detector_ppf)
    result = assemble(gray,runs,detector_ppf,[l['at'] for l in labels],allow_swing=True,scan_repairs=True,
                      site_area_sf=sheet.get('site_area_sf') if scale['status']=='PASS' else None)
    if result is None:
        # Some drawings use white-core structural walls. Never sacrifice a
        # supported closed shell simply to prune candidates.
        result = assemble(gray,raw_runs,detector_ppf,[l['at'] for l in labels],allow_swing=True,scan_repairs=True,
                          site_area_sf=sheet.get('site_area_sf') if scale['status']=='PASS' else None)
        if result is not None:
            runs = raw_runs
    result = split_scan_rooms(result,gray,runs,detector_ppf,labels)
    result, runs = recover_scan_partition(result,gray,runs,detector_ppf,labels)
    result = split_scan_rooms(result,gray,runs,detector_ppf,labels,circulation=True)
    result, runs = recover_scan_compartments(result,gray,runs,raw_runs,detector_ppf,storage_marks)
    if result:
        labels += [l for l in storage_marks if any(c.covers(Point(l['at'])) and
                   6<=c.area/detector_ppf**2<=65 and not any(c.covers(Point(q['at'])) for q in labels)
                   for c in result['cells'])]
    unpruned = runs
    recovered = recover_clear_scan_bands(gray,runs,raw_runs,detector_ppf) if result else []
    runs = [*prune_scan_artifacts(runs,detector_ppf,topology=result),*recovered] if result else runs
    if result:
        # A detached porch post or dimension network outside the closed shell
        # is not part of the floor's wall inventory. Keep the unfiltered input
        # in the evidence record.
        from shapely.geometry import LineString
        envelope = result['shell'].buffer(.08*detector_ppf)
        def inside(run):
            ax,a,b,m,_=run
            line=LineString([(m,a),(m,b)] if ax else [(a,m),(b,m)])
            return envelope.intersection(line).length>=.85*line.length
        runs = [r for r in runs if inside(r)]
    def ring(poly):
        return list(poly.exterior.coords)[:-1]
    cells = []
    if result:
        for poly in result['cells']:
            cells.append(dict(poly=ring(poly),holes=[list(r.coords) for r in poly.interiors],
                              circulation_candidate=any(poly.equals(c) for c in result.get('circulation', [])),
                              labels=list(dict.fromkeys(l['text'] for l in labels if poly.covers(Point(l['at']))))))
    bridges = result['bridges'] if result else []
    model=dict(runs=runs,raw_runs=raw_runs,pruned_runs=[r for r in unpruned if r not in runs],outline=ring(result['shell']) if result else [],cells=cells,labels=labels,
               virtual_seals=bridges, swing_seals=door_swings(gray, bridges, detector_ppf), topology_px_per_ft_prior=detector_ppf)
    model['supplemental_swing_seals'] = supplemental_swings(gray, model, detector_ppf)
    model['measured_openings'] = list(measured_openings(gray, runs, detector_ppf)) if cells else []
    image=f'raster-p{sheet["page"]}.png'
    if not cv2.imwrite(str(out/image),gray):
        raise OSError('Cannot save wall raster')
    scale['measurement_zoom']=zoom
    scale['measurement_deskew_deg']=angle
    scale['measurement_size_px']=[w,h]
    scale['floor_frame_px_per_ft']=detector_ppf if scale['status']=='PASS' else None
    meta=dict(image=image, zoom=wall_zoom, rotation=rotation, deskew_deg=wall_angle,size_px=[ww,wh],
              scale_control=scale, scale_verified=scale['status']=='PASS',status='READ',
              printed_scale_candidates_ppf=stated)
    return model,meta


def door_swings(gray, seals, ppf):
    return [r for r in set(map(tuple,seals)) if 1.9*ppf <= r[2]-r[1] <= 5*ppf
            and scanned_swing(gray,*r[:4],ppf)]


def supplemental_swings(gray, model, ppf):
    """Reuse the crossing-wall swing detector on exported wall ends.

    Topology-only junctions can consume the endpoints before the first swing
    search. Recheck the actual retained bands, not all raw OCR/ink candidates.
    """
    if not model['cells']:
        return []
    runs = model['runs']
    return sorted(set(perpendicular_swings(gray, runs, ppf)) |
                  set(staggered_scan_swings(gray, runs, ppf)))


def metric_floor(model, meta):
    scale=meta['scale_control']
    if scale['status']!='PASS' or not model['outline'] or not model['cells']:
        return None
    ppf=scale.get('floor_frame_px_per_ft',scale['px_per_ft'])
    page=meta['page']
    from shapely.geometry import LineString, Polygon
    area=meta.get('site_area_sf')
    if area is not None and (not np.isfinite(area) or area<=0 or
                             abs(Polygon(model['outline']).area/(ppf**2*area)-1)>.15):
        return None
    def xy(p):
        return [round(p[0]/ppf,5),round(-p[1]/ppf,5)]
    def ring(points):
        return [xy(p) for p in points]
    shell=Polygon(model['outline'])
    walls=[]
    for axis,a,b,m,t in model['runs']:
        u,v=((m,a),(m,b)) if axis else ((a,m),(b,m))
        line=LineString([u,v]); overlap=shell.intersection(line).length
        if overlap < .85*line.length:
            continue
        outside=shell.boundary.buffer(t*.75).intersection(line).length > .5*line.length
        walls.append(dict(id=f'sw{page}_{len(walls)}',a=xy(u),b=xy(v),t=t/ppf,
                          exterior=outside,src=f'raster:p{page}:wall-band'))
    names={l['text']:l['name'] for l in model['labels']}
    display={l['text']:l.get('display_name',l['text'].title()) for l in model['labels']}
    rooms=[dict(id=f'sr{page}_{i}',poly=ring(c['poly']),holes=[ring(h) for h in c['holes']],
                labels=c['labels'],display_name=' / '.join(display[l] for l in c['labels']) or None,
                circulation_candidate=c.get('circulation_candidate',False),
                uses=sorted(kinds:={names[l] for l in c['labels']}),
                name=next(iter(kinds)) if len(kinds)==1 else
                     'living' if 'living' in kinds and kinds<={'living','kitchen','hall'} else 'other',
                area_sf=round(Polygon(c['poly'],c['holes']).area/ppf**2,2),src=f'raster:p{page}:cell')
           for i,c in enumerate(model['cells'])]
    from raster_house import band
    cells = [Polygon(c['poly'],c['holes']) for c in model['cells']]
    solids = [band(r) for r in model['runs']]
    openings = []
    native = set(map(tuple, model.get('native_swing_seals', [])))
    raster = set(map(tuple, model.get('swing_seals', [])))
    supplemental = set(map(tuple, model.get('supplemental_swing_seals', [])))
    swing = [(r,'swing-and-jamb-gap') for r in
             [*sorted(native), *sorted(raster-native), *sorted(supplemental-native-raster)]]
    wide = [(tuple(row[:5]),row[5]) for row in model.get('measured_openings', [])]
    for r, style in [*wide, *swing]:
        axis,a,b,m,t = r
        if not 1.9 <= (b-a)/ppf <= (5 if style=='swing-and-jamb-gap' else 10):
            continue
        u,v=((m,a),(m,b)) if axis else ((a,m),(b,m))
        if not shell.buffer(-.12*ppf).covers(LineString([u,v]).interpolate(.5,normalized=True)):
            continue
        aperture = band((axis,a+.18*ppf,b-.18*ppf,m,t*.65))
        if any(aperture.intersection(s).area > .08*aperture.area for s in solids):
            continue
        sides=[]
        depths=[]
        for sign in (-1,1):
            hits=[]
            for depth in (.18,.30,.45,.60,.75,.90):
                probe=band((axis,a,b,m+sign*(t/2+depth*ppf),.15*ppf))
                hits=[i for i,c in enumerate(cells) if probe.intersection(c).area>.25*probe.area]
                if hits:
                    break
            sides.append(hits)
            depths.append(depth)
        if any(len(s)!=1 for s in sides) or sides[0]==sides[1]:
            continue
        threshold = None
        if max(depths)>.18:
            # Reach the existing floor on both sides without extending the
            # jamb span or crossing a second wall in the center of the gap.
            extension = 2*(max(depths)+.08)
            crossing = band((axis,a+.25*(b-a),b-.25*(b-a),m,t+extension*ppf))
            if not shell.covers(crossing) or any(crossing.intersection(s).area>1e-6 for s in solids):
                continue
            threshold = dict(threshold_extension_ft=extension)
        if any(band(r).intersection(s).area>.25*band(r).area for s in solids[len(model['runs']):]):
            continue
        wall=f'sp{page}_{len(openings)}'
        src=f'pdf:p{page}:{style}'
        walls.append(dict(id=wall,a=xy(u),b=xy(v),t=t/ppf,exterior=False,src=src))
        openings.append(dict(wall=wall,kind='opening',at=0,width=(b-a)/ppf,src=src,**(threshold or {})))
        solids.append(band(r))
    from floor_support import complete_support
    level=meta.get('level')
    floor=dict(raster_page=page,level=level-1 if level is not None else None,z=None,ceiling=None,
               outline=ring(model['outline']),rooms=rooms,walls=walls,openings=openings,stairs=[],fixtures=[],
               **{key:[v | dict(poly=ring(v['poly']),holes=[ring(h) for h in v.get('holes',[])])
                       for v in model.get(key,[])] for key in ('floor_voids','circulation_traces')},
               labels=[dict(text=l['text'],name=l['name'],display_name=display[l['text']],at=xy(l['at'])) for l in model['labels']],
               registration_src='unregistered raster page',boundary_status='provisional scan topology; seals are virtual')
    return floor | complete_support(floor)


def automatic_build(pdf, out, pages):
    start=time.monotonic()
    out.mkdir(mode=0o700,parents=True)
    source=sha(pdf)
    sheets=[]; audit=[]; floors=[]; models=[]
    with TemporaryDirectory() as temp, pymupdf.open(pdf) as doc:
        scratch=Path(temp); native=None
        if sys.platform=='darwin' and shutil.which('swiftc'):
            native=scratch/'scan-ocr'
            try:
                subprocess.run(['swiftc','-O',str(Path(__file__).with_name('scan_ocr.swift')),'-o',str(native)],
                               capture_output=True,check=True,timeout=60)
            except (OSError,subprocess.SubprocessError):
                native=None
        if not pages:
            pages,audit=discover(doc,native,scratch)
        for sheet in pages:
            if not 1<=sheet['page']<=len(doc):
                raise ValueError('Page number outside the PDF')
            page=doc[sheet['page']-1]
            if not scan_page(page):
                raise ValueError('Not a page-dominant scan')
            try:
                model,meta=scan_model(page,sheet,out,native,scratch)
            except (OSError,subprocess.SubprocessError) as exc:
                sheets.append(sheet | dict(status='UNKNOWN',reason=type(exc).__name__))
                continue
            name=f'page-{sheet["page"]}-pixel-model.json'
            dump(out/name,model)
            meta=sheet | meta | dict(pixel_model=name,pixel_model_sha256=sha(out/name),page_rect=list(page.rect))
            sheets.append(meta)
            models.append((model,meta))
    if len(models)==len(sheets) and len({m.get('level') for _,m in models})==len(models):
        scales=confirm_scan_resize([meta['scale_control'] for _,meta in models])
        for (_,meta),scale in zip(models,scales):
            if scale.get('resize_ratio'):
                scale['floor_frame_px_per_ft']=scale['px_per_ft']*meta['zoom']/scale['measurement_zoom']
                meta.update(scale_control=scale,scale_verified=True)
    for model,meta in models:
        if (floor:=metric_floor(model,meta)) and floor['walls'] and any(c['labels'] for c in floor['rooms']):
            meta['metric_floor']=f'page-{meta["page"]}-metric.json'
            dump(out/meta['metric_floor'],floor)
            floors.append(floor)
    if sha(pdf)!=source:
        raise ValueError('Source changed during build')
    if floors and len(floors)==len(sheets):
        dump(out/'house.json',dict(source_sha256=source,floors=floors,units_per_ft=12,
                                  raster_local_only=True,release_ready=False))
    dump(out/'automatic.json',dict(provenance='automatic (scan only)',source_sha256=source,sheets=sheets,
                                  discovery=audit,ocr_backend='apple_vision' if native else 'tesseract',
                                  elapsed_s=round(time.monotonic()-start,2),release_ready=False))


def build(pdf, out, pages, baseline):
    if not baseline:
        return automatic_build(pdf,out,pages)
    start = time.monotonic()
    out.mkdir(mode=0o700, parents=True)
    if not pages:
        pages = [s for s in index_pdf(pdf, ocr=True) if s['kind']=='floor_plan']
    sheets = []
    with pymupdf.open(pdf) as doc:
        for sheet in pages:
            page = doc[sheet['page']-1]
            if max(((page.rect & pymupdf.Rect(i['bbox'])).get_area()/page.rect.get_area()
                    for i in page.get_image_info()), default=0) < .9:
                raise ValueError('Not a page-dominant scan')
            meta = extract(page, sheet, out, paired=True, unscaled_diagnostics=True,
                           correct_tilt=False)
            if not meta.get('diagnostics'):
                sheets.append(meta)
                continue
            evidence = read(out/meta['diagnostics'])
            runs = evidence['runs']
            gray = cv2.imread(str(out/meta['image']), cv2.IMREAD_GRAYSCALE)
            ppf = evidence['detector_prior_pt_per_ft']*meta['zoom']
            proposal = assemble(gray, runs, ppf, [])
            from reviewed_raster import room_lines
            from parse_plan_pdf import classify_room
            labels = []
            for text, (a,b,c,d) in room_lines(list(ocr(gray,'tesseract',min_conf=24))):
                text = text.upper().rstrip('.').replace('BATH2','BATH 2')
                if (classify_room(text) or text=="OWNER'S RETREAT") and len(text)<=16:
                    labels.append(dict(text=text, at=[(a+c)/2,(b+d)/2]))
            def ring(poly):
                return list(poly.exterior.coords)[:-1]
            pixel_model = dict(runs=runs, outline=ring(proposal['shell']) if proposal else [],
                               cells=[dict(poly=ring(p), holes=[list(h.coords) for h in p.interiors],
                                           labels=[l['text'] for l in labels if p.covers(Point(l['at']))])
                                      for p in proposal['cells']] if proposal else [], labels=labels)
            name = f'page-{sheet["page"]}-pixel-model.json'
            dump(out/name, pixel_model)
            sheets.append(meta | dict(pixel_model=name, pixel_model_sha256=sha(out/name), page_rect=list(page.rect)))
    dump(out/'automatic.json', dict(provenance='automatic (scan only)', source_sha256=sha(pdf), sheets=sheets,
                                   baseline_without_scan_fixes=baseline, elapsed_s=round(time.monotonic()-start,2),
                                   release_ready=False))


def frame(shape, angle):
    w,h = shape
    return cv2.getRotationMatrix2D((w/2,h/2),angle,1)


def compare(out, guide, checks, reference, result):
    from shapely.geometry import Polygon
    manifest, key, control, ref = map(read, (out/'automatic.json', guide, checks, reference))
    digest = manifest['source_sha256']
    if not (key['sha256']==control['sha256']==ref['source_sha256']==digest and ref.get('reviewed_scan')
            and manifest['provenance']=='automatic (scan only)'):
        raise ValueError('Provenance or PDF mismatch')
    from reviewed_raster import calibrate, register_spans
    ppf = calibrate(key['ground_controls'])
    factor,upper_offset,_ = register_spans(key['fit_corners'],ppf)
    result.mkdir(mode=0o700, parents=True)
    sheets={s['page']:s for s in manifest['sheets']}
    rows=[]
    for level, spec in enumerate(key['floors']):
        page=spec['page']; meta=sheets.get(page,{})
        r = dict(page=page, scale_verified=meta.get('scale_verified',False), passed=False,
                 reference_rooms=len(ref['floors'][level]['rooms']), automatic_rooms=0,
                 exterior_closed=False, labels=[])
        manual_ppf=ppf/(factor if level else 1)
        truth=spec['shell_bands']+spec['interior_bands']
        if not meta.get('pixel_model'):
            rows.append(r | wall_score(truth,[],manual_ppf)); continue
        path=out/meta['pixel_model']
        if sha(path)!=meta['pixel_model_sha256']:
            raise ValueError('Automatic output changed after build')
        auto=read(path)
        # Undo our pixel normalization and replay the original reference image
        # transform. This is frame conversion, never fit against wall geometry.
        z=meta['zoom']; rz=spec['dpi']/72
        clip=pymupdf.Rect(spec['clip'])*pymupdf.Matrix(rz,rz)
        ci=clip.irect
        bounds=pymupdf.Rect(meta['page_rect'])*pymupdf.Matrix(z,z).prerotate(meta['rotation'])
        offset=np.array([bounds.irect.x0,bounds.irect.y0]); transform=pymupdf.Matrix(z,z).prerotate(meta['rotation'])
        a=cv2.invertAffineTransform(frame(meta['size_px'],meta['deskew_deg']))
        b=frame([ci.width,ci.height],spec['deskew'])
        def to_ref(xy):
            raw=pymupdf.Point(*(a@[*xy,1]+offset))*~transform
            x,y=b@[raw.x*rz-ci.x0,raw.y*rz-ci.y0,1]
            return (ci.height-1-y,x)
        found=[]
        for axis,l,h,m,t in auto['runs']:
            ends=[to_ref((m,v) if axis else (v,m)) for v in (l,h)]
            ax=1-axis if meta['rotation']%180==0 else axis
            found.append((ax,*sorted(v[ax] for v in ends),sum(v[1-ax] for v in ends)/2,t*rz/z))
        metrics=wall_score(truth,found,manual_ppf)
        draw_overlay(cv2.imread(str(out/meta['image']),0), [], auto['runs'], result/f'p{page}-walls.png')
        cells=[Polygon([to_ref(p) for p in c['poly']],[[to_ref(p) for p in h] for h in c['holes']]) for c in auto['cells']]
        for mark in (c for c in control['rooms'] if c['level']==level):
            hit=[i for i,p in enumerate(cells) if p.covers(Point(mark['at']))]
            seen=any(l['text']==mark['label'] and Point(to_ref(l['at'])).distance(Point(mark['at']))<=2*manual_ppf
                     for l in auto['labels'])
            r['labels'].append(dict(label=mark['label'], ocr_near_anchor=seen,
                                    assigned=len(hit)==1 and mark['label'] in auto['cells'][hit[0]]['labels']))
        shell=Polygon([to_ref(p) for p in auto['outline']])
        # Pixel footprint IoU against the hand-traced topology model.
        origin=np.asarray(key['fit_corners'][0][0]); off=upper_offset if level else 0
        fac=factor if level else 1
        def ref_xy(p):
            return (np.asarray([p[0],-p[1]])*ppf*fac+origin-off)/fac
        ref_shell=Polygon([ref_xy(p) for p in ref['floors'][level]['outline']])
        iou=shell.intersection(ref_shell).area/shell.union(ref_shell).area if shell.is_valid else 0
        ref_rooms=[Polygon([ref_xy(p) for p in room['poly']],
                           [[ref_xy(p) for p in h] for h in room.get('holes',[])])
                   for room in ref['floors'][level]['rooms']]
        matches=room_match(ref_rooms,cells)
        dims=[]
        for span in control['dimensions']:
            if span['level']==level:
                calibration=meta.get('scale_control',{})
                measured=calibration.get('px_per_ft')
                scale_zoom=calibration.get('measurement_zoom',z)
                dims.append(dict(axis=span['axis'],reference_ft=span['ft'],
                    error_in=abs(abs(span['ticks'][1]-span['ticks'][0])*scale_zoom/rz/measured-span['ft'])*12 if measured else None))
        matched={m['predicted']:m['reference'] for m in matches}
        marks=[c for c in control['rooms'] if c['level']==level]
        for mark,label_result in zip(marks,r['labels']):
            point=Point(mark['at'])
            predicted_hits=[i for i,p in enumerate(cells) if p.covers(point)]
            reference_hits=[i for i,p in enumerate(ref_rooms) if p.covers(point)]
            label_result['inside_cell']=label_result['assigned']
            label_result['assigned']=(label_result['inside_cell'] and len(reference_hits)==1 and
                                      matched.get(predicted_hits[0])==reference_hits[0] and
                                      len(set(auto['cells'][predicted_hits[0]]['labels']) &
                                          {m['label'] for m in marks if not ref_rooms[reference_hits[0]].covers(Point(m['at']))})==0)
        rows.append(r | metrics | dict(exterior_closed=bool(auto['outline']), footprint_iou=iou,
                    automatic_rooms=len(cells), matched_rooms=len(matches), room_matches=matches,
                    dimension_holdouts=dims, predicted_bands=len(found), reference_bands=len(truth),
                    passed=bool(meta.get('scale_verified') and passes(metrics) and iou>=.90 and
                                len(matches)==len(ref_rooms)==len(cells) and
                                r['labels'] and all(m['assigned'] for m in r['labels']))))
    dump(result/'score.json',dict(provenance='automatic (scan only)', reference_provenance='reference (hand-traced)',
                                 source_sha256=digest, output_sha256=sha(out/'automatic.json'),
                                 reference_sha256=sha(reference), guide_sha256=sha(guide), controls_sha256=sha(checks),
                                 automatic_house_pass=False, sheets=rows, elapsed_s=manifest['elapsed_s']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    b=commands.add_parser('build'); b.add_argument('pdf',type=Path); b.add_argument('out',type=Path)
    b.add_argument('--pages',nargs='+',type=int,help='Sheet numbers only; omit for source-only discovery')
    b.add_argument('--baseline',action='store_true',help='Same pixel diagnostics with deskew disabled')
    s=commands.add_parser('score')
    for arg in ('out','guide','checks','reference','result'):
        s.add_argument(arg,type=Path)
    a=parser.parse_args()
    if a.command=='build':
        build(a.pdf,a.out,[dict(page=n,level=i) for i,n in enumerate(a.pages,1)] if a.pages else [],a.baseline)
    else:
        compare(a.out,a.guide,a.checks,a.reference,a.result)


if __name__=='__main__':
    main()
