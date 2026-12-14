"""Reinject historical Live Oak reconstruction defects on three fresh builds.

This is a mutation gate, not a certification of the unmodified houses. Permit
parser output is the frozen fixture inventory unless an independent measurement
is supplied; the test measures loss between that inventory and the generated
scene, not omissions already present in the parser output.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

from shapely.geometry import Point, Polygon, box

from fixture_clearance import violations

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HOUSES = {
    'hank': ('4513-hank-ave', '3,4', '5,6,7'),
    'banister': ('4700-banister-ln', '5,6', '10,11'),
    'liveoak': None,
}
CASES = ('missing-room', 'cabinet-line-as-wall', 'window-wrong-wall',
         'window-wrong-station', 'window-wrong-width', 'window-wrong-height',
         'floating-foundation', 'invented-fence', 'wrong-floor-offset',
         'roof-not-covering', 'coplanar-overlap', 'unsupported-fixture-through-wall')


def fresh_parse(name, out):
    config = HOUSES[name]
    env = dict(os.environ, PLAN_OUTPUT=str(out))
    if config:
        slug, pages, datums = config
        pdf = HERE/'inputs'/slug/'city/permit_plans.pdf'
        command = ['parse_plan_pdf.py', str(pdf), str(out), '--pages', pages, '--datums', datums]
    else:
        command = ['parse_plan.py']
    with (out/'parse.log').open('w') as log:
        subprocess.run([sys.executable, str(HERE/command[0]), *command[1:]], cwd=ROOT,
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    return json.loads((out/'house.json').read_text())


def fixture(house):
    outlines = [Polygon(f['outline']).buffer(0) for f in house['floors']]
    solid = outlines[0]
    x, y, X, Y = solid.bounds
    # Synthetic grade and lot control: require the measured mesh to meet it.
    site = dict(lot=list(box(x-8, y-8, X+8, Y+8).exterior.coords)[:-1],
                lot_src='fixture:parcel', grade=-1.5, grade_src='fixture:grade', fences=[])
    points = []
    for p in outlines:
        x, y, X, Y = p.bounds
        samples = [Point(x+(X-x)*i/24, y+(Y-y)*j/24) for i in range(1, 24) for j in range(1, 24)]
        points.append([[q.x,q.y] for q in samples if p.buffer(-.15).contains(q)])
    if len(points) < 2 or any(not p for p in points):
        raise ValueError('Need two stories with usable roof/grade sample stations')
    return dict(house=house, site=site, interior=points)


def fixture_mutation(house):
    before = violations(house)
    broken = deepcopy(house)
    f = broken['floors'][0]
    w = next(w for w in f['walls'] if w.get('exterior'))
    x,y = [(a+b)/2 for a,b in zip(w['a'], w['b'])]
    f.setdefault('fixtures', []).append(dict(id='mutation:desk', kind='desk', base=2, height=3,
        poly=list(box(x-.65,y-.65,x+.65,y+.65).exterior.coords)[:-1], src='fixture:desk'))
    evidence = [e for e in violations(broken) if 'mutation:desk' in e and e not in before]
    caught = any('penetrates exterior wall' in e for e in evidence) and any('unsupported base' in e for e in evidence)
    return dict(status='CAUGHT' if caught else 'MISSED', check='pipeline/fixture_clearance.py#violations',
                baseline_issues=len(before), evidence=evidence)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--only', choices=HOUSES, nargs='+', default=list(HOUSES))
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        p.error('Choose a fresh output directory')
    report = {}
    for name in dict.fromkeys(args.only):
        folder = out/name
        folder.mkdir()
        try:
            house = fresh_parse(name, folder)
            path = folder/'frozen_fixture.json'
            path.write_text(json.dumps(fixture(house), indent=2)+'\n')
            found = subprocess.check_output(['node', str(HERE/'transfer_mutations.mjs'), str(path)], cwd=ROOT, text=True)
            cases = json.loads(found)
            cases['unsupported-fixture-through-wall'] = fixture_mutation(house)
            if set(cases) != set(CASES):
                raise ValueError(f'Case inventory mismatch: {set(cases)^set(CASES)}')
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            cases = {case: {'status':'UNEXERCISED', 'reason':str(exc)} for case in CASES}
        report[name] = cases
        (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print('Mutation | ' + ' | '.join(report))
    for case in CASES:
        print(case+' | '+' | '.join(rows[case]['status'] for rows in report.values()))
    return int(any(row['status'] != 'CAUGHT' for cases in report.values() for row in cases.values()))


if __name__ == '__main__':
    raise SystemExit(main())
