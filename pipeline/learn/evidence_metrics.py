"""Score a candidate against evaluator-owned, page-local source annotations."""
import hashlib
import json
import math

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union


def score_controls(model, guide):
    """Coordinates are in the declared floor frame, not registration-fit to the candidate."""
    out = {}
    if not model or not guide:
        return out
    floors = {f.get('raster_page', f['level']): f for f in model['floors']}
    if len(floors) != len(model['floors']):
        return out
    matched, total = 0., 0.
    labels, count, errors = 0, 0, []
    for key, ref in guide['floors'].items():
        floor = floors.get(int(key), {})
        lines = unary_union([LineString([w['a'],w['b']]) for w in floor.get('walls',[])])
        marks = unary_union([LineString(w) for w in ref['walls']])
        # F1-like reciprocal scoring by length, not just drawing every line.
        if not marks.is_empty:
            band = 2/12
            total += marks.length + lines.length
            matched += marks.intersection(lines.buffer(band)).length + lines.intersection(marks.buffer(band)).length
        rooms = [(r,Polygon(r['poly'], r.get('holes',[]))) for r in floor.get('rooms',[])]
        if any(not p.is_valid for _,p in rooms):
            return {}
        for target in ref['rooms']:
            count += 1
            hits = [(r,p) for r,p in rooms if p.covers(Point(target['anchor']))]
            area = target['area_sf']
            if not math.isfinite(area) or area<=0:
                raise ValueError('Invalid marked room area')
            labels += len(hits)==1 and target['label'].casefold() in {l.casefold() for l in hits[0][0]['labels']}
            errors.append(abs(hits[0][1].area/area-1) if len(hits)==1 else 1.)
    if total:
        out['wall_recall'] = min(1., matched/total)
    if count:
        out['room_label_recall'] = labels/count
        out['room_area_error'] = max(errors)
    # No synthetic connectivity credit. Raster reader does not yet recover portals.
    return out


def fingerprint(guide):
    return hashlib.sha256(json.dumps(guide,sort_keys=True,allow_nan=False).encode()).hexdigest()
