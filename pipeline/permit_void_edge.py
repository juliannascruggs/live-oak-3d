"""Locate an explicitly labelled orthogonal floor void against wall faces and rail ink."""
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union


def labelled_void(page, floor, ppf):
    anchors = {tuple(round(v, 2) for v in ((r.x0+r.x1)/2, (r.y0+r.y1)/2))
               for r in page.search_for('OPEN TO BELOW')}
    if not anchors:
        return []
    notes = [f'pdf:p{p.number+1}' for p in page.parent
             if '42" HIGH HORIZONTAL' in ' '.join(p.get_text().split()).upper()
             and 'GUARDRAIL' in p.get_text().upper()]
    lines = [{}, {}]
    for drawing in page.get_drawings():
        if not (drawing.get('width') and .18 <= drawing['width'] <= .5):
            continue
        for kind, *pts in drawing['items']:
            if kind != 'l':
                continue
            a, b = [tuple(round(v, 2) for v in (p.x/ppf, -p.y/ppf)) for p in pts]
            for axis in (0, 1):
                if a[1-axis] == b[1-axis] and abs(a[axis]-b[axis]) > 2:
                    lines[axis].setdefault(a[1-axis], set()).add(tuple(sorted((a[axis], b[axis]))))
    outline = Polygon(floor['outline']).buffer(0)
    walls = [LineString([w['a'],w['b']]).buffer(w['t']/2, cap_style='flat') for w in floor['walls']]
    solid=unary_union(walls).buffer(.04)
    rows=[]
    for x, y in anchors:
        p = (x/ppf,-y/ppf)
        candidates=set()
        for axis in (0,1):
            u,v = p[axis],p[1-axis]
            def pt(a,b): return (a,b) if axis == 0 else (b,a)
            def covers(spans,a,b):
                start=a
                for s,t in sorted(spans):
                    if s > start+.4:
                        break
                    start=max(start,t)
                return start >= b-.18
            for guard, spans in lines[axis].items():
                if not 2 < abs(guard-v) < 24:
                    continue
                # Merge collinear rail segments interrupted by narrow posts.
                for f,_ in sorted(spans):
                    if f>u or u-f>27:
                        continue
                    ends=sorted({t for s,t in spans if u<t<u+27})
                    for e in ends:
                        if not 5 < e-f < 30 or not covers(spans,f,e):
                            continue
                        if not any(.11 < abs(guard-k) < .20 and covers(ss,f,e) for k,ss in lines[axis].items()):
                            continue
                        side=1 if v>guard else -1
                        bounds=[]
                        for t in (f,e):
                            # Choose the adjoining modeled wall face at the label's row.
                            probe=LineString([pt(t-1.15,v),pt(t+1.15,v)])
                            hits=[g for w in walls if (g:=w.intersection(probe)).geom_type=='LineString' and g.length>.06]
                            stations=[(max if t==f else min)(c[axis] for c in g.coords) for g in hits]
                            bounds.append(min(stations,key=lambda s:abs(s-t),default=None))
                        l,r=bounds
                        if None in bounds or not l<u<r or any(abs(a-b)>.48 for a,b in zip(bounds,(f,e))):
                            continue
                        # Opposite wall must close the measured span, even if openings split its hosts.
                        for end in sorted({z for w in walls for z in (w.bounds[1-axis],w.bounds[3-axis]) if side*(z-v)>2},key=lambda z:abs(z-v)):
                            if abs(end-guard)>30:
                                break
                            shape=box(*pt(l,min(guard,end)),*pt(r,max(guard,end)))
                            if not outline.buffer(.09).covers(shape):
                                continue
                            far=LineString([pt(l+.10,end),pt(r-.10,end)])
                            if far.intersection(solid).length < .88*far.length:
                                continue
                            ledge=guard+side*.08
                            candidates.add((axis,round(l,3),round(r,3),round(ledge,3),round(end,3),round(guard,3)))
                            break
        # Nearby variants may be the two faces of the same guard or wall band.
        if candidates:
            best=max(candidates,key=lambda c:c[2]-c[1])
            candidates={c for c in candidates if c[2]-c[1]>=best[2]-best[1]-.3}
            if any(c[0]!=best[0] or max(abs(x-y) for x,y in zip(c[1:],best[1:]))>.4 for c in candidates):
                continue
            axis,a,b,g,end,rail=best
            def xy(u,v): return [u,v] if axis==0 else [v,u]
            rows.append(dict(poly=[xy(a,g),xy(b,g),xy(b,end),xy(a,end)],
                             edge=[xy(a,rail),xy(b,rail)],src=f'pdf:p{page.number+1}:open-to-below label, paired rail and enclosing walls',
                             **(dict(guard_height_ft=3.5, guard_height_src=notes[0]) if len(notes)==1 else {})))
    return rows
