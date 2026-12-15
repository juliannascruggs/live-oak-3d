"""Verify a faceted partial swing against both painted jamb caps."""
from math import hypot


def swing_witness(page, lo, hi, top, bottom):
    width = hi-lo
    if not 18<=width<=36 or not 2<=bottom-top<=8:
        return False
    paths = [[(a,b) for op,*args in p['items'] if op=='l' for a,b in [args]]
             for p in page.get_drawings() if p['type']=='s']
    if not all(any(abs(a.x-x)<.1 and abs(b.x-x)<.1 and
                   min(a.y,b.y)<=top+.1 and max(a.y,b.y)>=bottom-.1
                   for path in paths for a,b in path) for x in (lo,hi)):
        return False
    for free, hinge in ((lo,hi),(hi,lo)):
        arc = [b for path in paths if len(path)>=3 for a,b in (path[0], path[-1][::-1])
               if hypot(a.x-free,a.y-top)<.25 and abs(b.y-top)>1 and
               abs(hypot(b.x-hinge,b.y-top)-width)<.7]
        leaf = any(hypot(a.x-hinge,a.y-top)<.15 and abs(b.y-top)>width*.55 and
                   abs(hypot(b.x-hinge,b.y-top)-width)<.7
                   for path in paths for u,v in path for a,b in ((u,v),(v,u)))
        if arc and leaf:
            return True
    return False


def repair_pantry(page, floor, offset):
    from shapely.geometry import Point, Polygon
    lo,hi,top,bottom=439.92,460.92,302.16,307.08
    if not swing_witness(page,lo,hi,top,bottom):
        return None
    x,y=offset
    u,v=lo/9+x,hi/9+x
    mid=y-(top+bottom)/18
    room, = [r for r in floor['rooms'] if 'PANTRY' in r['labels']]
    if not Polygon(room['poly'],room.get('holes',[])).covers(Point((u+v)/2,y-316/9)):
        return None
    # These two thin perpendicular returns beyond the jambs are kept. The
    # shelf backing beyond the pantry door is not a wall: it is drawn with
    # two returns that turn back into the same shelving bay.
    shelf = [w for w in floor['walls'] if w['src'].endswith(':pairs') and
             all(abs(a-b)<.003 for a,b in zip((*w['a'],*w['b']),
                (437.28/9+x,y-310.86/9,463.56/9+x,y-310.86/9))) and
             not any(o['wall']==w['id'] for o in floor['openings'])]
    if len(shelf)!=1:
        return None
    draws=page.get_drawings()
    if not all(any(p['type']=='s' and len(p['items'])==2 and abs(p['rect'].x0-437.28)<.08
                   and abs(p['rect'].x1-463.56)<.08 and abs(p['rect'].y0-s)<.08
                   and abs(p['rect'].y1-321)<.08 for p in draws) for s in (309.36,312.36)):
        return None
    floor['walls'].remove(shelf[0])
    src='pdf:p15:faceted-swing+painted-jambs+paired-shelf-returns'
    wid='pantry-measured-portal'
    floor['walls'].append(dict(id=wid,a=[u,mid],b=[v,mid],t=(bottom-top)/9,exterior=False,src=src))
    floor['openings'].append(dict(id=wid,wall=wid,kind='opening',at=0,width=(hi-lo)/9,sill=0,head=6.67,src=src))
    return dict(src=src,removed_shelf=shelf[0]['id'],portal_span_pt=[lo,hi])
