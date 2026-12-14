"""Validate generated fixture volumes against each story's exterior envelope."""
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Polygon, box
from shapely.prepared import prep
from math import ceil, hypot

TOL = 1 / 48  # 1/4 inch plan and floating point tolerance, in feet


def footprint(f):
    p = Polygon(f['poly'])
    if p.is_empty or p.area <= 0 or not p.is_valid:
        raise ValueError('invalid fixture footprint')
    # Must match the shape branch in build.js: these properties request a
    # polygon extrusion; otherwise the renderer builds a rotated bounding box.
    return p if {'mount', 'height', 'base'} & f.keys() else rotate(box(*p.bounds), f.get('rot', 0))


def fit_in_room(shape, room, clearance=1 / 12):
    """Translate an inferred footprint, preserving its size/orientation."""
    allowed = prep(room.buffer(-clearance, join_style=2))
    if allowed.covers(shape):
        return shape
    x, y, X, Y = room.union(shape).bounds
    best, distance = None, float('inf')
    for radius in range(1, ceil(12 * hypot(X-x, Y-y)) + 1):
        if radius**2 >= distance:
            break
        for i in range(-radius, radius+1):
            for dx, dy in ((i, -radius), (i, radius), *([(-radius, i), (radius, i)] if abs(i)<radius else [])):
                dd = dx**2 + dy**2
                if dd < distance:
                    candidate = translate(shape, dx/12, dy/12)
                    if allowed.covers(candidate):
                        best, distance = candidate, dd
    if best is None:
        raise ValueError('Inferred fixture does not fit the measured room')
    return best


def violations(house):
    issues = []
    for floor in house['floors']:
        shell = Polygon(floor['outline'])
        walls = [(w['id'], LineString([w['a'], w['b']]).buffer(w['t']/2, cap_style="flat"))
                 for w in floor['walls'] if w.get('exterior')]
        fixtures = [*floor.get('fixtures', ()), *floor.get('objects', ())]
        solids = []
        for f in fixtures:
            key = f"floor {floor['level']} {f['id']}"
            try:
                p = footprint(f)
            except (ValueError, TypeError, KeyError):
                issues.append(f'{key}: invalid fixture footprint')
                continue
            if 'roomId' in f:
                room = next((r for r in floor.get('rooms', []) if r['id']==f['roomId']), None)
                if not room or not Polygon(room['poly']).buffer(-1/12+1e-6, join_style=2).covers(p):
                    issues.append(f'{key}: inferred fixture lacks 1 in of room clearance')
            if not shell.buffer(TOL).covers(p):
                issues.append(f'{key}: outside exterior envelope')
            for wall, band in walls:
                if p.intersects(band) and p.intersection(band.buffer(-TOL)).area > TOL*TOL:
                    issues.append(f'{key}: penetrates exterior wall {wall}')
            solids.append((f, p))
        for f, p in solids:
            base = f.get('base', 0)
            if abs(base) <= TOL or f.get('mount') in ('wall', 'ceiling'):
                continue
            if not any(g is not f and 'height' in g and abs(g.get('base', 0)+g['height']-base)<=TOL
                       and q.buffer(TOL).covers(p) for g, q in solids):
                issues.append(f"floor {floor['level']} {f['id']}: unsupported base at {base:g} ft")
    return issues


def main():
    import json
    import sys
    from pathlib import Path
    house = json.loads(Path(sys.argv[1]).read_text())
    errors = violations(house)
    for error in errors:
        print(f'FAIL R67 {error}')
    if not errors:
        print('PASS R67 fixture clearance and support')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
