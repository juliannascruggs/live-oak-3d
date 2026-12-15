import pytest

from parse_plan_pdf import classify_floor_inventory


def face(id, x0, y0, x1, y1, labels=()):
    return dict(id=id, poly=[[x0,y0],[x1,y0],[x1,y1],[x0,y1]], labels=list(labels),
                area_sf=(x1-x0)*(y1-y0))


def test_count_only_supported_faces_without_changing_floor_mesh():
    main = face('living', 0, 0, 8, 10, ['LIVING'])
    hall = face('hall', 8.7, 0, 13, 10)
    dim = face('dimension-band', 0, 10, 14, 12)
    sliver = face('wall-sliver', 8.7, 0, 18, .25)
    shard = face('stair-cut', 1, 2, 1.2, 2.2)
    rooms = [main, hall, dim, sliver, shard]
    floor = dict(rooms=list(rooms), walls=[dict(id='portal', a=[8.35, 0], b=[8.35, 10], t=.5)],
                 openings=[dict(wall='portal', kind='opening', at=3, width=3, sill=0)])
    classify_floor_inventory(floor)
    assert floor['rooms'] == [main, hall]
    assert {r['id'] for r in floor['uncounted_floor_faces']} == {'dimension-band', 'wall-sliver', 'stair-cut'}
    assert floor['uncounted_floor_faces'][0]['poly'] == dim['poly']


@pytest.mark.parametrize('kind,sill',[('window',3),('door',2)])
def test_window_or_high_sill_is_not_walkable_room_evidence(kind,sill):
    room = face('unlabeled', .38, 0, 5, 10)
    floor = dict(rooms=[room], walls=[dict(id='wall', a=[0, 0], b=[0, 10], t=.5)],
                 openings=[dict(wall='wall', kind=kind, at=3, width=3, sill=sill)])
    classify_floor_inventory(floor)
    assert not floor['rooms']


def test_tiny_labeled_closet_and_traced_unlabeled_room_are_not_discarded():
    rooms = [face('closet',0,0,2,3,['CLOSET']), face('trace',3,0,6,3)]
    floor = dict(rooms=rooms, room_size_checks=[dict(room_id='trace', model_area_sf=9)], walls=[], openings=[])
    classify_floor_inventory(floor)
    assert floor['rooms'] == rooms
