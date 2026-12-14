"""R67: use the rendered box, not only the source symbol or its center."""
from fixture_clearance import violations


def fixture(points, **fields):
    return dict(id='cab', kind='cabinet', poly=points, **fields)


def house(*fixtures):
    return {'floors': [dict(level=0, z=0, ceiling=9, outline=[(0,0),(10,0),(10,10),(0,10)],
                           walls=[dict(id='north', a=(0,.25), b=(10,.25), t=.5, exterior=True)],
                           fixtures=fixtures)]}


def test_flush_cabinet_passes_but_wall_penetration_fails():
    assert violations(house(fixture([(2,.5),(4,.5),(4,2),(2,2)]))) == []
    assert 'north' in violations(house(fixture([(2,.3),(4,.3),(4,2),(2,2)])))[0]


def test_rotated_render_box_not_just_source_polygon():
    pts=[(2,1),(4,1),(4,4),(2,4)]
    assert not violations(house(fixture(pts)))
    near=[(1,.6),(2,.6),(2,4.6),(1,4.6)]
    assert violations(house(fixture(near,rot=90)))


def test_unsupported_elevation_fails_but_wall_mounted_cabinet_passes():
    pts=[(2,.5),(4,.5),(4,2),(2,2)]
    assert 'unsupported' in violations(house(fixture(pts,base=4)))[0]
    assert not violations(house(fixture(pts,base=4,mount='wall')))


def test_footprint_cannot_bridge_concave_exterior_notch():
    h=house(fixture([(2,1),(8,1),(8,8),(2,8)]))
    h['floors'][0]['outline']=[(0,0),(10,0),(10,10),(7,10),(7,4),(3,4),(3,10),(0,10)]
    assert 'outside' in violations(h)[0]


def test_non_cabinet_placed_object_is_checked():
    h=house()
    h['floors'][0]['objects']=[dict(id='desk', kind='desk', poly=[(2,.3),(4,.3),(4,2),(2,2)])]
    assert any('desk: penetrates exterior wall north' in issue for issue in violations(h))


def test_inferred_placement_keeps_size_and_respects_concave_room():
    from fixture_clearance import fit_in_room
    from shapely.geometry import Polygon, box
    room=Polygon([(0,0),(10,0),(10,10),(7,10),(7,4),(3,4),(3,10),(0,10)])
    before=box(2,2,8,5)
    after=fit_in_room(before,room)
    assert after.area == before.area
    assert room.buffer(-1/12).covers(after)
