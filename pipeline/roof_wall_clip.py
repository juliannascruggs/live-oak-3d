"""Intersect wall volumes with the actual roof planes, including both wall faces."""
from math import hypot

from shapely.geometry import Polygon
from shapely.ops import unary_union

from permit_roof import height, plane


def clip_story_walls(floor, facets):
    skins=[(Polygon([p[:2] for p in f['vertices']]),plane(f['vertices'])) for f in facets]
    caps=unary_union([p for p,_ in skins])
    base,top=floor['z'],floor['z']+floor['ceiling']
    touched=[]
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
