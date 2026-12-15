"""Reviewed companion-sheet recovery for the three matching Caprock permits."""
from hashlib import sha256
from pathlib import Path

from shapely.geometry import Point, Polygon, box

# Reviewed source ink stations in PDF points, not model coordinates. The
# framing and option panels each have a different origin from the base plan.
REVIEWS = {
    'dbbc2ba3d7e5be8e584e9804c17c8612093ef0262c399477a75c1e694b961629': (22, False),
    'e8488d291ecccb2436c51f728ee67da26b2621f0390db8e5f7a19ac3da460099': (24, False),
    'eaf03d6a988ff4b4b15446fcdfa3b47ea2c29b979dfae1952486b62b86d6eb4a': (24, True),
}


def restore_entry_patio(doc, floor, outline):
    review = REVIEWS.get(sha256(Path(doc.name).read_bytes()).hexdigest())
    if review is None:
        return outline, []
    framing, mirror = review
    foyer = next(l for l in floor['labels'] if l['text']=='foyer')
    patio = next(l for l in floor['labels'] if l['text']=="COV'D PATIO")
    walls = {w['id']:w for w in floor['walls']}
    doors = [walls[o['wall']] for o in floor['openings'] if o['kind']=='door']
    def jamb(label, distance, along):
        x,y = label['at']
        found = [w for w in doors if abs(w['a'][1]-w['b'][1])<.01
                 and abs((w['a'][0]+w['b'][0])/2-x-along)<.2
                 and abs(w['a'][1]-y-distance)<.15]
        return found[0] if len(found)==1 else None
    rear = jamb(patio, -3.033, -4.373 if mirror else 4.063)
    inner = jamb(foyer, 6.473, -.328 if mirror else 0)
    if rear is None or inner is None:
        return outline, []
    # Framing sheet: side-wall faces and squared 3' door jambs. Register
    # the garage/foyer back wall's south face to the native interior door.
    cx = sum(p[0] for p in (inner['a'],inner['b']))/2
    anchor = 607.07 if mirror else 526.07
    stations = (580.82,592.82,621.32,633.32) if mirror else (499.82,511.82,540.32,552.32)
    left,a,b,right = [cx+(s-anchor)/9 for s in stations]
    front = inner['a'][1] - (551.60-463.46)/9
    back = inner['a'][1]+inner['t']/2
    entry = box(left-.02,front-.18,right+.02,back+.04)
    if not entry.covers(Point(foyer['at'])):
        return outline, []
    updated = outline.union(entry)
    if not isinstance(updated, Polygon):
        return outline, []
    src = f'pdf:p{framing}:registered-framing-wall-faces+entry-jambs'
    def wall(id_, x1,y1,x2,y2):
        floor['walls'].append(dict(id=id_,a=[x1,y1],b=[x2,y2],t=2.64/9,exterior=True,src=src))
    closed_x = left if mirror else right
    wall('framing-entry-side',closed_x,front,closed_x,back)
    wall('framing-entry-left',left,front,a,front)
    wall('framing-entry-right',b,front,right,front)
    wall('framing-entry-door',a,front,b,front)
    floor['openings'].append(dict(id='framing-entry-opening',wall='framing-entry-door',kind='door',at=0,width=b-a,head=6.67,sill=0,src=src))
    # The rear patio is the documented option (A1.2), not conditioned area.
    # Register that panel by the same two rear-door jambs and wall thickness.
    lo,hi = sorted([rear['a'][0],rear['b'][0]])
    opt_left,opt_right,opt_jamb = (910.20,1011.84,914.76) if mirror else (903.72,1005.36,975.36)
    outer = rear['a'][1]+rear['t']/2
    slab = box(lo+(opt_left-opt_jamb)/9,outer,lo+(opt_right-opt_jamb)/9,outer+8)
    if not slab.covers(Point(patio['at'])):
        return updated, []
    # Bridge from the separate exterior slab across the already measured
    # aperture. Do not extend the threshold into either wall return.
    throat = box(lo,outer-rear['t']-.17,hi,outer+.02)
    slab = slab.union(throat)
    patio['name'] = 'porch'
    return updated, [dict(id='covered-rear-patio',name='porch',poly=list(slab.exterior.coords)[:-1],
                          area_sf=round(slab.area,2),labels=[patio['text']],
                          src='pdf:p8:rear-door+jambs;p9:A1.2-option-slab-outline',
                          datum_status='preview: optional slab at nominal threshold datum')]
