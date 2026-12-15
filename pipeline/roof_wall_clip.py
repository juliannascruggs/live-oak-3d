"""Intersect wall volumes with the actual roof planes, including both wall faces."""
from math import hypot

from shapely.geometry import Polygon
from shapely.ops import unary_union

from permit_roof import height, plane


def clip_story_walls(floor, facets, envelope=None, *, contain_exterior=False):
    skins=[(Polygon([p[:2] for p in f['vertices']]),plane(f['vertices'])) for f in facets]
    caps=unary_union([p for p,_ in skins])
    base,top=floor['z'],floor['z']+floor['ceiling']
    touched=[]
    # An interior line paired from the same facade ink must not occupy its
    # glazing. Trim against the full rough reveal, not just the pane plane.
    reveals=[]
    if envelope is not None:
        by_id={w['id']:w for w in floor['walls'] if w.get('exterior')}
        from shapely.geometry import LineString
        for o in floor.get('openings',[]):
            host=by_id.get(o['wall'])
            if host is None or o['kind'] not in ('window','slider','door','garage'):
                continue
            a,b=host['a'],host['b']
            length=hypot(b[0]-a[0],b[1]-a[1])
            if length<.01:
                continue
            point=lambda t:tuple(x+(y-x)*t/length for x,y in zip(a,b))
            reveals.append(LineString([point(o['at']),point(o['at']+o['width'])]).buffer(host['t']/2+.03,cap_style=2))
    reveal_union=unary_union(reveals)
    for w in floor['walls']:
        x,y=w['a']; dx,dy=w['b'][0]-x,w['b'][1]-y
        L=hypot(dx,dy); t=w['t']/2
        if L<.01: continue
        ux,uy=dx/L,dy/L
        def local(p):
            a,b=p[0]-x,p[1]-y
            return a*ux+b*uy,b*ux-a*uy
        ring=[(x+u*ux-v*uy,y+u*uy+v*ux) for u,v in [(0,-t),(L,-t),(L,t),(0,t)]]
        shape=Polygon(ring)
        sections=[]; found=False
        if envelope is not None and (contain_exterior or not w.get('exterior')):
            trimmed=shape.intersection(envelope.buffer(.015 if contain_exterior else -.002,join_style=2))
            if not contain_exterior and not w.get('exterior'):
                trimmed=trimmed.difference(reveal_union)
            found=shape.area-trimmed.area>1e-7
            shape=trimmed
            if shape.is_empty:
                w['roof_clip']=[]
                touched.append(w['id'])
                continue
        # At a stepped seam the lower plane owns the contact station. Inset
        # the higher section by a sub-millimeter to keep Float32 vertices on
        # their own side, without changing the roof or the structural datum.
        prior = Polygon()
        for p,eq in sorted(skins,key=lambda row:height(row[1],shape.centroid.coords[0])):
            hit=shape.intersection(p).difference(prior.buffer(.0001))
            prior=prior.union(p) if not hit.is_empty else prior
            for q in getattr(hit,'geoms',[hit]):
                if q.geom_type!='Polygon' or q.area<1e-7: continue
                # Keep the wall cap just below the single-sided roof skin so
                # the coincident triangles cannot alternate in the depth buffer.
                vertices=[(*local(a),height(eq,a)-base-.005) for a in list(q.exterior.coords)[:-1]]
                found |= min(a[2] for a in vertices)<top-base-.0001
                sections.append({'vertices':vertices})
        if found:
            for q in getattr(rest:=shape.difference(caps.buffer(.0001)),'geoms',[rest]):
                if q.geom_type=='Polygon' and q.area>1e-7:
                    sections.append({'vertices':[(*local(a),top-base) for a in list(q.exterior.coords)[:-1]]})
            w['roof_clip']=sections
            touched.append(w['id'])
    return touched
