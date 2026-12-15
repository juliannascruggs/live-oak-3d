from pathlib import Path

import pytest
from shapely.geometry import Polygon

from parse_plan_pdf import main
from permit_stairs import upper_return, reconcile_stair_ink


def test_return_terminal_ink_does_not_extend_neighboring_wall_across_exit():
    stair = dict(poly=[[0,0],[8,0],[8,7],[0,7]], flights=[{},
        dict(poly=[[0,0],[8,0],[8,3.5],[0,3.5]], run_dir=[-1,0], steps=10)])
    wall = dict(id='w', a=[-.495,7], b=[-.495,0], t=.409, src='pdf:p4:pairs')
    floor = dict(walls=[wall], openings=[], _ppf=18, _org=(0,0),
                 _stair_ink={'axes':{'v': ([(0,-63,0,.26),(-12.6,-126,-37,.26),
                                            (-12.6,-33,30,.26)], [])}})
    assert reconcile_stair_ink(floor, stair, True) == {'w'}
    assert [w['b'][1] for w in floor['walls']] == [3.5]


def test_real_upper_stair_wall_is_not_cut_without_terminal_ink():
    stair = dict(poly=[[0,0],[8,0],[8,7],[0,7]], flights=[{},
        dict(poly=[[0,0],[8,0],[8,3.5],[0,3.5]], run_dir=[-1,0], steps=10)])
    wall = dict(id='w', a=[-.495,7], b=[-.495,0], t=.409, src='pdf:p4:pairs')
    floor = dict(walls=[wall], openings=[], _ppf=18, _org=(0,0),
                 _stair_ink={'axes':{'v': ([(-5,-126,0,.51),(-13,-126,0,.51)], [])}})
    assert not reconcile_stair_ink(floor, stair, True)
    assert floor['walls'] == [wall]


def test_missing_landing_or_down_mark_does_not_make_a_full_stair():
    run = [(i * 16.5, 0, 63) for i in range(9)]
    other = [(i * 16.5, 70, 133) for i in range(9)]
    low = dict(level=0, z=0, _ppf=18, _page=0, _stair_ink=dict(runs=[('v', run)], up=[(-3, 31)]))
    top = dict(level=1, z=11.5, datum_src='pdf:p3:vertical-datum', _ppf=18, _page=1)
    ink = dict(runs=[('v', run), ('v', other)], down=[(-3, 100)])
    missing_landing = dict(ink, axes={'v': ([], [])})
    complete = dict(ink, axes={'v': ([], [(0,0,195,.6),(133,0,195,.6)])})
    assert upper_return(low, dict(top, _stair_ink=missing_landing)) is None
    assert upper_return(low, dict(top, _stair_ink=complete)) is not None
    assert upper_return(low, dict(top, _stair_ink=dict(complete, down=[]))) is None


def test_quarter_turn_requires_both_landing_edges_and_witnessed_terminals():
    from permit_stairs import quarter_turn
    ppf = 18
    # Travel right, then up. The lower plan shows only three of the common
    # tread stations and has a different drafting origin.
    first = [(24+15*i, 130, 190) for i in range(10)]
    second = [(55+15*i, 159, 219) for i in range(6)]
    ground = dict(level=0,z=0,_page=0,_ppf=ppf,_stair_ink=dict(
        axes={'v': ([(x+7,a+12,b+12,.24) for x,a,b in first[:3]],[])},up=[(25,171)]))
    h=[(*x,.24) for x in second]+[(190,159,219,.24),(130,24,159,.24),(190,24,219,.24)]
    v=[(*x,.24) for x in first]+[(219,55,190,.24),(159,55,130,.24)]
    top = dict(level=1,z=10,datum_src='pdf:p3',_page=1,_ppf=ppf)
    ink = dict(axes={'v': (v,h),'h':(h,v)},down=[(188,48)])
    stair, shift = quarter_turn(ground,dict(top,_stair_ink=ink))
    assert shift == pytest.approx((7/18,-12/18))
    assert stair['risers']==16
    assert [f['run_dir'] for f in stair['flights']]==[[1,0],[0,1]]
    assert Polygon(stair['landings'][0]['poly']).area==pytest.approx((60/18)**2,abs=.01)
    assert quarter_turn(ground,dict(top,_stair_ink=dict(ink,down=[]))) is None
    broken = v[:-2]+v[-1:]
    assert quarter_turn(ground,dict(top,_stair_ink=dict(ink,axes={'v':(broken,h),'h':(h,broken)}))) is None


def test_drawn_corner_riser_produces_two_ordered_treads_not_a_flat_landing():
    from permit_stairs import quarter_turn
    ppf = 18
    # Travel right, then up. The lower plan shows only three of the common
    # tread stations and has a different drafting origin.
    first = [(24+15*i, 130, 190) for i in range(10)]
    second = [(55+15*i, 159, 219) for i in range(6)]
    ground = dict(level=0,z=0,_page=0,_ppf=ppf,_stair_ink=dict(
        axes={'v': ([(x+7,a+12,b+12,.24) for x,a,b in first[:3]],[])},up=[(25,171)]))
    h=[(*x,.24) for x in second]+[(190,159,219,.24),(130,24,159,.24),(190,24,219,.24)]
    v=[(*x,.24) for x in first]+[(219,55,190,.24),(159,55,130,.24)]
    top = dict(level=1,z=10,datum_src='pdf:p3',_page=1,_ppf=ppf)
    ink = dict(axes={'v': (v,h),'h':(h,v)},down=[(188,48)])
    # Tile the drawn corner with two treads, anchored to the turn edges.
    diagonal = ((159, 130), (219, 190))
    raised = dict(top,z=10.8333,_stair_ink=dict(ink,diagonals=[diagonal]))
    stair, _ = quarter_turn(ground, raised)
    assert stair['risers'] == 17
    assert [p['step'] for p in stair['landings']] == [10,11]
    assert [len(p['poly']) for p in stair['landings']] == [3,3]
    assert stair['flights'][1]['base_step'] == 11
    assert sum(Polygon(p['poly']).area for p in stair['landings']) == pytest.approx((60/18)**2,abs=.01)
    # A clipped stroke or dense fill hatch is not evidence for another rise.
    for suspect in [[((174,145),(205,176))], [diagonal,((159,190),(219,130))]]:
        assert quarter_turn(ground,dict(raised,_stair_ink=dict(ink,diagonals=suspect))) is None


@pytest.mark.parametrize('key,pages,datums,risers', [
    ('hank', [3, 4], [5, 6, 7], 19),
    ('banister', [5, 6], [10, 11], 18),
])
def test_permit_return_stair_joins_two_finished_floors(tmp_path, key, pages, datums, risers):
    import json
    source = list((Path(__file__).parent / 'inputs').glob(f'*{key}*/city/permit_plans.pdf'))
    if not source:
        pytest.skip('cached permit PDF unavailable')
    main(str(source[0]), str(tmp_path), pages, datums)
    low, high = json.loads((tmp_path / 'house.json').read_text())['floors']
    stair, = low['stairs']
    assert stair['up_to'] == high['level']
    assert len(stair['flights']) == 2
    assert stair['flights'][0]['run_dir'] == [-v for v in stair['flights'][1]['run_dir']]
    assert 6 <= 12 * (high['z'] - low['z']) / risers <= 8
    assert stair['risers'] == risers
    assert f'p{pages[0]}' in stair['src'] and f'p{pages[1]}' in stair['src']
    assert not high['stairs']
    # The opening must remove room floor around both runs, not just mark the stair.
    hole = Polygon(high['stair_openings'][0]['poly'])
    assert all(hole.intersection(Polygon(r['poly'], r.get('holes', []))).area < .03 for r in high['rooms'])
    assert all(hole.intersection(Polygon(f['poly'])).area > .98 * Polygon(f['poly']).area for f in stair['flights'])
