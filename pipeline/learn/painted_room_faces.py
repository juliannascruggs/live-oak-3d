"""Extract solid gray wall bands from native filled paths, not text positions."""
from shapely import set_precision
from shapely.geometry import Polygon, LineString, box
from shapely.ops import polygonize, unary_union


def painted_partitions(page, origin, ppf, scope, *, shade=(.65, .75)):
    ox,oy=origin
    def point(p):
        return (round(ox+p.x/ppf,5),round(oy-p.y/ppf,5))
    tiles=[]
    for d in page.get_drawings():
        fill=d.get('fill')
        if not fill or not (shade[0] < min(fill) <= max(fill) < shade[1] and max(fill)-min(fill)<.005):
            continue
        items=d['items']
        if len(items)==1 and items[0][0]=='re':
            r=items[0][1]; tile=box(*point(r.bl),*point(r.tr))
        elif len(items)>=3 and all(i[0]=='l' for i in items):
            # The CAD exporter packs triangles into one fill path; a shared
            # diagonal traversed twice is not a self-intersecting wall outline.
            lines = [LineString([point(a),point(b)]) for _,a,b in items]
            first,last = point(items[0][1]),point(items[-1][2])
            if first != last: lines.append(LineString([last,first]))
            tile=unary_union(list(polygonize(unary_union(lines))))
        else:
            continue
        if tile.is_valid and tile.area>1e-5 and scope.intersects(tile):
            tiles.append(set_precision(tile,.005))
    ink=unary_union(tiles).intersection(scope)
    # Form candidate bands from actual gray ink edge stations. A nearly
    # full-width core prevents trim, empty aperture and text-driven splits.
    out=[]
    from collections import defaultdict
    edges=defaultdict(list)
    for poly in getattr(ink,'geoms',[ink]):
        if poly.geom_type!='Polygon': continue
        for ring in (poly.exterior,*poly.interiors):
            for a,b in zip(ring.coords,list(ring.coords)[1:]):
                for axis in (0,1):
                    if abs(a[1-axis]-b[1-axis])<.006 and abs(a[axis]-b[axis])>.25:
                        edges[axis].append(((a[1-axis]+b[1-axis])/2,*sorted((a[axis],b[axis]))))
    for axis,line in edges.items():
        candidates=[]
        for i,(c,a,b) in enumerate(sorted(line)):
            for k,u,v in sorted(line)[i+1:]:
                t=k-c
                if t>.76: break
                lo,hi=max(a,u),min(b,v)
                if t<.26 or hi-lo<.75: continue
                core=box(lo,c+.035,hi,k-.035) if axis==0 else box(c+.035,lo,k-.035,hi)
                if ink.intersection(core).area >= .985*core.area:
                    candidates.append((hi-lo,(c+k)/2,lo,hi,t))
        for _,c,lo,hi,t in sorted(candidates,reverse=True):
            a,b=([lo,c],[hi,c]) if axis==0 else ([c,lo],[c,hi])
            segment=LineString([a,b]); mid=segment.interpolate(.5,normalized=True)
            if any(LineString([w['a'],w['b']]).distance(mid)<.10 for w in out): continue
            out.append(dict(id=f'paint{page.number+1}_{len(out)}',a=a,b=b,t=t,exterior=False,
                            src=f'pdf:p{page.number+1}:solid-gray-wall-ink'))
    return out


def backed_partitions(page, origin, ppf, scope, walls, *, shade=(.65, .75)):
    existing=unary_union([LineString([w['a'],w['b']]).buffer(w['t']/2,cap_style='flat') for w in walls])
    return [w for w in painted_partitions(page,origin,ppf,scope,shade=shade)
            if LineString([w['a'],w['b']]).difference(existing.buffer(.05)).length>.45]
