"""Regression for permit room semantics on measured floor cells."""
import json
import os
from pathlib import Path
import subprocess
import sys

from validate import Ctx, run_check


ROOT = Path(__file__).resolve().parents[1]


def test_permit_laundry_is_the_cell_east_of_its_measured_door(tmp_path):
    subprocess.run([sys.executable, str(ROOT/'pipeline/parse_plan.py')],
                   env={**os.environ, 'PLAN_OUTPUT': str(tmp_path)}, check=True, capture_output=True)
    output = tmp_path/'house.json'
    house = json.loads((output if output.exists() else ROOT/'pipeline/out/liveoak/house.json').read_text())
    floor = house['floors'][1]
    laundry, = [r for r in floor['rooms'] if r['name'] == 'laundry']
    assert '6DE' in laundry['src'] and '74C' in laundry['src']
    assert 'permit' in laundry['nameSource'].lower()
    check = next(r['check'] for r in json.loads((ROOT/'tests/liveoak_acceptance.json').read_text()) if r['id'] == 21)
    floor['openings'] = [o for o in floor['openings'] if 'dxf:A28,A2A,' in o['src']]
    assert len(floor['openings']) == 1
    assert run_check(check, Ctx(house, None, None))[0] == 'PASS'
    floor['openings'].clear()
    assert run_check(check, Ctx(house, None, None))[0] == 'FAIL'
    assert not laundry.get('label')
