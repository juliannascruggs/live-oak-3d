from shapely.geometry import box

from noted_clearance import face_station, landing_check, stair_headroom


def test_landing_depth_uses_both_riser_stations_for_split_return():
    turn = dict(flights=[((10, 0, 70, 33), (-1, 0), 8), ((8, 36, 53, 69), (1, 0), 6)],
                landings=[(( -24, 0, 10, 34), 9), ((-24, 34, 8, 69), 10)])
    vertical=[(-24, 0, 69, .36)]
    result = landing_check(turn, ([], vertical), [8, 10], 9)
    assert [(r['depth_in'],r['depth_screen']) for r in result] == [(45.33,'NO_SHORTFALL'),(42.67,'SHORT')]
    assert all(r['bounding_strokes']['far'] and r['wall_face_status']=='UNVERIFIED' for r in result)
    assert not face_station([(-24,0,69,.12)], -24, 0, 34, 9)


def test_short_overlapping_soffit_fails_and_missing_vertical_evidence_stays_unverified():
    stair=dict(riser_inches=7.5, flights=[dict(poly=list(box(0,0,4,3).exterior.coords)[:-1],
                                             run_dir=[1,0],steps=5,base_step=3)],landings=[])
    assert stair_headroom(stair, box(0,0,4,3), box(0,0,8,7))['status']=='UNVERIFIED'
    found = stair_headroom(stair, box(0,0,2,3), box(0,0,8,7), soffit_in=120)
    assert found['status']=='FAIL' and found['interstory_minimum_in']==67.5
