import pytest
from pathlib import Path
import pymupdf
from shapely.affinity import translate, scale
from shapely.geometry import Polygon
from mixed_site_shape import match_mixed_outline, recover_mixed_outline
from scene_registration import site_outline_diagnostics
import json


def test_cached_permit_slab_checks_house_plus_carport():
    city = Path(__file__).resolve().parents[1] / 'build/address-return-all/1703-pasadena-dr/city'
    if not (city/'permit_plans.pdf').exists():
        pytest.skip('Private permit replay input not available')
    with pymupdf.open(city/'permit_plans.pdf') as doc:
        source = json.loads((city/'house.json').read_text())
        lot = [(1282.56,452.304),(1678.56,452.304),(1678.56,1420.92),(1282.56,1420.92)]
        mixed = site_outline_diagnostics(doc[1],lot,7.2,geometry=True)
        built = recover_mixed_outline(doc,source,mixed['polygon'],7.2,mixed,2)
        assert built['audit']['iou'] > .999
        assert built['audit']['max_ft'] < .01
        assert min(built['audit']['withheld_stations_per_axis']) >= 1
        assert built['carport'].intersection(built['conditioned']).area < .001
        union = built['carport'].union(built['conditioned'])
        assert union.symmetric_difference(built['outline']).area < .001
        porches = built['porches']
        assert sorted(round(p['polygon'].area, 2) for p in porches) == [58.25,188.67]
        assert all(p['polygon'].intersection(union).area < .001 for p in porches)


def test_mixed_site_exact_shape_and_frozen_frame():
    floor = Polygon([(0,0),(30,0),(30,14),(12,14),(12,22),(0,22)])
    target = translate(floor,10,30)
    fit,audit = match_mixed_outline(floor,target)
    assert fit((0,0)) == pytest.approx((10,30))
    assert audit['max_ft'] < .001
    with pytest.raises(ValueError):
        match_mixed_outline(scale(floor,-1,1,origin=(0,0)),target)
    with pytest.raises(ValueError):
        match_mixed_outline(floor,translate(target,2,0),offset=(10,30))
