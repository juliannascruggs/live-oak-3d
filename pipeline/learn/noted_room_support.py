"""Bind a native room callout to its actual pointed-to cell."""
import math

from shapely.geometry import Point, Polygon


def bind_closet_leaders(page, floor, origin, ppf):
    """Use the inked leader, never the nearest room to the printed title."""
    if not any(l['name']=='closet' for l in floor['labels']):
        return
    shapes = [(r, Polygon(r['poly'], r.get('holes'))) for r in floor['rooms']]
    ox,oy=origin
    drawings=page.get_drawings()
    for label in floor['labels']:
        at=Point(label['at'])
        if label['name']!='closet' or any(p.covers(at) for _,p in shapes):
            continue
        targets={}
        for path in drawings:
            items=path['items']
            if (path['type']!='s' or not 0 < (path.get('width') or 0) < .04*ppf or
                    not 2 <= len(items) <= 4 or any(i[0]!='l' for i in items)):
                continue
            if any(math.dist(a[2],b[1])>.01*ppf for a,b in zip(items,items[1:])):
                continue
            def xy(p): return Point(ox+p.x/ppf,oy-p.y/ppf)
            for a,b in ((items[0][1],items[-1][2]),(items[-1][2],items[0][1])):
                near,tip=xy(a),xy(b)
                if near.distance(at)>1.5 or not 1.5 < near.distance(tip)<6:
                    continue
                for room,poly in shapes:
                    if not room['labels'] and 4<poly.area<100 and poly.buffer(-.08).covers(tip):
                        targets[room['id']] = (room,tip,path['seqno'])
        if len(targets)==1:
            room,tip,seq=next(iter(targets.values()))
            room['labels']=[label['text']]
            room['name']='closet'
            label.update(printed_at=label['at'],at=list(tip.coords[0]),src=f"{label['src']};ink-leader:{seq}")


def offplan_room_leaders(page, floor, origin, ppf, outline):
    """Trace the horizontal title leader to the bounded interior cell it enters."""
    from shapely.geometry import LineString
    ox,oy=origin
    def xy(p): return (ox+p.x/ppf,oy-p.y/ppf)
    paths=page.get_drawings()
    found=[]
    for label in floor['labels']:
        at=Point(label['at'])
        if label['name'] not in ('hall','powder') or outline.covers(at): continue
        options={}
        for d in paths:
            items=d['items']
            if d['type']!='s' or not .02*ppf < (d.get('width') or 0) < .03*ppf or not 2<=len(items)<=3 or any(i[0]!='l' for i in items): continue
            if any(math.dist(a[2],b[1])>.01*ppf for a,b in zip(items,items[1:])): continue
            a,b=map(xy,(items[0][1],items[-1][2]))
            if abs(a[1]-b[1])>.015: continue
            near,far=sorted((a,b),key=lambda p:Point(p).distance(at))
            if not .35<Point(near).distance(at)<1.8 or abs(near[1]-at.y)>.35 or not 1.5<math.dist(near,far)<6: continue
            if not outline.buffer(.06).covers(Point(far)): continue
            options[tuple(round(v,2) for v in far)]=(near,far,d['seqno'])
        if len(options)!=1: continue
        near,far,seq=next(iter(options.values()))
        line=LineString([near,far]); opened={o['wall'] for o in floor['openings']}
        removed=[]
        for w in floor['walls']:
            a,b=w['a'],w['b']
            if w['id'] in opened or w['exterior'] or not w['src'].endswith(':pairs') or abs(a[1]-b[1])>.01: continue
            if min(abs(a[1]+s*w['t']/2-far[1]) for s in (-1,1))>.025: continue
            edge=LineString([(a[0],far[1]),(b[0],far[1])]);
            if line.buffer(.03).intersection(edge).length>.88*edge.length:
                removed.append(w['id'])
        floor['walls']=[w for w in floor['walls'] if w['id'] not in removed]
        found.append((label, far,seq))
    return found


def bind_offplan_leaders(floor, leaders):
    for label, endpoint, seq in leaders:
        at=Point(endpoint)
        rooms=[r for r in floor['rooms'] if Polygon(r['poly'],r.get('holes')).covers(at)]
        if len(rooms)!=1: continue
        room=rooms[0]
        if label['name']=='powder' and (room['labels'] or room['area_sf']>45): continue
        room['labels'].append(label['text'])
        if label['name']=='powder': room['name']='powder'
        label.update(printed_at=label['at'],at=list(endpoint),src=f"{label['src']};ink-leader:{seq}")
