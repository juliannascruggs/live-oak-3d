"""Regression check against the generated editor data (not pipeline/out)."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fpg_geometry import registration

APP = Path(__file__).resolve().parents[1]


def generated_plan():
    return json.loads((APP / 'plan-data.js').read_text().split('export default ', 1)[1].strip().removesuffix(';'))


def check_plan():
    data = generated_plan()
    if 'registration' not in data:
        raise ValueError('R18: rendered upper floor has no measured registration')
    r = data['registration']
    recomputed = registration(r['wallLines'], r['radiusIn'], r['toleranceIn'], r['minOverlapIn'])
    for key in ('applied', 'original'):
        if r[key] != recomputed[key]:
            raise ValueError(f'R18: {key} registration is not the measured result: {r[key]} vs {recomputed[key]}')
    dx, dz = r['applied']['shiftIn']
    # Upper starting vertex is the west/front exterior corner (DXF 6FD/708).
    exterior = r['wallLines'][1][r['wallHandles'][1].index('708')]
    expected = [(exterior[0][0]+dx)*data['feetPerUnit'], (exterior[0][1]+dz)*data['feetPerUnit']]
    if any(abs(a-b) > 1e-6 for a,b in zip(data['floors'][1]['outline'][0], expected)):
        raise ValueError('R18: searched registration not applied to the editor outline')
    print(f'PASS R18: {r["original"]["count"]} → {r["applied"]["count"]} matched wall-face spans; shift {(dx,dz)} in', flush=True)
    if not all(f.get('doors') for f in data['floors']):
        raise ValueError('R19: plan doors not generated')
    if not data.get('stair', {}).get('hole'):
        raise ValueError('R20: plan stair opening not generated')
    return data


if __name__ == '__main__':
    check_plan()
