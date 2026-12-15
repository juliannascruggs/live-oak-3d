import json
from pathlib import Path

import pytest
from scene_permits import place_floors

INTAKE = Path(__file__).resolve().parents[1]/'build/scenes/4513-hank-ave'


def test_hank_opening_candidates_reconciled_to_city_ink():
    if not (INTAKE/'city/house.json').exists():
        pytest.skip('local city intake absent')
    topo=json.loads((INTAKE/'topo.json').read_text())
    site=json.loads((INTAKE/'lot-snapshot-site.json').read_text())
    placed=place_floors(topo,site,INTAKE)
    checks=placed['checks']
    assert checks['unresolved_opening_hosts']==[]
    import math
    walls={w['id']:w for f in placed['house']['floors'] for w in f['walls']}
    for ident,minimum in [('w1_238',3.9),('w0_156',15.85)]:
        w=walls[ident]
        assert math.dist(w['a'],w['b'])>minimum, f'{ident} ends before the drawn corner'
    bay=walls['w1_31']
    assert math.dist(bay['a'],bay['b'])==pytest.approx(11,abs=.02)
    assert 'w1_55' not in walls and 'w1_56' not in walls
    assert len({r['id'] for r in checks['hank_openings']})==13
    assert len([o for o in placed['house']['floors'][1]['openings'] if o['wall']=='w1_31'])==3
    stair=next(r for r in checks['hank_openings'] if r['id']=='o1_17')
    assert stair['host']=='w1_180' and stair['path']==188
    openings={o['id']:o for f in placed['house']['floors'] for o in f['openings']}
    assert not {'o0_5','o1_6','o1_13','o1_14','o1_15','o1_19'} & openings.keys()
    for i,spec in {'o0_17':(3,3,8),'o0_18':(3,1,8),'o1_7':(3,3,7),
                   'o1_11':(2.5,4.5,8),'o1_12':(2.5,4.5,8),
                   'o1_18':(2.5,3,7)}.items():
        assert tuple(openings[i][k] for k in ('width','sill','head'))==pytest.approx(spec,abs=.25)
