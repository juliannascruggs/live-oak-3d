"""Owner regressions against fresh pipeline output, not checked-in artifacts."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from validate import Ctx, run_check

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def house(tmp_path_factory):
    out = tmp_path_factory.mktemp('owner-plan')
    result = subprocess.run([sys.executable, str(ROOT / 'pipeline/parse_plan.py')],
                            capture_output=True, text=True, env={**os.environ, 'PLAN_OUTPUT': str(out)})
    assert result.returncode == 0, result.stderr
    return json.loads((out / 'house.json').read_text())


def owner_check(house, number):
    row = next(r for r in json.loads((ROOT / 'tests/liveoak_acceptance.json').read_text()) if r['id'] == number)
    state, detail = run_check(row['check'], Ctx(house, None, None))
    assert state == 'PASS', detail


def test_living_fixtures_are_in_generated_plan(house):
    owner_check(house, 17)
    fixtures = {f['kind']: f for f in house['floors'][0]['fixtures']}
    assert fixtures['skylight']['mount'] == 'ceiling'
    assert all('photo:' in fixtures[k]['src'] for k in ('desk', 'fireplace', 'skylight'))


def test_primary_suite_fitout_is_not_classified_as_a_living_room(house):
    owner_check(house, 22)
    fixtures = {f['id']: f for f in house['floors'][1]['fixtures']}
    assert fixtures['primary-builtin']['kind'] == 'builtin'
    assert fixtures['primary-desk']['kind'] == 'desk'


def test_west_masonry_is_registered_to_a_wall_not_relabelled_opposite_side(house):
    from facade_evidence import apply_reviewed_finishes

    facades = {'sides': {'east': {'floors': {'0': {'zones': [
        {'material': 'cmu_gray', 'from': 0, 'to': 1, 'src': 'photo:street'}]}}}}}
    evidence = json.loads((ROOT / 'pipeline/facade_evidence.json').read_text())
    predicate = {'type': 'material_present', 'side': 'west', 'floor': 0, 'material': 'cmu_gray'}
    assert run_check(predicate, Ctx(None, facades, None))[0] == 'FAIL'
    apply_reviewed_finishes(facades['sides'], evidence)
    assert run_check(predicate, Ctx(None, facades, None))[0] == 'PASS'
    zone, = facades['sides']['west']['floors']['0']['zones']
    assert zone['wallMarks'] and len(zone['photos']) >= 2
    wall, = [w for w in house['floors'][0]['walls']
             if set(zone['wallMarks']) <= set(w['src'].replace('dxf:', '').split(','))]
    assert wall['exterior']
    assert facades['sides']['east']['floors']['0']['zones'][0]['src'] == 'photo:street'
    with pytest.raises(ValueError, match='Invalid reviewed finish'):
        apply_reviewed_finishes({}, [{**evidence[0], 'photos': ['same', 'same']}])


def test_ground_suite_has_real_shower_symbol(house):
    owner_check(house, 15)
    shower, = [f for f in house['floors'][0]['fixtures'] if f['kind'] == 'shower']
    assert {'116', '117'} <= set(shower['src'].split(':', 1)[1].split(' (')[0].split(','))
