"""Acceptance for fresh generated bundles; run after Chromium walk-source."""
import json
import sys
from pathlib import Path


def check(root):
    failures = []
    for house, targets in [('herndon', ['BED 1', 'BATH 1']), ('raleigh', ['PRIMARY CLOSET', 'DINING', 'OUTDOOR LIVING'])]:
        folder = root / house
        plan = json.loads((folder / 'house.json').read_text())
        floor = plan['floors'][0]
        walk = json.loads((folder / 'walk_route.json').read_text())
        for text in targets:
            label, = [l for l in floor['labeled_spaces'] if l['text']==text]
            rows = [r for r in walk['rooms'] if r['id']==label['room_id']]
            if not rows or not rows[0]['feet']:
                failures.append(f'{house}: {text}: no verified walk to supported target')
            if text == 'BED 1' and rows and rows[0].get('path'):
                xyz = rows[0]['path']
                if not any(.25 < y < 1.25 and x > 14 for x,y,z in xyz):
                    failures.append('herndon: bedroom route does not use the interior rise')
    assert not failures, '\n' + '\n'.join(failures)


if __name__ == '__main__':
    check(Path(sys.argv[1]))
