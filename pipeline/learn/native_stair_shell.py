"""Recover a reviewed walk envelope from wall bands, never from a stair hull."""
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union


def recover_shell(old, walls, anchors, required):
    """Close bounded gaps only when the wall-derived result retains the old floor.

    Anchors and required stair ink choose between wall-derived envelopes; they
    cannot contribute geometry. Search radii are topology aids, not wall edits.
    """
    bands = [LineString([w['a'],w['b']]).buffer(w['t']/2,cap_style='square') for w in walls]
    solids = unary_union(bands)
    scored = []
    covered = {i for i,p in enumerate(anchors) if old.covers(p)}
    for radius in (1.7,2.1,2.4,2.8,3.2,3.8):
        closed = solids.buffer(radius).buffer(-radius)
        for part in getattr(closed,'geoms',[closed]):
            if not isinstance(part, Polygon) or part.is_empty:
                continue
            carrier = Polygon(part.exterior).simplify(.04)
            candidate = carrier.union(old)
            if not isinstance(candidate,Polygon) or carrier.intersection(old).area < .85*old.area:
                continue
            if required is not None and not candidate.buffer(2/12).covers(required):
                continue
            hits = {i for i,p in enumerate(anchors) if candidate.covers(p)}
            gains = len(hits - covered)
            repairs = required is not None and not old.buffer(2/12).covers(required)
            if gains or repairs:
                scored.append((-gains,radius,candidate.area,candidate))
    return min(scored,key=lambda x:x[:3])[-1] if scored else old
