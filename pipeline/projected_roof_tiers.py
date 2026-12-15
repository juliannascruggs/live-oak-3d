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


def projected_controls(doc, scale, roof_bounds):
    """Match opposite cardinal elevation extents to the roof plan, without scaling."""
    x0,y0,x1,y1=roof_bounds
    bounds=[(x0,x1),(y0,y1)]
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
            low,high=bounds[axis]
            # View titles describe the viewing direction in these sheets.
            sign=-1 if direction in ('SOUTH','WEST') else 1
            roof_ink=[(a,b) for a,b in ink if ceiling+.3*scale<min(a[1],b[1])
                      and max(a[1],b[1])<base-6.5*scale]
            xs=[x for line in roof_ink for x,y in line]
            # An opposite view may hide a short eave return behind a higher
            # roof. Require near-full extents and check the actual profile
            # endpoints separately before emitting any facet.
            if not xs or abs((max(xs)-min(xs))-(high-low))>scale:
                continue
            shift=(low+high-sign*(min(xs)+max(xs)))/2
            rows=[]
            for a,b in roof_ink:
                if abs(a[0]-b[0])<scale or abs(a[1]-b[1])<.2*scale:
                    continue
                u,v=sorted([(sign*x+shift,(base-y)/scale) for x,y in (a,b)])
                rows.append((u[0]/scale,v[0]/scale,u[1],v[1]))
            if rows:
                profiles[axis].append((page.number+1,direction,rows))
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


def projection_preview(doc, page, drawings, arrows, scale):
    """Partial elevation-backed mesh in roof sheet feet; never a placed roof.

    The same projection must agree at both endpoints. Conflicting height
    anchors or footprint gaps prevent substitution for the editor roof cap.
    """
    from shapely.affinity import scale as resize

    cells = tier_candidates(drawings,arrows,scale)
    if not cells:
        return {}
    controls = projected_controls(doc,scale,unary_union([p for p,_ in cells]).bounds)
    faces = []
    for poly, hits in cells:
        if len(hits)!=1:
            continue
        g, arrow = hits[0]
        shape = resize(poly,1/scale,1/scale,origin=(0,0))
        matches=[(n,d,z) for axis,views in controls.items() for n,d,profile in views
                 for z in anchor_by_profile(shape,g,axis,profile)]
        if not matches or max(m[2] for m in matches)-min(m[2] for m in matches)>.25:
            continue
        offset=median(m[2] for m in matches)
        sources=', '.join(sorted({f'p{n} {d.lower()}' for n,d,_ in matches}))
        parts = constrained_delaunay_triangles(shape).geoms if shape.interiors else [shape]
        for p in parts:
            faces.append(dict(src=f'pdf:p{page}: pitch arrow {arrow}; elevation {sources}',
                              vertices=[[round(x,5),round(-y,5),round(offset+g[0]*x+g[1]*y,5)]
                                        for x,y in list(p.exterior.coords)[:-1]]))
    return dict(coordinates='roof sheet feet, relative to the architectural finished floor',
                cells=len(cells),projected_faces=faces,
                elevation_pages=sorted({n for views in controls.values() for n,_,_ in views}),
                status='diagnostic only: elevation matches do not verify registration or coverage')
