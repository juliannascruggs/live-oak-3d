"""Floor support is not the same inventory as rooms or door openings."""
from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

# One thousandth of a foot removes coordinate-roundoff seams at mesh edges.
GRID = .001


def coverage(interior, faces):
    missing = interior.difference(unary_union(faces)).area
    ratio = 1 - missing/interior.area if interior.area else 0
    return dict(status='PASS' if ratio >= .98 else 'FAIL', ratio=round(ratio,6),
                interior_sf=round(interior.area,2), uncovered_sf=round(missing,2))


def recover_circulation(gray, shell, labels, ppf):
    """Recover a missed interior recess only from a bounded, adjoining ink cell.

    An OCR anchor selects the component but never supplies the shape. Keep
    this separate from the architectural shell and its room-area inventory.
    """
    import cv2
    import numpy as np

    result=[]
    for label in labels:
        x,y=label['at']
        anchor=Point(x,y)
        if (label['name']!='hall' or shell.covers(anchor) or shell.distance(anchor)>4*ppf or
                not (0<=round(x)<gray.shape[1] and 0<=round(y)<gray.shape[0])):
            continue
        pad=round(15*ppf)
        a,b=max(0,round(x)-pad),max(0,round(y)-pad)
        c,d=min(gray.shape[1],round(x)+pad),min(gray.shape[0],round(y)+pad)
        ink=np.uint8(gray[b:d,a:c]<200)
        k=max(3,round(.9*ppf))
        mask=(cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,k),np.uint8)) |
              cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((k,1),np.uint8)))
        _,ids,stats,_=cv2.connectedComponentsWithStats(1-mask,connectivity=4)
        idx=ids[round(y)-b,round(x)-a]
        u,v,w,h,area=stats[idx]
        if not idx or min(u,v,c-a-u-w,d-b-v-h)<=1 or not 12<=area/ppf**2<=125:
            continue
        regions,_=cv2.findContours(np.uint8(ids==idx),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if len(regions)!=1:
            continue
        outline=cv2.approxPolyDP(regions[0],max(1,.045*ppf),True).reshape(-1,2)
        if len(outline)<3:
            continue
        face=Polygon(outline+[a,b]).buffer(.09*ppf,join_style='mitre')
        if (not isinstance(face,Polygon) or not face.covers(anchor) or
                face.intersection(shell).area<.12*face.area or
                face.difference(shell).area<4*ppf**2):
            continue
        from room_audit import OUTDOOR
        if any(OUTDOOR.search(l['text']) and face.covers(Point(l['at'])) for l in labels):
            continue
        if not any(face.intersection(p).area>.8*face.area for p in result):
            result.append(face)
    return result


def complete_support(floor):
    """Patch the closed shell, retaining room polygons and physical blockers."""
    def poly(face):
        return set_precision(Polygon(face['poly'],face.get('holes',[])),GRID)

    shell=set_precision(Polygon(floor['outline']),GRID)
    recovery=[poly(f) for f in floor.get('circulation_traces',[])]
    shell=unary_union([shell,*recovery])
    openings={}
    for o in floor['openings']:
        if o['kind'] in {'door','opening'} and not o.get('sill') and not o.get('floor_offset'):
            openings.setdefault(o['wall'], []).append(o)
    walls=[]
    for w in floor['walls']:
        line=LineString([w['a'],w['b']])
        solid=line.buffer(w['t']/2,cap_style='flat')
        for o in openings.get(w['id'], []):
            lo,hi=max(0,o['at']),min(line.length,o['at']+o['width'])
            if hi>lo:
                aperture=LineString([line.interpolate(lo),line.interpolate(hi)])
                solid=solid.difference(aperture.buffer(w['t']/2+.01,cap_style='flat'))
        walls.append(set_precision(solid,GRID))
    voids=[poly(f) for f in floor.get('floor_voids',[]) if f.get('src')]
    interior=shell.difference(unary_union(walls+voids))
    rooms=[poly(r) for r in floor['rooms']]
    remainder=interior.difference(unary_union(rooms))
    parts=[p for p in getattr(remainder,'geoms',[remainder]) if isinstance(p,Polygon) and p.area>GRID**2]
    parts.sort(key=lambda p:(-p.area,p.bounds))
    page=floor['raster_page']
    faces=[dict(id=f'support{page}_{i}',name='circulation',poly=list(p.exterior.coords)[:-1],
                holes=[list(h.coords)[:-1] for h in p.interiors],src=f'pdf:p{page}:closed-shell-floor-support')
           for i,p in enumerate(parts)]
    return dict(uncounted_floor_faces=faces, floor_coverage=coverage(interior,rooms+parts))
