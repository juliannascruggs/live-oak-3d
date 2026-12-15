from noted_clearance import landing_wall_faces


def test_depth_from_near_face_not_wall_center_or_platform_edge():
    def wall(name, a, b):
        return dict(id=name, a=a, b=b, t=.5)
    walls = [wall('back', (7.5, 0), (7.5, 3)), wall('south', (0, -.25), (4, -.25)),
             wall('north', (0, 3.25), (4, 3.25))]
    flight = dict(poly=[(0, 0), (4, 0), (4, 3), (0, 3)], run_dir=[1, 0])
    landing = dict(poly=[(4, 0), (7.5, 0), (7.5, 3), (4, 3)])
    r = landing_wall_faces(flight, landing, walls, True)
    assert (r['depth_in'], r['width_in'], r['screen']) == (39., 36., 'NO_SHORTFALL')
    broken = walls[:1] + walls[2:]
    assert landing_wall_faces(flight, landing, broken, True)['screen'] == 'UNVERIFIED'
    hole = [dict(wall='back', at=1., width=1.)]
    assert landing_wall_faces(flight, landing, walls, True, hole)['depth_in'] is None
