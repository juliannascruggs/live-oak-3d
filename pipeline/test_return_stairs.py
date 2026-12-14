from pathlib import Path

import pytest
from shapely.geometry import Polygon

from parse_plan_pdf import main
from permit_stairs import upper_return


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
