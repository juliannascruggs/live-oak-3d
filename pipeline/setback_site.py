"""Recover dimensioned horizontal positions without using zoning minima as offsets."""
from collections import defaultdict
import math
import re
from statistics import median

from shapely import set_precision
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from permit_annotations import DIMENSION


def rows(page):
    for b in page.get_text('dict')['blocks']:
        for row in b.get('lines', []):
            yield ''.join(s['text'] for s in row['spans']).strip(), row['bbox'], row['dir']


def bind_offsets(page, lot, house, scale):
    # Treat each caption as a candidate only. It must have its own dimension
    # baseline and terminate at the lot boundary and an identified slab face.
    black = [LineString((tuple(a),tuple(b))) for d in page.get_drawings()
             if d['type']=='s' and d['color']==(0,0,0)
             for kind,*q in d['items'] if kind=='l' for a,b in [q]]
    tips = [((r.x0+r.x1)/2,(r.y0+r.y1)/2) for d in page.get_drawings()
            if d.get('fill')==(0,0,0) and 3<=len(d['items'])<=8
            for r in [d['rect']] if .3*scale<=min(r.width,r.height)<=max(r.width,r.height)<=2.4*scale]
    result = []
    for text, bb, direction in rows(page):
        m = DIMENSION.fullmatch(text)
        if not m or m[2] is None:
            continue
        ft,inch,n,d = (int(v or 0) for v in m.groups())
        if n and not 0<n<d or inch>=12:
            continue
        feet = ft + (inch + (n/d if d else 0))/12
        if not 2 <= feet <= 90:
            continue
        axis = int(abs(direction[1])>abs(direction[0]))
        if abs(direction[axis])<.998:
            continue
        c = tuple((bb[i]+bb[i+2])/2 for i in range(2))
        choices = {}
        for ln in black:
            a,b = ln.coords
            if ln.length < .4*scale or abs(a[1-axis]-b[1-axis]) > .06*ln.length:
                continue
            lo,hi = sorted((a[axis],b[axis]))
            station = (a[1-axis]+b[1-axis])/2
            if abs(station-c[1-axis])>2.4*scale or c[axis]<lo-11*scale or c[axis]>hi+11*scale:
                continue
            sweep = LineString([(v,station) if axis==0 else (station,v) for v in
                                (min(lot.bounds[axis],house.bounds[axis])-scale,
                                 max(lot.bounds[axis+2],house.bounds[axis+2])+scale)])
            def stations(poly):
                h = sweep.intersection(poly.boundary)
                return [p.coords[0][axis] for p in getattr(h,'geoms',(h,))
                        if p.geom_type=='Point' and not p.is_empty]
            for p in stations(lot):
                for q in stations(house):
                    if abs(abs(q-p)/scale-feet) > .30:
                        continue
                    start,end = sorted((p,q))
                    # A full dimension line or split line ending at a witness;
                    # do not bind to arbitrary geometry crossing the caption.
                    if min(abs(lo-start),abs(hi-end))>1.2*scale or lo<start-1.4*scale or hi>end+1.4*scale:
                        continue
                    terminals = []
                    for v in (p,q):
                        xy = (v,station) if axis==0 else (station,v)
                        point = Point(xy)
                        terminals.append(any(math.dist(xy,tip)<.38*scale for tip in tips) or
                            any(w.distance(point)<.38*scale and abs(w.coords[0][1-axis]-w.coords[-1][1-axis])>.55*scale for w in black))
                    if not all(terminals):
                        continue
                    target=p+math.copysign(feet*scale,q-p)
                    key=(round(p/scale,1),round(q/scale,1))
                    score=abs(station-c[1-axis])+abs(abs(q-p)-feet*scale)
                    ev=dict(axis=axis,face=int(q<p),target=target,observed=q,property_station=p,
                            dimension_station=station,feet=feet,written=text,text_bbox=list(bb))
                    if key not in choices or choices[key][0]>score:
                        choices[key]=score,ev
        if len(choices)==1:
            result.append(next(iter(choices.values()))[1])
    return result


def solve_offsets(house, offsets, tolerance=.30):
    if len(offsets)<3 or {r['axis'] for r in offsets}!={0,1}:
        return None
    if len({(r['axis'],r['face']) for r in offsets})<3:
        return None  # A repeated caption at the same face is not a holdout.
    def delta(row):
        return row['target']-row.get('observed',house.bounds[2*row['face']+row['axis']])
    fit = [next(r for r in offsets if r['axis']==axis) for axis in (0,1)]
    shift = tuple(delta(r) for r in fit)
    if any(abs(delta(r)-shift[r['axis']]) > tolerance for r in offsets if r not in fit):
        return None
    return shift


def slab_candidate(page, lot_ring, ppf):
    """One concrete slab, checked against the printed site coverage table."""
    lot = Polygon(lot_ring)
    text = list(rows(page))
    slab = set()
    for label,box,_ in text:
        if not re.fullmatch(r'SLAB\s*(?:AREA)?\s*[:=]?', label, re.I):
            continue
        y = (box[1]+box[3])/2
        for value,b,_ in text:
            if box[2]<b[0]<box[2]+30*ppf and abs((b[1]+b[3])/2-y)<.35*ppf and re.fullmatch(r'[\d,]{3,6}',value):
                slab.add(int(value.replace(',','')))
    if len(slab)!=1 or not 300<=next(iter(slab))<=10000:
        return None
    sqft=slab.pop()
    interior=lot.buffer(-2*ppf)
    groups=defaultdict(list)
    for d in page.get_drawings():
        if d.get('fill')!=(0,0,0) or d['type']!='fs':
            continue
        for k,*ps in d['items']:
            if k=='l' and all(interior.covers(Point(tuple(p))) for p in ps):
                ln=set_precision(LineString(tuple(tuple(p) for p in ps)),ppf/90)
                if not ln.is_empty:
                    groups[d.get('width')].append(ln)
    if not groups:
        return None
    result=[]
    for lines in groups.values():
        for cell in getattr((merged:=unary_union(list(polygonize(unary_union(lines))))),'geoms',(merged,)):
            if cell.geom_type!='Polygon' or not .99*sqft<cell.area/ppf**2<1.12*sqft:
                continue
            # Filled strokes are visibly wider than their drawn centerlines.
            # Candidate half-widths are resolved by area and actual offsets.
            accepted=[]
            for band in (0,1/12,1/6,1/4):
                poly=cell.buffer(-band*ppf,join_style=2).simplify(ppf/30)
                if poly.geom_type!='Polygon' or poly.interiors or abs(poly.area/ppf**2/sqft-1)>.01:
                    continue
                if not any(re.search(r'\b(?:[12]-STORY|RESIDENCE|PROPOSED HOUSE)\b',label,re.I)
                           and poly.covers(Point((b[0]+b[2])/2,(b[1]+b[3])/2)) for label,b,_ in text):
                    continue
                offsets=bind_offsets(page,lot,poly,ppf)
                if not offsets:
                    continue
                delta=solve_offsets(poly,offsets,.30*ppf)
                if delta is None:
                    continue
                fit=translate(poly,*delta)
                if not lot.covers(fit):
                    continue
                accepted.append((abs(poly.area/ppf**2-sqft),fit,offsets,delta))
            if accepted:
                _,fit,offsets,delta=min(accepted,key=lambda a:a[0])
                result.append((fit,dict(method='dimensioned setbacks and slab outline',written_slab_sqft=sqft,
                    measured_slab_sqft=round(fit.area/ppf**2,2),offsets=offsets,
                    translation_ft=[round(v/ppf,4) for v in delta],
                    max_offset_error_ft=round(max(abs(r['target']-r['observed']-delta[r['axis']])/ppf for r in offsets),4))))
    return result[0] if len(result)==1 else None
