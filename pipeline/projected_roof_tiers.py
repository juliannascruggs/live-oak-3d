"""Anchor vector roof faces to their drawn profile, independently of adjacent tiers."""
from collections import defaultdict
import re
from statistics import median

from shapely import constrained_delaunay_triangles, set_precision
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

from auto_permit_roof import center, printed_scales, segments, text_rows


def anchor_by_profile(poly, gradient, axis, profiles, tolerance=.25):
    """Offsets from whole pitch runs, checked at both homologous endpoints."""
    edges = []
    for a,b in zip(poly.exterior.coords,list(poly.exterior.coords)[1:]):
        if abs(a[axis]-b[axis])>1:
            edges.append(sorted((a,b),key=lambda p:p[axis]))
    offsets=[]
    for u,v,z0,z1 in profiles:
        for a,b in edges:
            if max(abs(u-a[axis]),abs(v-b[axis]))>tolerance:
                continue
            za=z0-sum(g*x for g,x in zip(gradient,a))
            zb=z1-sum(g*x for g,x in zip(gradient,b))
            if abs(za-zb)<=.08 and abs(z1-z0)>.2:
                offsets.append((za+zb)/2)
    return sorted(set(round(z,4) for z in offsets))


def register_profiles(cells, axis, profiles, *, sign, tolerance=.08):
    """Fit a translation from slope spans, withholding distinct plan stations."""
    edges = defaultdict(set)
    for poly, hits in cells:
        ring = list(poly.exterior.coords)
        for a,b in zip(ring,ring[1:]):
            a,b = sorted((a,b), key=lambda p:p[axis])
            u,v = a[axis],b[axis]
            if v-u < 2:
                continue
            for g,_ in hits:
                rise = sum(q*(end-start) for q,start,end in zip(g,a,b))
                if abs(rise) > .2:
                    edges[round(u,1)].add((u,v,rise))
    reserved = set(sorted(edges)[2::3])
    offsets = defaultdict(list)
    for station, spans in edges.items():
        for u,v,rise in spans:
            for a,b,z,w in profiles:
                (a,z),(b,w) = sorted(((sign*a,z),(sign*b,w)))
                if max(abs((v-u)-(b-a)),abs(rise-w+z)) <= tolerance:
                    offsets[station].append(((u+v)-(a+b))/2)
    fitted = [x for station, rows in offsets.items() if station not in reserved for x in rows]
    def witnesses(stations,x):
        return [s for s in stations if any(abs(d-x)<=tolerance for d in offsets[s])]
    ranked = sorted(((len(witnesses(set(offsets)-reserved,x)),x) for x in set(fitted)),reverse=True)
    if not ranked or ranked[0][0]<2:
        raise ValueError('Fewer than two projected profile fit stations')
    count,x = ranked[0]
    if any(n==count and abs(x-d)>2*tolerance for n,d in ranked):
        raise ValueError('Competing elevation translations')
    hold = witnesses(reserved,x)
    if not hold:
        raise ValueError('No withheld elevation profile agrees')
    values = [min(offsets[s],key=lambda v:abs(v-x)) for s in witnesses(set(offsets)-reserved,x)]
    return median(values),dict(fit_stations=count,held_out_stations=len(hold))


def projected_controls(doc, scale, cells):
    """Register cardinal elevation ink to the roof plan, without scaling."""
    profiles=defaultdict(list)
    for page in doc:
        rows=list(text_rows(page))
        if scale not in printed_scales(rows):
            continue
        titles=[(t.split()[0],center(r)[1]) for t,r in rows if re.fullmatch(r'(NORTH|SOUTH|EAST|WEST) ELEVATION',t)]
        if not titles:
            continue
        ink=[(a,b) for dr in page.get_drawings() if dr['type']=='s' and dr.get('color')==(0,0,0)
             and .05*scale <= (dr.get('width') or 0)<.12*scale and dr.get('dashes') in (None,'','[] 0')
             for a,b in segments(dr)]
        for direction,bottom in titles:
            ceiling=max([v for _,v in titles if v<bottom],default=0)
            ffe=[center(r)[1] for t,r in rows if re.fullmatch(r'FF\s*=\s*\d+\.\d+',t) and ceiling<center(r)[1]<bottom]
            if not ffe or max(ffe)-min(ffe)>scale/12:
                continue
            fy=median(ffe)
            # The elevation text sits above a drawn finish-floor rule. Require
            # a repeated long horizontal stroke at the same station.
            baselines=defaultdict(float)
            for (x,y),(u,v) in ink:
                if abs(y-v)<.04 and 0<y-fy<.5*scale and abs(u-x)>4*scale:
                    baselines[round(y,1)]+=abs(u-x)
            if not baselines:
                continue
            base=max(baselines,key=baselines.get)
            axis=int(direction in ('EAST','WEST'))
            # View titles describe the viewing direction in these sheets.
            sign=-1 if direction in ('SOUTH','WEST') else 1
            roof_ink=[(a,b) for a,b in ink if ceiling+.3*scale<min(a[1],b[1])
                      and max(a[1],b[1])<base-6.5*scale]
            side_rows=[]
            for a,b in roof_ink:
                if abs(a[0]-b[0])<scale or abs(a[1]-b[1])<.2*scale:
                    continue
                u,v=sorted([(x/scale,(base-y)/scale) for x,y in (a,b)])
                side_rows.append((u[0],v[0],u[1],v[1]))
            try:
                shift,audit = register_profiles(cells,axis,side_rows,sign=sign)
            except ValueError:
                continue
            projected = []
            for a,b,z,w in side_rows:
                u,v = sorted(((sign*a+shift,z),(sign*b+shift,w)))
                projected.append((u[0],v[0],u[1],v[1]))
            profiles[axis].append((page.number+1,direction,projected,audit))
    return profiles


def tier_candidates(drawings, arrows, scale):
    """Partition one noded edge graph; do not use overlapping filled hypotheses."""
    if not arrows:
        return []
    xs,ys=zip(*(p.coords[0] for p,*_ in arrows)); pile=[]
    for dr in drawings:
        if (dr['type']!='s' or dr.get('color')!=(0,0,0) or dr.get('dashes') not in (None,'','[] 0')
                or not .039*scale <= (dr.get('width') or 0) <= .10*scale):
            continue
        for a,b in segments(dr):
            if all(min(xs)-10*scale<x<max(xs)+10*scale and min(ys)-11*scale<y<max(ys)+11*scale for x,y in (a,b)):
                edge=LineString((a,b))
                if edge.length>=scale/3:
                    pile.append(set_precision(edge,scale/150))
    return [(p,hits) for p in polygonize(unary_union(pile)) if p.area>=6*scale**2
            and (hits:=[(g,k) for point,g,k in arrows if p.contains(point)])]


def assemble_projected_planes(cells, anchors, continuous_edges, occupied, *, tolerance=.25):
    """Propagate intercepts along evidenced continuous seams, never tier breaks.

    Coordinates and plane intercepts must already share the same metric frame.
    The caller must distinguish drawn continuous seams from projected overlap.
    """
    if not cells or not anchors or any(i not in range(len(cells)) for i in anchors):
        raise ValueError('Roof has unanchored planes or invalid anchors')
    graph = defaultdict(list)
    ink = unary_union([line for line in continuous_edges if line.length >= .1]).buffer(.01)
    for i,(a,g) in enumerate(cells):
        for j,(b,h) in enumerate(cells[:i]):
            if a.intersection(b).area > .035:
                raise ValueError('Ambiguous roof face overlap')
            common = a.boundary.intersection(b.boundary).intersection(ink)
            for edge in getattr(common, 'geoms', [common]):
                if edge.geom_type != 'LineString' or edge.length < .1:
                    continue
                delta = [sum((u-v)*x for u,v,x in zip(g,h,p)) for p in edge.coords]
                if max(delta)-min(delta) > .055:
                    raise ValueError('Continuous roof seam disagrees with drawn pitch')
                value = median(delta)
                graph[i].append((j,value))
                graph[j].append((i,-value))
    solved = dict(anchors)
    pending = list(solved)
    while pending:
        i = pending.pop()
        for j,delta in graph[i]:
            z = solved[i]+delta
            if j not in solved:
                solved[j] = z
                pending.append(j)
            elif abs(solved[j]-z) > tolerance:
                raise ValueError('Continuous roof seam disagrees with independently anchored height')
    if len(solved) != len(cells):
        raise ValueError('Roof has unanchored planes')
    if occupied.difference(unary_union([p for p,_ in cells]).buffer(1/12)).area > .25:
        raise ValueError('Roof coverage misses occupied geometry')
    return solved


def projection_preview(doc, page, drawings, arrows, scale):
    """Partial elevation-backed mesh in roof sheet feet; never a placed roof.

    The same projection must agree at both endpoints. Conflicting height
    anchors or footprint gaps prevent substitution for the editor roof cap.
    """
    from shapely.affinity import scale as resize

    cells = tier_candidates(drawings,arrows,scale)
    if not cells:
        return {}
    cells = [(resize(p,1/scale,1/scale,origin=(0,0)),hits) for p,hits in cells]
    controls = projected_controls(doc,scale,cells)
    faces = []
    face_checks = []
    for index, (shape, hits) in enumerate(cells):
        if len(hits)!=1:
            face_checks.append(dict(cell=index,status='multiple pitch arrows',arrows=[k for _,k in hits]))
            continue
        g, arrow = hits[0]
        matches=[(n,d,z) for axis,views in controls.items() for n,d,profile,_ in views
                 for z in anchor_by_profile(shape,g,axis,profile)]
        reason = ('no homologous sloped profile' if not matches else
                  'conflicting elevation heights' if max(m[2] for m in matches)-min(m[2] for m in matches)>.25 else
                  'matched')
        face_checks.append(dict(cell=index, status=reason, arrows=[arrow], views=sorted({d for _,d,_ in matches})))
        if reason != 'matched':
            continue
        offset=median(m[2] for m in matches)
        sources=', '.join(sorted({f'p{n} {d.lower()}' for n,d,_ in matches}))
        parts = constrained_delaunay_triangles(shape).geoms if shape.interiors else [shape]
        for p in parts:
            faces.append(dict(src=f'pdf:p{page}: pitch arrow {arrow}; elevation {sources}',
                              vertices=[[round(x,5),round(-y,5),round(offset+g[0]*x+g[1]*y,5)]
                                        for x,y in list(p.exterior.coords)[:-1]]))
    return dict(coordinates='roof sheet feet, relative to the architectural finished floor',
                cells=len(cells),projected_faces=faces,face_checks=face_checks,
                elevation_pages=sorted({n for views in controls.values() for n,_,_,_ in views}),
                registrations=[dict(page=n,view=d,**audit) for views in controls.values() for n,d,_,audit in views],
                status='diagnostic only: elevation matches do not verify registration or coverage')
