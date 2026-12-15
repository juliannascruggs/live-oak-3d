"""Cache-backed regression for the source-backed last spaces, including the mirror."""
import json
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon

from native_scale_build import build


@pytest.mark.parametrize('number', [4605, 4619, 4708])
def test_noted_spaces_have_real_floor(number, tmp_path):
    path = Path(__file__).resolve().parents[1] / f'corpus/data/{number}-tumalo-dr/city/permit_plans.pdf'
    if not path.is_file():
        pytest.skip('Private permit fixture not cached')
    build(path, tmp_path, {8,10}, [])
    ground, upper = json.loads((tmp_path/'whole-house-preview.json').read_text())['floors']
    assert not ground['unassigned_label_count'], ground['labeled_spaces']
    assert not upper['unassigned_label_count'], upper['labeled_spaces']
    by_id = {r['id']:r for f in (ground,upper) for r in f['rooms']}
    coats = [row for row in ground['labeled_spaces'] if row['text']=='COAT']
    assert len(coats)==2 and len({r['room_id'] for r in coats})==2
    for r in coats:
        face = by_id[r['room_id']]
        assert face['name']=='closet' and face['area_sf']<30
    patio, = [r for r in ground['rooms'] if "COV'D PATIO" in r['labels']]
    assert patio['name']=='porch' and patio['area_sf']>40
    assert not Polygon(ground['outline']).covers(Point(next(l['at'] for l in ground['labels'] if l['text']=="COV'D PATIO")))
