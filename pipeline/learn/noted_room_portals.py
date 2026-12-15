"""Recover cropped swing arcs backed by a leaf and both native structural jambs."""
import math

from pymupdf import Rect
from shapely.geometry import LineString, Polygon


def clipped_swings(page, ppf, axes):
    from parse_plan_pdf import swing_jambs

    draws = page.get_drawings()
    results = set()
    for arc, leaf in zip(draws, draws[1:]):
        if (len(arc['items']) != 1 or arc['items'][0][0] != 'c' or
                len(leaf['items']) != 1 or leaf['items'][0][0] != 'qu' or
                not arc.get('width') or abs(arc['width']-(leaf.get('width') or 0))>.01):
            continue
        _, start, a, b, end = arc['items'][0]
        q = leaf['items'][0][1]
        corners = [q.ul,q.ur,q.ll,q.lr]
        for tip, base in ((start,end),(end,start)):
            tangent = (b-end) if base==end else (a-start)
            axis = 1 if abs(tangent.x)>abs(tangent.y) else 0
            if abs(tangent[1-axis]) < 4*abs(tangent[axis]):
                continue
            for u in corners:
                if math.dist(u,tip)>.12*ppf:
                    continue
                for hinge in corners:
                    radius=math.dist(hinge,u)
                    if not 1.75*ppf<=radius<=3.6*ppf or abs(hinge[1-axis]-base[1-axis])>.13*ppf:
                        continue
                    if not .55*radius <= math.dist(hinge,base) <= 1.45*radius:
                        continue
                    # Which side of the hinge contains the jamb? The arc
                    # endpoint at the wall witnesses its direction, not span.
                    far = list(hinge)
                    far[axis] += math.copysign(radius,base[axis]-hinge[axis])
                    tip_axis = list(hinge)
                    tip_axis[1-axis] += math.copysign(radius,tip[1-axis]-hinge[1-axis])
                    rect = Rect(min(far[0],tip_axis[0]),min(far[1],tip_axis[1]),
                                max(far[0],tip_axis[0]),max(far[1],tip_axis[1]))
                    hit = swing_jambs(rect,*axes,ppf,finish_offset=True)
                    if hit and hit[0]==axis:
                        results.add(tuple(round(x,3) for x in hit))
    return sorted(results)


def recover_clipped_portals(page, floor, origin, ppf, axes):
    from parse_plan_pdf import swing_returns

    seen = {o['wall'] for o in floor['openings']}
    ox,oy=origin
    def point(axis,u,v):
        return (ox+u/ppf,oy-v/ppf) if axis==0 else (ox+v/ppf,oy-u/ppf)
    from parse_plan_pdf import segments, swing_jambs
    regular = [r for arc in segments(page,ppf)[3] if (r:=swing_jambs(arc,*axes,ppf,finish_offset=True))]
    for axis,lo,hi,a,b in clipped_swings(page,ppf,axes):
        if any(r[0]==axis and max(abs(u-v) for u,v in zip(r[1:],(lo,hi,a,b)))<.04*ppf for r in regular):
            continue
        axis=int(axis)
        m=(a+b)/2
        line=LineString([point(axis,lo,m),point(axis,hi,m)])
        t=(b-a)/ppf
        band=line.buffer(t/2,cap_style='flat')
        hosts=[w for w in floor['walls'] if LineString([w['a'],w['b']]).intersection(band.buffer(.04)).length>.3]
        if any(w['id'] in seen for w in hosts):
            continue
        if not any(math.dist(l['at'],line.centroid.coords[0])<7 for l in floor['labels']
                   if l['name'] in ('closet','hall')):
            continue
        if any(LineString([w['a'],w['b']]).difference(band.buffer(.06)).length>.20 for w in hosts):
            continue
        rejected={w['id'] for w in hosts}
        floor['walls']=[w for w in floor['walls'] if w['id'] not in rejected]
        src=f'pdf:p{page.number+1}:clipped-cubic+leaf+structural-jambs'
        wid=f'clipped{page.number+1}_{len(floor["openings"])}'
        wall=dict(id=wid,a=point(axis,lo,m),b=point(axis,hi,m),t=t,exterior=False,src=src)
        floor['walls'].append(wall)
        floor['openings'].append(dict(wall=wid,kind='door',at=0,width=line.length,src=src))
        for i,(s,e) in enumerate(swing_returns(lo,hi,a,b,axes[axis],ppf)):
            ret=LineString([point(axis,s,m),point(axis,e,m)])
            if any(LineString([w['a'],w['b']]).buffer(.075).covers(ret) for w in floor['walls']):
                continue
            floor['walls'].append(dict(wall,id=f'{wid}-return{i}',a=point(axis,s,m),b=point(axis,e,m)))


def preview_underflight_doors(floor, flight, riser):
    """Do not extrude a default lintel through a documented flight over a door."""
    bank=Polygon(flight['poly'])
    rx,ry=flight['run_dir']
    start=min(rx*x+ry*y for x,y in flight['poly'])
    length=max(rx*x+ry*y for x,y in flight['poly'])-start
    walls={w['id']:w for w in floor['walls']}
    for o in floor['openings']:
        if not o['src'].endswith(':clipped-cubic+leaf+structural-jambs'):
            continue
        w=walls[o['wall']]
        line=LineString([w['a'],w['b']]); band=line.buffer(w['t']/2,cap_style='flat')
        if not bank.buffer(.015).covers(band):
            continue
        station=min(rx*x+ry*y for x,y in band.exterior.coords)-start
        bottom=(int(station/(length/(flight['steps']-1)))+1)*riser
        if not 7.5 < bottom < floor['ceiling']+.5:
            continue
        # This is a roofless route preview: the stair supplies the upper
        # boundary. No measured head or door leaf height is inferred.
        o.update(kind='opening',head=floor['ceiling'],
                 preview_note='under measured stair; no independent door head or soffit height')
