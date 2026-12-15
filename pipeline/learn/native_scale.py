"""Measure native dimensions at their witness stations, not stroke ends.

Pair text to the nearest marked span before comparing any ratios. Require
redundant dimension controls when a printed scale is not available. A
conflicting readable legend stays unresolved on this path.
"""
from bisect import bisect_left, bisect_right
from statistics import median
import re

from permit_annotations import DIMENSION


def controls_for(page):
    drawings = page.get_drawings()
    lines = [(a,b,d.get('width') or 0) for d in drawings
             if d['type']=='s' and (d.get('dashes') or '[] 0').strip()=='[] 0'
             for kind,*pts in d['items'] if kind=='l' for a,b in [pts]]
    filled_ticks = set()
    for d in drawings:
        r = d['rect']
        if (d.get('fill') != (0, 0, 0) or not 1 <= min(r.width,r.height) <= max(r.width,r.height) <= 6
                or not 3 <= len(d['items']) <= 8 or any(item[0] != 'l' for item in d['items'])):
            continue
        pts = {(p.x,p.y) for _,a,b in d['items'] for p in (a,b)}
        ranges = [max(v)-min(v) for v in ([x+y for x,y in pts],[x-y for x,y in pts])]
        if max(ranges) >= 3*min(ranges) and max(ranges) >= 3:
            filled_ticks.add(((r.x0+r.x1)/2,(r.y0+r.y1)/2))
    strokes = []
    for axis in (0,1):
        rows = set()
        tips = {(p[axis], p[1-axis]) for p in filled_ticks}
        for a,b,w in lines:
            u,v = a[axis],a[1-axis]
            x,y = b[axis],b[1-axis]
            du,dv = abs(x-u),abs(y-v)
            if dv <= .10 and du >= 1:
                rows.add((round((v+y)/2,3), min(u,x), max(u,x), round(w,3)))
            if .35 <= min(du,dv) <= max(du,dv) <= 6 and .65 <= du/dv <= 1.55:
                # CAD can export both halves as separate strokes.
                tips.update(((u,v), (x,y), ((u+x)/2,(v+y)/2)))
        strokes.append((sorted(rows),sorted(tips)))
    controls = {}
    for block in page.get_text('dict')['blocks']:
        for row in block.get('lines',[]):
            if not any(abs(d)>.99 for d in row['dir']):
                continue
            axis = int(abs(row['dir'][1])>.99)
            text = ''.join(s['text'] for s in row['spans']).strip().replace('\u2212','-')
            value = re.sub(r'\s+OVERALL DIMENSION(?:\s+W/[^<>]+)?(?:<>)?$', '', text, flags=re.I)
            match = DIMENSION.fullmatch(value)
            if not match:
                continue
            ft,inch,num,den = (int(v or 0) for v in match.groups())
            if inch >= 12 or (num and not 0<num<den):
                continue
            length = ft + (inch + (num/den if den else 0))/12
            if length < 8:
                continue
            b = row['bbox']; u=(b[axis]+b[axis+2])/2
            v = (b[1-axis]+b[3-axis])/2
            baselines,ticks = strokes[axis]
            witnesses = strokes[1-axis][0]
            options = set()
            for c,lo,hi,w in baselines[bisect_left(baselines,(v-10,)):bisect_right(baselines,(v+10,))]:
                if w > .55 or not lo<u<hi or hi-lo<24:
                    continue
                # Intersect diagonal ink with the baseline AND a perpendicular
                # extension line. The extension may terminate on the baseline.
                points = []
                for a,p,q,s in witnesses[bisect_left(witnesses,(lo-1,)):bisect_right(witnesses,(hi+1,))]:
                    if abs(s-w)>.08 or not p-.28<=c<=q+.28:
                        continue
                    if any(abs(t-c)<=.27 for _,t in ticks[bisect_left(ticks,(a-.27,)):bisect_right(ticks,(a+.27,))]):
                        points.append(a)
                stations = []
                for a in points:
                    if not stations or a-stations[-1]>.28:
                        stations.append(a)
                for a,z in zip(stations,stations[1:]):
                    edge_gap = max(b[1-axis]-c, c-b[3-axis], 0)
                    if ('OVERALL DIMENSION' in text.upper() and
                            (max(abs(a-lo),abs(hi-z))>2 or edge_gap>2)):
                        continue
                    if a<u<z and z-a>=24 and abs(u-(a+z)/2)<=.08*(z-a):
                        options.add((round(abs(c-v),3),c,a,z))
            if not options:
                continue
            gap,c,a,z = min(options)
            if any(g<=gap+.45 and max(abs(a-l),abs(z-r))>.28 for g,_,l,r in options):
                continue
            key = (axis,round(a,1),round(z,1),length)
            ends = [[a,c],[z,c]] if not axis else [[c,a],[c,z]]
            controls[key] = dict(axis='xy'[axis],written=text,line=[a,z,c],endpoints_pt=ends,
                                 bbox_pt=list(b),length_ft=length,pt_per_ft=(z-a)/length)
    return list(controls.values())


def check(page, nominal, printed):
    controls = controls_for(page)
    result = dict(status='UNKNOWN',nominal_pt_per_ft=nominal,printed_prior=bool(printed),controls=controls)
    by_axis = [[c['pt_per_ft'] for c in controls if c['axis']==axis] for axis in 'xy']
    if min(map(len,by_axis)) < 2:
        return result | dict(reason='Fewer than two witnessed dimension spans on either axis')
    values = sum(by_axis,[])
    if max(values)/min(values)>1.01:
        return result | dict(reason='Witnessed dimensions disagree by more than 1%')
    if not printed and min(map(len,by_axis)) >= 3 and 5 <= median(values) <= 80:
        observed = median(values)
        exact = min((6.75, 9, 13.5, 18, 27, 36, 54, 72), key=lambda n:abs(n-observed))
        ppf = exact if abs(exact/observed-1)<=.001 else round(observed,4)
        return result | dict(status='PASS',pt_per_ft=ppf,observed_pt_per_ft=observed,
                             basis='dimension-only',resized=False,reason=None)
    candidates = [nominal] if printed else []
    for ppf in candidates:
        if 5<=ppf<=80 and max(ppf,*values)/min(ppf,*values)<=1.01:
            return result | dict(status='PASS',pt_per_ft=ppf,observed_pt_per_ft=median(values),
                                 resized=ppf!=nominal,reason=None)
    return result | dict(reason='Witnessed dimensions disagree with the documented scale')
