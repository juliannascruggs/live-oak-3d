"""Bind unplaced circulation labels only to independently enclosed plan ink."""
from shapely.geometry import Point, Polygon
from floor_support import recover_circulation


def leader_endpoint(label, axes, bounds, units_per_foot):
    """Thin axis-aligned leader starting at an exterior label, ending inside."""
    ppf = units_per_foot
    box = label['bbox_px']
    endpoints = set()
    for axis, rows in enumerate(axes):
        j = 1-axis
        for m, a, b, width in rows:
            if not (0 < width <= .045*ppf and 1.75*ppf <= b-a <= 9*ppf
                    and box[j]-.16*ppf <= m <= box[j+2]+.16*ppf):
                continue
            for start, end in ((a,b),(b,a)):
                if (box[axis]-.15*ppf <= start <= box[axis+2]+.15*ppf
                        and bounds[axis]+.25*ppf < end < bounds[axis+2]-.25*ppf):
                    endpoints.add((m,end) if axis else (end,m))
    return next(iter(endpoints)) if len(endpoints)==1 else None


def leader_cell(gray, anchor, seals, ppf):
    """Corroborate the leader target against two independent ink thresholds.

    Close only drawn apertures for segmentation, never for the physical model.
    Return the common interior, not an estimated full room area.
    """
    import cv2
    import numpy as np
    x,y = anchor
    pad = round(13*ppf)
    u,v = max(0,round(x)-pad),max(0,round(y)-pad)
    w,h = min(gray.shape[1],round(x)+pad),min(gray.shape[0],round(y)+pad)
    faces = []
    for cutoff in (90,152):
        ink = np.uint8(gray[v:h,u:w]<cutoff)
        k = max(3,round(.9*ppf))
        mask = (cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,k),np.uint8)) |
                cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((k,1),np.uint8)))
        for axis,a,b,m,t in seals:
            if axis and u <= round(m) < w:
                mask[max(0,round(a)-v):max(0,round(b)-v+1),round(m)-u] = 1
            elif not axis and v <= round(m) < h:
                mask[round(m)-v,max(0,round(a)-u):max(0,round(b)-u+1)] = 1
        _,ids,stats,_ = cv2.connectedComponentsWithStats(1-mask,connectivity=4)
        probes = {int(ids[round(y+dy*ppf)-v,round(x+dx*ppf)-u])
                  for dx,dy in ((.2,.2),(.2,-.2),(-.2,.2),(-.2,-.2))}
        hits=[]
        for idx in probes-{0}:
            a,b,c,d,area = stats[idx]
            if min(a,b,w-u-a-c,h-v-b-d)<=1 or not 18<=area/ppf**2<=90:
                continue
            rings,_ = cv2.findContours(np.uint8(ids==idx),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            if len(rings)!=1:
                continue
            pts = cv2.approxPolyDP(rings[0],max(1,.045*ppf),True).reshape(-1,2)
            if len(pts)>=3 and (face:=Polygon(pts+[u,v])).is_valid:
                hits.append(face)
        if len(hits)!=1:
            return None
        faces.append(hits[0])
    core = faces[0].intersection(faces[1]).buffer(0)
    if isinstance(core,Polygon) and core.area>=18*ppf**2 and core.buffer(.35*ppf).covers(Point(anchor)):
        return core
    return None


def bind_bath_leaders(floor, gray, axes, zoom, ppf, swings):
    """Split a witnessed bath core from a merged cell only; add no floor area."""
    from shapely.affinity import scale
    shell = Polygon(floor['outline'])
    def metric(point):
        return [point[0]/ppf,-point[1]/ppf]
    bounds = (shell.bounds[0]*ppf/zoom,-shell.bounds[3]*ppf/zoom,
              shell.bounds[2]*ppf/zoom,-shell.bounds[1]*ppf/zoom)
    for label in floor['labels']:
        if label['name']!='bath' or shell.covers(Point(label['at'])) or 'ocr_box_pt' not in label:
            continue
        end = leader_endpoint({'bbox_px':label['ocr_box_pt']}, axes, bounds, ppf/zoom)
        if end is None:
            continue
        core = leader_cell(gray, [x*zoom for x in end], swings, ppf)
        if core is None:
            continue
        core = scale(core, 1/ppf, -1/ppf, origin=(0,0))
        anchor = Point(metric([x*zoom for x in end]))
        options = []
        for room in floor['rooms']:
            poly = Polygon(room['poly'], room.get('holes',[]))
            piece = poly.intersection(core)
            if isinstance(piece,Polygon) and piece.area>=.8*core.area and piece.buffer(.12).covers(anchor):
                options.append((room,poly,piece))
        if len(options)!=1:
            continue
        room,poly,piece = options[0]
        rest = poly.difference(piece)
        if rest.geom_type == 'MultiPolygon':
            main = max(rest.geoms,key=lambda p:p.area)
            if rest.area-main.area > .12:
                continue
            # Assign only tiny disconnected contour slivers to the same split;
            # preserve the exact original area, never drop floor pixels.
            piece, rest = poly.difference(main), main
        at = anchor if piece.contains(anchor) else piece.representative_point()
        if (not isinstance(piece,Polygon) or not isinstance(rest,Polygon) or rest.is_empty or not rest.is_valid or
                any(piece.covers(Point(other['at'])) for other in floor['labels'] if other is not label)):
            continue
        def polygon(p):
            return dict(poly=list(p.exterior.coords)[:-1], holes=[list(r.coords)[:-1] for r in p.interiors],
                        area_sf=round(p.area,2))
        room.update(polygon(rest))
        page = floor['raster_page']
        floor['rooms'].append(dict(id=f'sr{page}_leader_{len(floor["rooms"])}', **polygon(piece),
            name='bath',display_name=label['display_name'],labels=[label['text']],
            src=f'pdf:p{page}:leader-and-ink-bounded-interior-core; full faces unverified'))
        label.update(leader_from=label['at'], leader_end_pt=list(end), at=list(at.coords[0]))


def recover_named_recesses(gray, shell, cells, labels, ppf):
    rows = []
    for face in recover_circulation(gray, shell, labels, ppf):
        if any(face.intersection(c).area > .02 * face.area for c in cells):
            continue
        matches = [l for l in labels if l['name']=='hall' and face.covers(Point(l['at']))
                   and not any(c.covers(Point(l['at'])) for c in cells)]
        if len(matches)==1:
            rows.append((matches[0],face))
    return rows
