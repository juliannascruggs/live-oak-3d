"""Conservative, local raster measurements for the Austin shadow evaluator.

Coordinates are pixels in the archived raster, then feet in a page-local frame.
No story alignment, openings, or heights are inferred from closed ink.
"""
import csv
from collections import defaultdict
from io import StringIO
import re
import statistics
import subprocess

import cv2
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union


DIM = re.compile(r'''(\d{1,3})['’]\s*-?\s*(\d{1,2})(?:\s+(\d+)/(\d+))?["”]\Z''')


def ocr(gray, executable, psm=11):
    _, png = cv2.imencode('.png', gray)
    text = subprocess.run([executable, 'stdin', 'stdout', '--psm', str(psm), 'tsv'],
                          input=png.tobytes(), capture_output=True, timeout=18, check=True).stdout.decode('utf8','replace')
    lines = defaultdict(list)
    for w in csv.DictReader(StringIO(text), delimiter='\t'):
        if w.get('text','').strip() and float(w.get('conf','-1'))>=45:
            lines[tuple(w[k] for k in ('block_num','par_num','line_num'))].append(w)
    for words in lines.values():
        boxes = [tuple(int(w[k]) for k in ('left','top','width','height')) for w in words]
        yield (' '.join(w['text'] for w in words), [min(b[0] for b in boxes),min(b[1] for b in boxes),
               max(b[0]+b[2] for b in boxes),max(b[1]+b[3] for b in boxes)])


def bars(ink, n):
    mask = cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,n),np.uint8))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
    return [tuple(map(int,r[:4])) for r in stats[1:]]


def dimension_hits(ink, lines, ppf):
    runs = bars(ink, max(5,round(6*ppf)))
    hits = []
    for string, bounds in lines:
        match = DIM.fullmatch(string.strip())
        if not match:
            continue
        feet, inches, num, den = map(int, (v or '0' for v in match.groups()))
        if inches >= 12 or (num and not den):
            continue
        ft = feet + (inches + (num/den if den else 0))/12
        if ft < 8:
            continue
        a,b,c,d = bounds
        options = []
        for x,y,w,h in runs:
            if h > .13*ppf or not 0 < y-d < 1.0*ppf or abs(x+w/2-(a+c)/2) > .09*w:
                continue
            # Require physical endpoint marks, not an arbitrary nearby line.
            r = max(3,round(.18*ppf))
            cy = y+h//2
            if any(ex-r<0 or ex+r>=ink.shape[1] or cy-r<0 or cy+r>=ink.shape[0] or
                   not (ink[cy-r:y,ex-r:ex+r].any() and ink[y+h:cy+r+1,ex-r:ex+r].any())
                   for ex in (x,x+w-1)):
                continue
            options.append(dict(text=string,bbox_px=bounds,endpoints_px=[[x,cy],[x+w-1,cy]],
                                length_ft=ft,px_per_ft=(w-1)/ft))
        if len(options)==1:
            hits.extend(options)
    return hits


def metric_scale(gray, ink, lines, stated, zoom, executable):
    if len(stated)!=1:
        return dict(status='UNKNOWN',reason='No unique printed scale')
    nominal = stated[0]*zoom
    turned = cv2.rotate(gray,cv2.ROTATE_90_CLOCKWISE)
    vertical = list(ocr(turned,executable))
    controls = dimension_hits(ink,lines,nominal)
    for c in controls:
        c['axis']='x'
    for c in dimension_hits(cv2.rotate(ink,cv2.ROTATE_90_CLOCKWISE),vertical,nominal):
        c['axis']='y'
        c['endpoints_px']=[[y,gray.shape[0]-1-x] for x,y in c['endpoints_px']]
        a,b,d,e=c['bbox_px']; c['bbox_px']=[b,gray.shape[0]-d,e,gray.shape[0]-a]
        controls.append(c)
    ratios = [nominal]+[c['px_per_ft'] for c in controls]
    ok = {c['axis'] for c in controls} == {'x','y'} and max(ratios)/min(ratios) <= 1.01
    return dict(status='PASS' if ok else 'UNKNOWN', reason=None if ok else 'Need consistent marked dimensions in both axes within 1%',
                render_dpi=72*zoom, nominal_px_per_ft=nominal, controls=controls,
                px_per_ft=statistics.median(ratios[1:]) if ok else None)


def wall_runs(ink, ppf, paired=False):
    runs = []
    for axis,im in enumerate((ink,ink.T.copy())):
        raw = bars(im, max(8,round(2*ppf)))
        records = [(x,x+w,y+h/2,h) for x,y,w,h in raw if .22*ppf <= h <= .95*ppf]
        if paired:
            thin = sorted((y+h/2,x,x+w) for x,y,w,h in raw if h < .12*ppf)
            for i,(c,lo,hi) in enumerate(thin):
                for d,a,b in thin[i+1:]:
                    if d-c > .85*ppf:
                        break
                    u,v=max(lo,a),min(hi,b)
                    if d-c < .27*ppf or v-u<3*ppf or v-u<.85*max(hi-lo,b-a):
                        continue
                    # Exclude triple-line marks and bands already read as solid.
                    if any(c<e<d and min(v,k)-max(u,j)>.7*(v-u) for e,j,k in thin):
                        continue
                    if any(abs(y-(c+d)/2)<t/2 and min(v,k)>max(u,j) for j,k,y,t in records):
                        continue
                    records.append((u,v,(c+d)/2,d-c))
        runs.extend((axis,*r) for r in records)
    return runs


def measure_floor(gray, lines, stated, zoom, executable, page, level, paired=False):
    from parse_plan_pdf import classify_room
    from learn.room_audit import OUTDOOR

    _, ink = cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    scale = metric_scale(gray,ink,lines,stated,zoom,executable)
    if scale['status']!='PASS':
        return scale, None
    ppf=scale['px_per_ft']
    # Remove text candidates without bridging the resulting gaps.
    for text,(a,b,c,d) in lines:
        if any(k.isalnum() for k in text):
            ink[b:d,a:c]=0
    src=f'raster:p{page}'
    walls = []
    rects = []
    for axis,lo,hi,m,t in wall_runs(ink,ppf,paired):
        x0,y0,x1,y1 = (lo,m-t/2,hi,m+t/2) if axis==0 else (m-t/2,lo,m+t/2,hi)
        rects.append(box(x0/ppf,-y1/ppf,x1/ppf,-y0/ppf))
        a,b = ([lo/ppf,-m/ppf],[hi/ppf,-m/ppf]) if axis==0 else ([m/ppf,-lo/ppf],[m/ppf,-hi/ppf])
        walls.append(dict(id=f'rw{page}_{len(walls)}',a=a,b=b,t=t/ppf,exterior=False,src=src+':wall-band',
                          band_px=[x0,y0,x1,y1]))
    solids=unary_union(rects)
    components=list(getattr(solids,'geoms',[solids]))
    shells=[s for s in components if isinstance(s,Polygon) and not s.is_empty and s.interiors]
    if len(shells)!=1:
        return scale,None
    shell=shells[0]
    outline=Polygon(shell.exterior)
    rings=[Polygon(r).difference(solids) for r in shell.interiors]
    polys=[p for g in rings for p in getattr(g,'geoms',[g]) if isinstance(p,Polygon) and p.is_valid and p.area>=12]
    labels=[]
    from shapely.geometry import Point
    for text,(a,b,c,d) in lines:
        text=text.upper()
        name=classify_room(text)
        if name and not OUTDOOR.search(text):
            labels.append(dict(text=text,name=name,at=[(a+c)/2/ppf,-(b+d)/2/ppf]))
    def coords(ring):
        return [[round(x,5),round(y,5)] for x,y in list(ring.coords)[:-1]]
    for w,r in zip(walls,rects):
        w['exterior']=r.intersection(shell.exterior).length > .5*r.length/2
    walls=[w for w,r in zip(walls,rects) if outline.covers(r)]
    rooms=[]
    for p in polys:
        ls=[l for l in labels if p.covers(Point(l['at']))]
        rooms.append(dict(id=f'rr{page}_{len(rooms)}',name=ls[0]['name'] if len(ls)==1 else 'other',
                          poly=coords(p.exterior),holes=[coords(h) for h in p.interiors],
                          area_sf=round(p.area,2),labels=[l['text'] for l in ls],src=src+':enclosed-wall-band'))
    if not rooms or not walls or not any(r['labels'] for r in rooms):
        return scale,None
    return scale, dict(level=level,z=None,ceiling=None,outline=coords(shell.exterior),walls=walls,rooms=rooms,
                       openings=[],stairs=[],fixtures=[],labels=labels,raster_page=page,
                       registration_src='unregistered raster page',outline_src=src+':connected-wall-band')
