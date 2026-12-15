"""Register co-scaled roof framing references without installing unverified planes."""
from collections import Counter
from math import hypot
from statistics import median
import re

from auto_permit_roof import segments, text_rows


def fit_runs(source, target):
    """Fit matching complete lines; withhold every third distinct station."""
    reserve = {i: sorted({round(k*4) for k, *_ in source[i]})[1::3] for i in (0, 1)}
    pairs = [[[], []], [[], []]]
    for i in (0, 1):
        for k,l,h in source[i]:
            held = int(round(k*4) in reserve[i])
            for a,b,c in target[i]:
                if abs((h-l)-(c-b)) > .09:
                    continue
                shift = (a-k, (b+c-l-h)/2)
                if i:
                    shift = shift[::-1]
                pairs[held][i].append((round(k*4), shift, abs((h-l)-(c-b))/2))
    def matching(i, rows, xy):
        hits = {}
        for station, v, end in rows:
            error = hypot(abs(v[i]-xy[i]), abs(v[1-i]-xy[1-i])+end)
            if error <= .12 and error < hits.get(station, (float('inf'),))[0]:
                hits[station] = (error, v)
        return list(hits.values())
    votes = Counter(tuple(round(n*20) for n in v) for rows in pairs[0] for _,v,_ in rows)
    ranked = []
    for x,y in votes:
        xy=(x/20, y/20)
        hits = [matching(i, p, xy) for i,p in enumerate(pairs[0])]
        if not all(hits):
            continue
        samples = sum(hits, [])
        ranked.append((len(samples), -median(t[0] for t in samples), xy, samples))
    if not ranked:
        raise ValueError('No homologous roof reference runs on both axes')
    count, _, xy, samples = max(ranked)
    if any(n >= count-1 and hypot(a-xy[0],b-xy[1])>.2 for n,_,(a,b),_ in ranked):
        raise ValueError('Multiple roof reference translations')
    xy = tuple(median(v[i] for _,v in samples) for i in (0,1))
    hold = [matching(i,p,xy) for i,p in enumerate(pairs[1])]
    if not all(hold) or count + sum(map(len,hold)) < 5:
        raise ValueError('No independent roof reference endpoints on both axes')
    # An endpoint is a corner only where its perpendicular line meets it.
    corners = []
    for i in (0,1):
        j=1-i
        for k,l,h in source[i]:
            if round(k*4) not in reserve[i]:
                continue
            for end in (l,h):
                if not any(abs(s-end)<.035 and min(abs(lo-k),abs(hi-k))<.035 for s,lo,hi in source[j]):
                    continue
                p = (k,end) if i==0 else (end,k)
                p = tuple(a+b for a,b in zip(p,xy))
                for s,lo,hi in target[i]:
                    for t in (lo,hi):
                        q = (s,t) if i==0 else (t,s)
                        err = hypot(p[0]-q[0],p[1]-q[1])
                        if err <= 2/12 and any(abs(u-t)<.035 and min(abs(v-s),abs(w-s))<.035 for u,v,w in target[j]):
                            corners.append((i, p, err))
    return dict(offset_ft=list(xy), fitted_runs=count, withheld_runs_per_axis=list(map(len,hold)),
                held_out_corners=[dict(axis=i, xy_ft=list(p), error_in=e*12)
                                  for i,p,e in sorted(set(corners))])


def drawing_runs(page, rect, scale):
    result = {0: set(), 1: set()}
    for path in page.get_drawings():
        color = path.get('color')
        if not (color and max(color)<.65 and max(color)-min(color)<.1 and rect.contains(path['rect'])):
            continue
        for a,b in segments(path):
            a,b = (a[0]/scale,-a[1]/scale),(b[0]/scale,-b[1]/scale)
            for i in (0,1):
                j=1-i
                if abs(a[i]-b[i])<.015 and abs(a[j]-b[j])>=4:
                    result[i].add(tuple(round(v,3) for v in ((a[i]+b[i])/2,*sorted((a[j],b[j])))))
    # Keep all stations but prefer one occurrence per repeated segment.
    return {i:sorted(rows) for i,rows in result.items()}


def register_framing_reference(doc, floor_page, viewport, scale, floor_to_site, permit_hash):
    """Use the ventilation outline as a second source for the framing underlay."""
    pages = [(p.number+1,[t for t,_ in text_rows(p)]) for p in doc]
    vent = [n for n,rows in pages if any(re.fullmatch(r'ROOF VENTING(?:\s+@.+)?',t) for t in rows)]
    framing = [n for n,rows in pages if any(re.fullmatch(r'(?:#\d+\s+S\.Y\.P\.\s+)?ROOF FRAMING(?:\s+@.+)?',t) for t in rows)]
    if len(vent)!=1 or len(framing)!=1 or len({floor_page,*vent,*framing})!=3:
        raise ValueError('No unique roof venting and framing references')
    # Restrict to the shared building viewport, not sheet borders or schedules.
    # Detail geometry outside the floor viewing window is not a fit control.
    rect=viewport
    floor_ink=drawing_runs(doc[floor_page-1],rect,scale)
    vent_ink=drawing_runs(doc[vent[0]-1],rect,scale)
    framing_ink=drawing_runs(doc[framing[0]-1],rect,scale)
    links=[]
    for a,b,source,target in ((vent[0],floor_page,vent_ink,floor_ink),(framing[0],vent[0],framing_ink,vent_ink)):
        r=fit_runs(source,target)
        independent={(r['axis'],tuple(round(v,1) for v in r['xy_ft'])) for r in r['held_out_corners']}
        if len({axis for axis,_ in independent})<2 or len({point for _,point in independent})<2:
            raise ValueError(f'p{a} to p{b}: no distinct withheld drawn corners on both axes')
        links.append(dict(source_page=a,target_page=b,**r))
    offset=[sum(link['offset_ft'][i] for link in links) for i in (0,1)]
    max_error=sum(max(c['error_in'] for c in r['held_out_corners']) for r in links)
    if max_error>2:
        raise ValueError('Composed roof reference corner error exceeds 2 in')
    frame=[floor_to_site((x/scale+offset[0],-y/scale+offset[1])) for x,y in ((0,0),(1,0),(0,1))]
    return dict(status='registered',source_sha256=permit_hash,links=links,
                roof_page=framing[0],points_per_ft=scale,page_pt_to_site_ft=frame,
                max_held_out_corner_in=max_error,
                method='Co-scaled venting and framing underlay endpoints; independent corner holdouts on both axes',
                height_status='Roof planes, tier heights and wall-to-roof coverage unverified; nothing installed')
