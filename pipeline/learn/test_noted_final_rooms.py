import json
from pathlib import Path

import pytest

from native_scale_build import build


@pytest.mark.parametrize('number', [4501, 4513, 4521, 4620])
def test_last_private_room_geometry(number, tmp_path):
    pdf = Path(__file__).resolve().parents[1] / f'corpus/data/{number}-tumalo-dr/city/permit_plans.pdf'
    if not pdf.is_file():
        pytest.skip('Private permit cache absent')
    build(pdf, tmp_path, {8, 10}, [])
    low, high = json.loads((tmp_path/'whole-house-preview.json').read_text())['floors']
    if number in (4501, 4620):
        bedroom, = [l for l in high['labeled_spaces'] if l['text'] == 'bedroom 4']
        assert bedroom['room_id']
        from shapely.geometry import LineString
        door, = [w for w in low['walls'] if w['id']=='portal0_5']
        mid = LineString([door['a'],door['b']]).interpolate(.5,normalized=True)
        across = LineString([(mid.x, mid.y-.2), (mid.x,mid.y+1.)])
        assert not any(w['id']!=door['id'] and LineString([w['a'],w['b']]).buffer(
            w['t']/2,cap_style='flat').intersection(across).length>.25 for w in low['walls'])
    if number == 4521:
        pdr, = [l for l in low['labeled_spaces'] if l['text'] == 'pdr']
        assert pdr['room_id'] and pdr['printed_at'] != pdr['at']
    else:
        assert (('w1_134' in high.get('rejected_swing_leaf_pairs', [])) if number == 4513
                else any(w['id'].startswith('w1_63-') and w['t'] < .31 for w in high['walls']))
