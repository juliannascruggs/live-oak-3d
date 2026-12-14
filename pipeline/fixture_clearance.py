"""Validate generated fixture volumes against each story's exterior envelope."""
from shapely.affinity import rotate
from shapely.geometry import LineString, Polygon, box

TOL = 1 / 48  # 1/4 inch plan and floating point tolerance, in feet


def footprint(f):
    p = Polygon(f['poly'])
    if p.is_empty or p.area <= 0 or not p.is_valid:
        raise ValueError('invalid fixture footprint')
    # Must match the shape branch in build.js: these properties request a
    # polygon extrusion; otherwise the renderer builds a rotated bounding box.
    return p if {'mount', 'height', 'base'} & f.keys() else rotate(box(*p.bounds), f.get('rot', 0))


def violations(house):
    issues = []
    for floor in house['floors']:
        shell = Polygon(floor['outline'])
        walls = [(w['id'], LineString([w['a'], w['b']]).buffer(w['t']/2, cap_style="flat"))
                 for w in floor['walls'] if w.get('exterior')]
        fixtures = floor.get('fixtures', ())
        solids = []
        for f in fixtures:
            key = f"floor {floor['level']} {f['id']}"
            try:
                p = footprint(f)
            except (ValueError, TypeError, KeyError):
                issues.append(f'{key}: invalid fixture footprint')
                continue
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
