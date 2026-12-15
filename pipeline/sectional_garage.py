"""Recover explicitly tagged sectional bays in native, dimension-checked plans."""
import math
import re

from auto_permit_roof import center, text_rows
from shapely.geometry import LineString, Polygon


def sectional_bays(page, h, v, ppf):
    rows = list(text_rows(page))
    for text, bbox in rows:
        match = re.fullmatch(r'(\d{1,2})([0-9])/(\d)([0-9])', text)
        if not match:
            continue
        wf, wi, hf, hi = map(int, match.groups())
        width, head = wf + wi/12, hf + hi/12
        if not (8 <= width <= 20 and 7 <= head <= 10):
            continue
        x, y = center(bbox)
        if not any(t == 'SECTIONAL' and math.dist((x,y),center(b)) < .95*ppf for t,b in rows):
            continue
        hits = set()
        for axis, caps, parallels in ((0,v,h),(1,h,v)):
            u,n = (x,y) if axis == 0 else (y,x)
            jambs = {(round(c,2),round(a,2),round(b,2)) for c,a,b,ink in caps
                     if ink > 0 and .30*ppf <= b-a <= .8*ppf and abs((a+b)/2-n)<2.2*ppf}
            for l,a,b in jambs:
                for r,c,d in jambs:
                    if not l<u<r or not -.04*ppf < r-l-width*ppf < .35*ppf or max(abs(a-c),abs(b-d))>.04*ppf:
                        continue
                    def returns(station, sign):
                        return all(any(ink>0 and abs(k-face)<.04*ppf and
                                       lo-.04*ppf<=station<=hi+.04*ppf and
                                       (station-lo if sign<0 else hi-station)>.22*ppf
                                       for k,lo,hi,ink in parallels) for face in (a,b))
                    # The leaf is inset from the structural interior jamb
                    # face; a solid line inside the wall band is not a bay.
                    leaf = sorted({round(k,2) for k,lo,hi,ink in parallels if ink>0 and
                                   .025*ppf < max(a-k,k-b) < .24*ppf and
                                   max(abs(lo-l),abs(hi-r))<.035*ppf})
                    if not (returns(l,-1) and returns(r,1) and leaf):
                        continue
                    xy = lambda s,t: (s/ppf,-t/ppf) if axis==0 else (t/ppf,-s/ppf)
                    offset = (sum(leaf)/len(leaf)-(a+b)/2)/ppf * (1 if axis else -1)
                    depth = (leaf[-1]-leaf[0])/ppf if len(leaf)==2 else 0
                    hits.add((xy(l,(a+b)/2),xy(r,(a+b)/2),(b-a)/ppf,offset,depth))
        if len(hits)==1:
            a,b,t,offset,depth = hits.pop()
            yield a,b,t,head,f'pdf:p{page.number+1}:sectional {text}; structural jambs and inset leaf',offset,depth


def restore_sectional_bays(page, floor, shell, h, v, ppf):
    for a,b,t,head,src,offset,depth in sectional_bays(page,h,v,ppf):
        bay = LineString([a,b]); span = bay.length
        # Project same-station wall pairs only. Leave perpendicular returns,
        # unrelated hosts and the floor support untouched.
        if max(shell.boundary.distance(bay.interpolate(f,normalized=True)) for f in (.1,.5,.9)) > t/2+.19:
            continue
        a0,a1 = a
        dx,dy = (b[0]-a0)/span,(b[1]-a1)/span
        station = lambda p: (p[0]-a0)*dx+(p[1]-a1)*dy
        cross = lambda p: (p[0]-a0)*dy-(p[1]-a1)*dx
        hosts={o['wall'] for o in floor['openings']}
        walls=[]
        for w in floor['walls']:
            u,v = w['a'],w['b']; lo,hi=sorted((station(u),station(v)))
            if (w['id'] in hosts or abs(cross(u)-cross(v))>.035 or
                    max(abs(cross(u)),abs(cross(v)))>t/2+w['t']/2+.04 or min(hi,span)-max(lo,0)<.02):
                walls.append(w)
                continue
            offset = cross(u)
            for i,(l,r) in enumerate(((lo,min(hi,0)),(max(lo,span),hi))):
                if r-l>.02:
                    point = lambda d: [a0+dx*d+dy*offset,a1+dy*d-dx*offset]
                    walls.append(dict(w,id=f'{w["id"]}.bay{i}',a=point(l),b=point(r)))
        # The adjacent wall volume can protrude past the surveyed slab at
        # brick returns. Clip its plan footprint against the checked boundary,
        # while leaving the new door panel and its opening independent.
        for w in walls:
            if '.bay' not in w['id']:
                continue
            run = LineString([w['a'],w['b']]); length = run.length
            x,y = w['a']; X,Y = w['b']; ux,uy=(X-x)/length,(Y-y)/length
            clipped = run.buffer(w['t']/2,cap_style=2).intersection(shell.buffer(-.003,join_style=2))
            w['roof_clip'] = [dict(vertices=[((a-x)*ux+(b-y)*uy,(b-y)*ux-(a-x)*uy,floor['ceiling'])
                                  for a,b in p.exterior.coords[:-1]])
                             for p in getattr(clipped,'geoms',[clipped]) if isinstance(p,Polygon) and p.area>.0001]
        idx=len(floor['openings']); level=floor['level']; wid=f'sectional{level}_{idx}'
        floor['walls']=[*walls,dict(id=wid,a=a,b=b,t=t,exterior=True,src=src)]
        opening=dict(id=f'o{level}_{idx}',wall=wid,kind='garage',at=0,width=span,sill=0,head=head,src=src)
        if depth > 0:
            opening['garage_leaf']=dict(offset_ft=offset,thickness_ft=depth)
        floor['openings'].append(opening)
