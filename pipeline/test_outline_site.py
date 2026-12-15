from datetime import date

import pytest
from shapely.geometry import Polygon

from scene_pipeline import run_site_plan, write_json

OUTLINE = [(0, 0), (30, 0), (30, 12), (19, 12), (19, 25), (0, 25)]
TARGET = [(x+10, y+15) for x,y in OUTLINE]
LOT = [(0, 0), (100, 0), (100, 60), (0, 60)]
ROAD = {'paths': [[(-10,-8),(110,-8)]]}


def test_rigid_footprint_and_independent_front_check():
    from outline_site import match_outline
    transform, audit = match_outline(OUTLINE, (15,-1), [(1, Polygon(TARGET))], LOT, ROAD)
    assert transform((0,0)) == pytest.approx([10,15])
    assert audit['feature_id'] == 1 and audit['boundary_max_ft'] < .01
    with pytest.raises(ValueError, match='street'):
        match_outline(OUTLINE, (7,26), [(1, Polygon(TARGET))], LOT, ROAD)


@pytest.mark.parametrize('target', [Polygon([(50-x, y+15) for x,y in OUTLINE]),
                                    Polygon([(x*1.12+10,y*1.12+15) for x,y in OUTLINE]),
                                    Polygon([(x-10,y+15) for x,y in OUTLINE])])
def test_wrong_shape_scale_or_parcel_rejects(target):
    from outline_site import match_outline
    with pytest.raises(ValueError):
        match_outline(OUTLINE, (15,-1), [(1,target)], LOT, ROAD)


def test_two_matching_houses_are_not_one_placement():
    from outline_site import match_outline
    other = Polygon([(x+55,y+15) for x,y in OUTLINE])
    with pytest.raises(ValueError, match='unique'):
        match_outline(OUTLINE, (15,-1), [(1,Polygon(TARGET)),(2,other)], LOT, ROAD)


def test_permit_clearance_requires_explicit_finished_floor_and_agreement():
    from outline_site import minimum_floor_clearance
    note = 'FINISHED FLOOR SHALL BE A MINIMUM OF 12" ABOVE FINISHED GRADE'
    assert minimum_floor_clearance([(2,note),(4,note)]) == (1., [2,4])
    assert minimum_floor_clearance([(2,note),(4,note.replace('12','18'))]) is None
    assert minimum_floor_clearance([(2,note.replace('FINISHED FLOOR','FENCE'))]) is None


def test_reject_stale_or_unknown_capture_before_querying():
    from outline_site import capture_after_permit
    assert capture_after_permit({'applied_date':'2022-01-01'}, date(2023,1,1))
    assert not capture_after_permit({'applied_date':'2026-01-01'}, date(2023,1,1))
    assert not capture_after_permit({'applied_date':'2023-01-01'}, date(2023,1,1))
    assert not capture_after_permit({}, date(2023,1,1))
    assert not capture_after_permit({'applied_date':'2022-01-01',
                                     'building_permit':{'issue_date':'2023-02-01'}}, date(2023,1,1))


def test_site_fallback_keeps_failed_permit_receipt(tmp_path, monkeypatch):
    import scene_permits
    import outline_site
    from scene_pipeline import scene_dir
    path = scene_dir('123 Test St',tmp_path)
    path.mkdir()
    write_json(path/'topo.json', {'address':'123 TEST ST','status':'ready','generated_at':'abc'})
    monkeypatch.setattr(scene_permits, 'load_permit', lambda *args, **kwargs: ({}, path))
    def failed(*args):
        raise ValueError('site ink unreadable')
    monkeypatch.setattr(scene_permits, 'register_site', failed)
    monkeypatch.setattr(outline_site, 'register_outline_site', lambda *args: {'status':'ready','placement_route':'city_building_outline'})
    result = run_site_plan('123 Test St',root=tmp_path)
    assert result['placement_route'] == 'city_building_outline'
    assert result['permit_site']['reason'] == 'site ink unreadable'
    monkeypatch.setattr(scene_permits, 'register_site', lambda *args: {'status':'ready'})
    assert run_site_plan('123 Test St',root=tmp_path)['placement_route'] == 'permit_site_sheet'
