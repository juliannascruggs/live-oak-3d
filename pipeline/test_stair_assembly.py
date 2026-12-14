from parse_plan_pdf import reject_incomplete_stairs


def test_six_visible_treads_are_not_a_full_story_and_no_phantom_attic_stairs():
    floors = [dict(level=0,z=0,stairs=[dict(treads=6,up_to=1,src='pdf:p3:treads')]),
              dict(level=1,z=11.688,stairs=[dict(treads=9,up_to=2,src='pdf:p4:treads')])]
    reject_incomplete_stairs(floors)
    assert not any(f['stairs'] for f in floors)
    assert floors[0]['stair_unresolved'][0]['src'] == 'pdf:p3:treads'
    assert floors[1]['stair_unresolved'][0]['src'] == 'pdf:p4:treads'



