"""Derive facade skins from independently verified closed permit outlines."""
from math import dist

from shapely.geometry import LineString, Point, Polygon
from permit_roof import height, plane


def trim_skin(rows, facets, *, require_roof=False):
    """Stop a facade panel at the first enclosing roof plane above its base."""
    skins = [(Polygon([v[:2] for v in f['vertices']]), plane(f['vertices']))
             for f in facets if f.get('material') not in ('awning_metal', 'glass')]
    for row in rows:
        a,b,_,d = row['vertices']; base,top=a[2],d[2]
        line=LineString((a[:2],b[:2])); stations={0.,line.length}; intervals=[]
        for poly,eq in skins:
            hit=poly.buffer(.0001).intersection(line)
            for item in getattr(hit,'geoms',[hit]):
                if item.geom_type != 'LineString' or item.length < .0001:
                    continue
                u,v=sorted(line.project(Point(p)) for p in (item.coords[0],item.coords[-1]))
                start,end=tuple(line.interpolate(u).coords[0]),tuple(line.interpolate(v).coords[0])
                za,zb=height(eq,start),height(eq,end)
                if max(za,zb)<base-.01:
                    continue
                stations.update((u,v)); intervals.append((u,v,eq))
                if (za-top)*(zb-top)<0:
                    stations.add(u+(v-u)*(top-za)/(zb-za))
                if (za-base)*(zb-base)<0:
                    stations.add(u+(v-u)*(base-za)/(zb-za))
        # The lowest cover can change inside an overlap, not just at its edge.
        for i,(a,b,eq) in enumerate(intervals):
            for c,d,other in intervals[:i]:
                lo,hi=max(a,c),min(b,d)
                if hi-lo<.0001:
                    continue
                p,q=(line.interpolate(t).coords[0] for t in (lo,hi))
                za,zb=(height(eq,r)-height(other,r) for r in (p,q))
                if za*zb<0:
                    stations.add(lo+(hi-lo)*za/(za-zb))
        stations=sorted(stations)
        for u,v in zip(stations,stations[1:]):
            if v-u<.0001:
                continue
            p,q=(tuple(line.interpolate(t).coords[0]) for t in (u,v))
            mid=tuple(line.interpolate((u+v)/2).coords[0]); roofs=[eq for lo,hi,eq in intervals if lo<=(u+v)/2<=hi and height(eq,mid)>=base-.01]
            cap=min(roofs,key=lambda eq:height(eq,mid),default=None)
            if require_roof and cap is None:
                continue
            z0,z1=(max(base,min(top,height(cap,xy))) if cap else top for xy in (p,q))
            if max(z0,z1)>base+.0001:
                yield {**row,'vertices':[(*p,base),(*q,base),(*q,z1),(*p,z0)]}


def cut_assembled_glazing(floor, panes):
    """Cut parallel infill fragments at already installed, sourced glazing."""
    for pane in panes:
        a,b,c,_=pane['vertices']
        line=LineString([a[:2],b[:2]])
        for wall in floor['walls']:
            run=LineString([wall['a'],wall['b']])
            if run.length<.01 or not line.buffer(wall['t']/2+.05).covers(run):
                continue
            lo,hi=sorted(run.project(Point(p[:2])) for p in (a,b))
            if hi-lo<.9*run.length or (hi-lo)/line.length<.9:
                continue
            if any(o['wall']==wall['id'] for o in floor['openings']):
                continue
            floor['openings'].append(dict(id='assembled-glazing-'+wall['id'],wall=wall['id'],
                                        kind='opening',at=lo,width=hi-lo,sill=a[2]-floor['z'],
                                        head=c[2]-floor['z'],src=pane['src']))


def facade_skin(ring, floor, top, src, explicit=()):
    """Preserve modeled rough openings, projected onto the drawn outer face.

    Explicit entries are (jamb A, jamb B, sill, head, source) in plan feet;
    recovered apertures must also have a corresponding installed panel.
    """
    by_id = {w['id']: w for w in floor['walls']}
    apertures = list(explicit)
    for o in floor['openings']:
        w = by_id.get(o['wall'])
        if not w or not w['exterior'] or o['kind'] not in ('window','slider','door','garage'):
            continue
        a,b = w['a'],w['b']; length = dist(a,b)
        if length < .01 or o['at'] < -.001 or o['width'] <= 0 or o['at']+o['width'] > length+.001:
            # A rejected/oversized builder aperture has no installed pane.
            # Do not cut a second hole in the permit face for it.
            continue
        point = lambda t: tuple(x+(y-x)*t/length for x,y in zip(a,b))
        apertures.append((point(o['at']),point(o['at']+o['width']),o.get('sill') or 0,o.get('head') or 7,o['src']))
    bottom = floor['z']
    rows = []
    for a,b in zip(ring,ring[1:]):
        length = dist(a,b)
        if length < .001:
            continue
        u,v=((b[i]-a[i])/length for i in (0,1))
        project=lambda p:(p[0]-a[0])*u+(p[1]-a[1])*v
        point=lambda t:(a[0]+u*t,a[1]+v*t)
        cuts=[]
        for p,q,sill,head,_ in apertures:
            if max(abs((r[0]-a[0])*v-(r[1]-a[1])*u) for r in (p,q))>.48:
                continue
            lo,hi=sorted(map(project,(p,q)))
            lo,hi=max(0,lo),min(length,hi)
            if hi-lo>.04:
                cuts.append((lo,hi,bottom+sill,bottom+head))
        stations=sorted({0,length,*(x for c in cuts for x in c[:2])})
        for lo,hi in zip(stations,stations[1:]):
            cursor=bottom
            def add(low,high):
                if high-low>.0001 and hi-lo>.0001:
                    p,q=point(lo),point(hi)
                    rows.append(dict(name='Permit exterior face',src=src,
                                     vertices=[(*p,low),(*q,low),(*q,high),(*p,high)]))
            for start,end,z0,z1 in sorted(cuts,key=lambda c:c[2]):
                if start <= (lo+hi)/2 <= end:
                    add(cursor,min(z0,top)); cursor=max(cursor,z1)
            add(cursor,top)
    return rows
