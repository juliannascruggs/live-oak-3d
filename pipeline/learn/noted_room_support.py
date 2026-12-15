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
