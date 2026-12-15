"""Private scan-to-house replay with explicit source-reviewed observations.

A guide is a local measurement sidecar, not a ground-truth model or a blind test.
The builder sees fit dimensions, traced bands and label hints; the judge sees
separate check dimensions and room anchors only after geometry is written.
"""
import argparse
import json
from pathlib import Path
import sys
from statistics import median
import time

import cv2
import numpy as np
import pymupdf
from shapely.geometry import Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from raster_house import assemble, register
from raster_plan import ocr
from round import dump, judge, read, sha


def render_scan(page, spec):
    rect = page.rect
    if max(((rect & pymupdf.Rect(i['bbox'])).get_area()/rect.get_area()
            for i in page.get_image_info()), default=0) < .9:
        raise ValueError('Not a page-dominant source scan')
    pix = page.get_pixmap(dpi=spec['dpi'], clip=pymupdf.Rect(spec['clip']), colorspace=pymupdf.csGRAY)
    gray = np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
    h,w = gray.shape
    m = cv2.getRotationMatrix2D((w/2,h/2),spec['deskew'],1)
    gray = cv2.warpAffine(gray,m,(w,h),borderValue=255)
    return cv2.rotate(gray,cv2.ROTATE_90_CLOCKWISE)


def span_px(control):
    a,b = control['ticks']
    ft = control['ft']
    if not np.isfinite([a,b,ft]).all() or a == b or ft <= 0:
        raise ValueError('Dimension needs two distinct marks and a positive length')
    return abs(b-a)


def calibrate(controls):
    if {c['axis'] for c in controls} != {0,1}:
        raise ValueError('Need marked dimensions on both ground-floor axes')
    scales = [span_px(c)/c['ft'] for c in controls]
    if max(scales)/min(scales)>1.01:
        raise ValueError('Ground-floor dimensions disagree')
    return median(scales)


def register_spans(fit, ppf):
    """Three shared corners, two axes; translation only after deskewing."""
    if len(fit) != 3:
        raise ValueError('Exactly three fit corners are required')
    lower,upper = zip(*fit)
    fit = register(lower,upper,ppf,require_holdout=False)
    if fit is None:
        raise ValueError('Cross-story fit rejected')
    return fit['factor'],np.array(fit['offset_px']),fit['fit_in']


def room_lines(lines):
    """Join a stacked owner's-retreat label only with strong x-overlap."""
    for text, box in lines:
        if text.upper() == 'RETREAT':
            a,b,c,d = box
            matches = [p for s,p in lines if s.upper() == "OWNER'S" and
                       0 <= b-p[3] <= d-b and min(c,p[2])-max(a,p[0]) > .8*(c-a)]
            if len(matches) == 1:
                p = matches[0]
                yield "OWNER'S RETREAT", [min(a,p[0]),p[1],max(c,p[2]),d]
                continue
        yield text, box


def make_floor(gray, spec, ppf, factor, offset, origin, level):
    page = spec['page']
    runs = spec['shell_bands']+spec['interior_bands']
    support = []
    for ax,a,b,m,t in runs:
        im = gray.T if ax else gray
        patch = im[round(m-t/2-5):round(m+t/2+6),a:b]
        support.append(float(np.mean(np.min(patch,axis=0)<160)))
    if min(support)<.60:
        raise ValueError('Reviewed carrier lacks sufficient line ink')
    seals = spec.get('virtual_seals', [])
    proposal = assemble(gray,runs,ppf,[],seals)
    if proposal is None:
        raise ValueError('No unique reviewed shell')
    def xy(x,y):
        r = (np.array([x,y])*factor+offset-origin)/(ppf*factor)
        return [round(float(r[0]),5),round(float(-r[1]),5)]
    def ring(r):
        return [xy(x,y) for x,y in list(r.coords)[:-1]]
    from parse_plan_pdf import classify_room
    labels = []
    for text, (a,b,c,d) in room_lines(list(ocr(gray, 'tesseract', min_conf=24))):
        normalized = text.upper().rstrip('.').replace('BATH2','BATH 2')
        name = 'bedroom' if normalized == "OWNER'S RETREAT" else classify_room(normalized)
        if normalized in {'DISF. STAIRS', 'DOWN STAIRS', 'UP STAIRS'}:
            continue  # stair notes are not room labels
        point = ((a+c)/2,(b+d)/2)
        if name and proposal['shell'].covers(Point(point)) and (len(normalized)<=14 or normalized == "OWNER'S RETREAT"):
            labels.append((normalized,name,point))
    rooms = []
    for i,p in enumerate(proposal['cells']):
        names = [(t,n) for t,n,at in labels if p.covers(Point(at))]
        rooms.append(dict(id=f'r{page}_{i}',name=names[0][1] if names else 'other',poly=ring(p.exterior),
                          holes=[ring(h) for h in p.interiors],labels=[t for t,_ in names],
                          area_sf=round(p.area/ppf**2,2),src=f'raster:p{page}:reviewed-wall-topology'))
    walls=[]
    for i,(ax,a,b,m,t) in enumerate(runs):
        u,v = ((m,a),(m,b)) if ax else ((a,m),(b,m))
        walls.append(dict(id=f'w{page}_{i}',a=xy(*u),b=xy(*v),t=t/ppf,
                          exterior=i<len(spec['shell_bands']),src=f'raster:p{page}:reviewed-carrier',
                          ink_support=support[i]))
    return dict(level=level,raster_page=page,z=0 if level==0 else None,ceiling=None,
                outline=ring(proposal['shell'].exterior),rooms=rooms,walls=walls,openings=[],stairs=[],fixtures=[],
                labels=[dict(text=t,name=n,at=xy(*p)) for t,n,p in labels],
                boundary_status='reviewed topology; wall carriers can span unverified apertures',
                registration_src='shared plan corners; not independently elevation-verified'),xy


def score(model, controls, coords, ppf, factor):
    checks=dict.fromkeys(('geometry','level_count','dimensions','room_label_coverage','closed_rooms','stairs',
                          'reachability_proxy','site_footprint','elevation_height','camera_alignment'),'UNKNOWN')
    floors=model['floors']
    checks['level_count']='PASS' if len(floors)==controls['expected_levels'] else 'FAIL'
    shells=[Polygon(f['outline']) for f in floors]
    cells=[[Polygon(r['poly'],r['holes']) for r in f['rooms']] for f in floors]
    checks['geometry']='PASS' if all(s.is_valid and s.area>0 for s in shells) else 'FAIL'
    checks['closed_rooms']='PASS' if all(cs and all(r.is_valid and r.area>0 and s.buffer(1e-4).covers(r) for r in cs)
                                        for s,cs in zip(shells,cells)) else 'FAIL'
    dim=[]
    for control in controls['dimensions']:
        measured=span_px(control)/(ppf/(factor if control['level'] else 1))
        dim.append(control | dict(measured_ft=measured,error_in=abs(measured-control['ft'])*12))
    if dim:
        checks['dimensions']='PASS' if all(d['error_in']<=2 for d in dim) else 'FAIL'
    rooms=[]
    for control in controls['rooms']:
        i=control['level']; p=Point(coords[i](*control['at']))
        hits=[room for room,poly in zip(floors[i]['rooms'],cells[i]) if poly.covers(p)]
        rooms.append(control | dict(found=len(hits)==1 and control['label'] in hits[0]['labels'],
                                    cell=hits[0]['id'] if len(hits)==1 else None))
    if rooms:
        checks['room_label_coverage']='PASS' if all(r['found'] for r in rooms) else 'FAIL'
    return dict(checks=checks,score=judge(checks),dimension_holdouts=dim,room_holdouts=rooms,
                footprint_sf=[round(s.area,2) for s in shells],
                note='Geometry checks closure only; no independent exterior trace or as-built survey.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('pdf','guide','checks','output'):
        parser.add_argument(key,type=Path)
    a=parser.parse_args()
    guide=read(a.guide); start=time.monotonic(); source=sha(a.pdf)
    if source!=guide['sha256']:
        raise ValueError('PDF hash mismatch')
    a.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    ppf=calibrate(guide['ground_controls']); factor,offset,errors=register_spans(guide['fit_corners'],ppf)
    origin=np.array(guide['fit_corners'][0][0]); floors=[]; coords=[]
    with pymupdf.open(a.pdf) as doc:
        for i,spec in enumerate(guide['floors']):
            gray=render_scan(doc[spec['page']-1],spec)
            f,c=make_floor(gray,spec,ppf/(factor if i else 1),factor if i else 1,
                           offset if i else np.zeros(2),origin,i)
            floors.append(f); coords.append(c)
    model=dict(source=a.pdf.name,source_sha256=source,units_per_ft=12,floors=floors,carport=None,
               raster_local_only=True,reviewed_scan=True,reference=True,
               provenance='reference (hand-traced)',release_ready=False)
    path=a.output/'house.json'; dump(path,model)
    controls=read(a.checks)
    if controls['sha256']!=source:
        raise ValueError('Score evidence PDF hash mismatch')
    result=score(read(path),controls,coords,ppf,factor)
    dump(a.output/'score.json',result | dict(reference=True,provenance='reference (hand-traced)',
        automatic_eligible=False, source_sha256=source,model_sha256=sha(path),guide_sha256=sha(a.guide),
        controls_sha256=sha(a.checks),ground_px_per_ft=ppf,upper_px_per_ft=ppf/factor,
        registration_factor=factor,fit_residual_inches=errors,elapsed_s=round(time.monotonic()-start,2)))


if __name__=='__main__':
    main()
