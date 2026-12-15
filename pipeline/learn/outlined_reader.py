"""Private floor reconstruction from native CAD geometry and rotated OCR."""
import hashlib
import json
import re
from statistics import median

import cv2
import numpy as np
import pymupdf
from shapely.geometry import Point

from outlined_plan import VectorInk, marked_dimensions, scale_from_controls
from raster_house import (assemble, measured_openings, perpendicular_swings, staggered_scan_swings,
                          prune_scan_artifacts, scanned_swing, stitch_scan_bands)
from raster_plan import _tread_bands, printed_scales
from scan_answer_key import door_swings, local_read, metric_floor, room_labels


def render(page, zoom, clip=None):
    pix=page.get_pixmap(matrix=pymupdf.Matrix(zoom,zoom),clip=clip,colorspace=pymupdf.csGRAY)
    return np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width),(pix.x,pix.y)


def read_frames(gray, offset, zoom, native, scratch):
    h,w=gray.shape
    dx,dy=offset
    groups=local_read([gray,cv2.rotate(gray,cv2.ROTATE_90_CLOCKWISE),
                       cv2.rotate(gray,cv2.ROTATE_90_COUNTERCLOCKWISE)],native,scratch)
    for i,group in enumerate(groups):
        for text,(a,b,c,d) in group:
            coords=([a,b,c,d] if i==0 else [b,h-c,d,h-a] if i==1 else [w-d,a,w-b,c])
            yield text,[(v+(dx if k%2==0 else dy))/zoom for k,v in enumerate(coords)],int(i!=0)


def without_notes(labels, reading):
    """Exclude labels in an independently observed numbered prose column."""
    rows = [(a,b,c,d) for text,(a,b,c,d) in reading
            if re.match(r'^[\dI|O]{1,3}\.?\s+\D', text) and len(text.split()) >= 4]
    regions = []
    for x, *_ in rows:
        group = [row for row in rows if abs(row[0]-x) <= 3]
        if len(group) >= 5:
            # OCR often drops the numeral on a wrapped row. Extend the
            # confirmed column through nearby prose at its hanging indent.
            left = min(r[0] for r in group)
            lines = sorted((b,d,c) for text,(a,b,c,d) in reading
                           if left-1<=a<=left+15 and c-a>=45 and len(text.split())>=4)
            top,bottom = min(r[1] for r in group), max(r[3] for r in group)
            for b,d,_ in reversed(lines):
                if b<top and d>=top-28: top=b
            for b,d,_ in lines:
                if d>bottom and b<=bottom+28: bottom=d
            regions.append((left-1, top-6, max([r[2] for r in group]+[c for b,d,c in lines
                                                               if b<=bottom and d>=top])+2, bottom+6))
    kept, rejected = [], []
    for label in labels:
        x,y = label['at']
        (rejected if any(a<=x<=c and b<=y<=d for a,b,c,d in regions) else kept).append(label)
    return kept, rejected


def native_swing_seals(page, ppf, zoom, gray=None):
    """Reuse the vector jamb detector, then project the gap into the wall image."""
    from parse_plan_pdf import segments, swing_jambs

    if gray is None:
        gray, _ = render(page, zoom)
    # The outline reader has no selectable dimensions; the swing and paired
    # returns, not a dimension tag or the raster seal, establish the jambs.
    horizontal, vertical, _, arcs = segments(page, ppf, keep_annotations=True)
    rotation = page.rotation_matrix
    found = set()
    for arc in arcs:
        gap = (swing_jambs(arc, horizontal, vertical, ppf) or
               swing_jambs(arc, horizontal, vertical, ppf, finish_offset=True))
        if gap is None:
            continue
        ax, lo, hi, side1, side2 = gap
        mid = (side1 + side2) / 2
        u, v = [(pymupdf.Point(mid, s) if ax else pymupdf.Point(s, mid)) * rotation
                for s in (lo, hi)]
        axis = int(abs(u.y-v.y) > abs(u.x-v.x))
        a, b = sorted((u[axis]*zoom, v[axis]*zoom))
        m = u[1-axis]*zoom
        # get_drawings can include occluded paths. Witness the hinge, leaf
        # and arc on the visible sheet before opening anything.
        if scanned_swing(gray, axis, a, b, m, ppf*zoom):
            found.add((axis, a, b, m, (side2-side1)*zoom))
    return sorted(found)


def carrier_seals(gray, runs, ppf):
    """Topology-only extensions for openings with continuous ink in their band.

    The raster witnesses continuity; plane, thickness and initial station
    remain the native wall pair. The physical wall inventory is unchanged.
    """
    for axis,a,b,m,t in runs:
        im=gray.T if axis else gray
        for end,sign in ((a,-1),(b,1)):
            l,r=sorted((round(end),round(end+sign*19*ppf)))
            r=min(r,im.shape[1]); l=max(0,l)
            patch=im[max(0,round(m-.65*t)):round(m+.65*t)+1,l:r]<185
            if not patch.size:
                continue
            hits=patch.any(axis=0)[::sign]
            gaps=np.flatnonzero(~hits)
            length=gaps[0] if gaps.size else len(hits)
            if length>ppf:
                yield (axis,*sorted((end,end+sign*length)),m,t)


def extract(page,sheet,out,native,scratch):
    pno=sheet['page']
    prefix=f'outlined-p{pno}'
    # Routed only from indexed OCR floor sheets, not page-dominant scans.
    if page.get_image_info():
        return None
    ink=VectorInk(page)
    if sum(map(len,ink.axes))<1000 or not ink.wall_bands(9, include_callouts=True):
        return None
    w,h=page.rect.width,page.rect.height
    zoom=min(3,4100/max(w,h))
    gray,offset=render(page,zoom)
    raw=ink.wall_bands(9, include_callouts=True)
    # Architectural lines occupy a localized dense region. Ignore borders
    # and detached detail boxes; expand bounds for perimeter dimensions.
    xs=[m if ax else (a+b)/2 for ax,a,b,m,t in raw]
    ys=[(a+b)/2 if ax else m for ax,a,b,m,t in raw]
    x,X=np.percentile(xs,[4,98]); y,Y=np.percentile(ys,[3,97]); pad=90
    clip=pymupdf.Rect(max(0,x-pad),max(0,y-pad),min(w,X+pad),min(h,Y+pad))
    OCR_ZOOM=min(7,5800/max(clip.width,clip.height))
    crop,offset=render(page,OCR_ZOOM,clip)
    reading=list(read_frames(crop,offset,OCR_ZOOM,native,scratch))
    legend,offset=render(page,min(7,7800/w),pymupdf.Rect(0,h*.93,w,h))
    legend_text=local_read([legend],native,scratch)[0]
    stated=printed_scales(legend_text,(w/72,h/72))
    # Some vector sets print both ratios but OCR mangles the paper-size
    # suffix. Keep both explicitly read branches for the independent check.
    if not stated or min(stated)>9:
        for text,_ in legend_text:
            if re.search(r'1\s*/\s*[68]\s*["”″]',text) and re.search(r'\b(?:SCALE|22\s*["”]?\s*X\s*34)\b',text,re.I):
                # A half-size branch must actually print 1/8; 1/6 is not
                # an architectural ratio here, and stays unverified.
                if re.search(r'1\s*/\s*8\s*["”″]',text):
                    stated=sorted(set(stated+[9.]))
    controls=marked_dimensions(ink,reading)
    # Interior room dimensions can reference finish, alternate/options, or
    # text next to another chain. Prefer perimeter chains with corroboration
    # at disjoint stations; retain every rejected row for inspection.
    exterior=[c for c in controls if (c['axis']=='x' and (c['endpoints_pt'][0][1]<y or c['endpoints_pt'][0][1]>Y) or
                                      c['axis']=='y' and (c['endpoints_pt'][0][0]<x or c['endpoints_pt'][0][0]>X))]
    selected=exterior if all(sum(c['axis']==a for c in exterior)>=2 for a in 'xy') else controls
    scale=scale_from_controls(selected,stated)
    scale['all_matched_dimensions']=controls
    scale['legend_ocr']=[t for t,_ in legend_text if 'SCALE' in t.upper() or '22' in t]
    labels=room_labels([(t,b) for t,b,axis in reading if axis==0])
    excluded_notes = []
    if any(l['bbox_px'][2] >= clip.x1-3 or l['bbox_px'][0] <= clip.x0+3 for l in labels):
        # A clipped crop can turn prose into plausible room names. Read the
        # uncropped horizontal frame to establish column provenance first.
        full_zoom = min(5, 6400/w)
        full, _ = render(page, full_zoom)
        full_read = [(t,[v/full_zoom for v in b]) for t,b in local_read([full],native,scratch)[0]]
        labels, excluded_notes = without_notes(labels, full_read)
    ppf=(scale.get('nominal_pt_per_ft') or (median(stated) if len(stated)==1 else 9))*zoom
    measured_ppf=scale.get('pt_per_ft',ppf/zoom)*zoom
    for l in labels:
        l['at']=[v*zoom for v in l['at']]
    primary=[l for l in labels if l['name'] in {'bedroom','living','kitchen','carport'} and
             not re.search(r'\bNIC(?:HE)?\b|^GARAGES$',l['text'])]
    region_anchors=[Point(l['at']) for l in labels if l['name'] not in {'other','bath'}]
    x_spans=[(c['endpoints_pt'][0][0],c['endpoints_pt'][1][0]) for c in scale['controls'] if c['axis']=='x']
    xmin,xmax=(min(a for a,b in x_spans)-6,max(b for a,b in x_spans)+6) if x_spans else (0,w)
    for minimum, restrict in ((1.65,False),(.8,True)):
        runs=stitch_scan_bands([(o,a*zoom,b*zoom,m*zoom,t*zoom) for o,a,b,m,t in ink.wall_bands(ppf/zoom, include_callouts=True)
            if b-a>=minimum*ppf/zoom and (not restrict or xmin <= (m if o else (a+b)/2) <= xmax) and any(
            q.distance(Point((m if o else (a+b)/2)*zoom,((a+b)/2 if o else m)*zoom))<24*ppf for q in region_anchors)],ppf)
        treads=set(_tread_bands(runs,ppf)); runs=[r for r in runs if r not in treads]
        candidate=list(carrier_seals(gray,runs,ppf))
        topology_runs=[*runs,*candidate]
        seals=[*perpendicular_swings(gray,topology_runs,ppf),*staggered_scan_swings(gray,topology_runs,ppf)]
        result=assemble(gray,topology_runs,ppf,[],seals,allow_swing=True,scan_repairs=True)
        shell=result['shell'] if result else None
        missed=[l['text'] for l in primary if shell is None or not shell.covers(Point(l['at']))]
        if result and primary and not missed:
            break
        result=None
    floor=None
    if result:
        runs=prune_scan_artifacts(runs,ppf,topology=result)
        # Keep the independently audited room inventory while adjudicating
        # collision walls. Virtual closures are not evidence of wall faces.
        clean=ink.wall_bands(ppf/zoom)
        callout=set(ink.wall_bands(ppf/zoom, include_callouts=True))-set(clean)
        rejected=[r for r in runs if any(r[0]==q[0] and
                  max(abs(v/zoom-w) for v,w in zip(r[1:],q[1:]))<.002 for q in callout)]
        runs=[r for r in runs if r not in rejected]
        result['physical_walls']=runs
        model=dict(outline=list(shell.exterior.coords)[:-1],runs=runs, labels=labels,
                   swing_seals=door_swings(gray,result['bridges'],ppf),
                   measured_openings=list(measured_openings(gray,runs,ppf)),
                   rejected_callout_bands=rejected,
                   native_swing_seals=native_swing_seals(page,measured_ppf/zoom,zoom,gray),
                   cells=[dict(poly=list(c.exterior.coords)[:-1],holes=[list(h.coords) for h in c.interiors],
                               labels=list(dict.fromkeys(l['text'] for l in labels if c.covers(Point(l['at'])))))
                          for c in result['cells']])
        if scale['status']=='PASS':
            from floor_support import recover_circulation
            model['circulation_traces']=[dict(poly=list(p.exterior.coords)[:-1], src=f'pdf:p{pno}:ink-enclosed-circulation')
                for p in recover_circulation(gray,shell,labels,measured_ppf)]
            floor=metric_floor(model,dict(page=pno,level=sheet['level'],scale_control=dict(status='PASS',px_per_ft=measured_ppf)))
            from named_recess import recover_named_recesses
            from floor_support import complete_support
            for label, face in recover_named_recesses(gray, shell, result['cells'], labels, measured_ppf):
                floor['rooms'].append(dict(id=f'sr{pno}_recess_{len(floor["rooms"])}',
                    poly=[(x/measured_ppf,-y/measured_ppf) for x,y in list(face.exterior.coords)[:-1]],
                    holes=[[(x/measured_ppf,-y/measured_ppf) for x,y in ring.coords] for ring in face.interiors],
                    labels=[label['text']],name=label['name'],display_name=label['text'].title(),
                    area_sf=round(face.area/measured_ppf**2,2),src=f'pdf:p{pno}:ink-enclosed-named-recess'))
            from named_recess import bind_bath_leaders
            for metric_label, source_label in zip(floor['labels'], labels, strict=True):
                metric_label['ocr_box_pt'] = source_label['bbox_px']
            bind_bath_leaders(floor, gray, ink.axes, zoom, measured_ppf, model['native_swing_seals'])
            floor.update(complete_support(floor))
            for w in floor['walls']:
                if w['src'].endswith(':wall-band'):
                    w['src']=f'pdf:p{pno}:native-paired-faces'
            for r in floor['rooms']:
                r['src']=f'pdf:p{pno}:vector-wall-topology'
            floor['boundary_status']='closed floor proposal; openings, story registration and room accuracy unverified'
        (out/f'{prefix}-topology.json').write_text(json.dumps(model | dict(virtual_seals=candidate+result['bridges']),indent=2)+'\n')
    if floor:
        (out/f'{prefix}-metric.json').write_text(json.dumps(floor,indent=2)+'\n')
    # Fingerprint native path artwork, not the address or OCR rendering.
    artwork=hashlib.sha256()
    for drawing in page.get_drawings():
        artwork.update(repr(drawing['items']).encode())
        artwork.update(b'\n')
    data=dict(page=pno,level=sheet['level'],status='READ' if labels else 'UNKNOWN', artwork_sha256=artwork.hexdigest(),
              source_geometry='outlined-vector',missed_shell_labels=missed, excluded_notes=excluded_notes,
              rejected_shell_bounds_pt=[v/zoom for v in shell.bounds] if missed and shell is not None else None,
              labels=[l | dict(candidate_cell=next((i for i,c in enumerate(result['cells'])
                        if c.covers(Point(l['at']))),None) if result else None) for l in labels],
              scale_control=scale,scale_verified=scale['status']=='PASS',closed_proposal=bool(result),
              room_candidates=len(result['cells']) if result else 0,wall_candidate_count=len(runs),
              metric_floor=f'{prefix}-metric.json' if floor else None)
    (out/f'{prefix}.json').write_text(json.dumps(data,indent=2)+'\n')
    return data
