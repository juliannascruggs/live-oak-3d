import json
from pathlib import Path
import pytest
import pymupdf
from permit_windows import reconcile_windows
from roof_record_sets import BANISTER

ROOT=Path(__file__).resolve().parents[1]
CITY=ROOT/'build/scenes/4700-banister-ln/city'

@pytest.mark.skipif(not (CITY/'permit_plans.pdf').is_file(), reason='private city source unavailable')
def test_registered_banister_window_inventory():
    house=json.loads((CITY/'house.json').read_text())
    with pymupdf.open(CITY/'permit_plans.pdf') as doc:
        checks=reconcile_windows(doc,BANISTER,house)
    windows=[o for f in house['floors'] for o in f['openings'] if o['kind']=='window']
    assert len(windows)==25
    assert len({o['tag'] for o in windows})==25
    assert {o['head'] for o in windows[:10]}=={9}
    assert {o['head'] for o in windows[10:]}=={8}
    assert all(o['at']>=0 and o['width']>0 for o in windows)
    assert next(o for o in windows if o['tag']=='C2')['sill']==7.5
    assert next(o for o in windows if o['tag']=='O2')['sill']==6.5
    assert {r['previous'][0] for r in checks if not r['tag']}=={'o0_8','o1_10','o1_11'}
