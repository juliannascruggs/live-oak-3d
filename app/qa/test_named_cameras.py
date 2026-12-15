import numpy as np


def test_two_pointers_must_agree_on_the_same_id():
    from named_listing_cameras import consensus
    points = {'jamb': {}, 'sill': {}, 'island': {}, 'missing': {}}
    a = {'jamb': [300, 200], 'sill': [600, 450], 'island': [700, 700], 'missing': [500, 500]}
    b = {'jamb': [306, 202], 'sill': [640, 450], 'island': [700, 700], 'missing': None}
    rows = consensus(points, a, b, (1000, 750))
    assert rows['jamb']['pixel'] == [303., 150.75]
    assert rows['island']['pixel'] == [700., 525.]
    assert 'pixel' not in rows['sill'] and 'pixel' not in rows['missing']


def test_reused_coordinates_cannot_count_as_agreement():
    from named_listing_cameras import consensus
    points = {'jamb': {}, 'sill': {}}
    a = {'jamb': [300, 200], 'sill': [300, 200]}
    b = {'jamb': [301, 200], 'sill': [299, 200]}
    results = consensus(points, a, b, (1000, 750))
    assert all(p['status'] == 'reused pointer coordinate' and 'pixel' not in p for p in results.values())


def test_holdout_cannot_change_fit_or_pass_when_displaced():
    from named_listing_cameras import solve_named
    from camera_training import look, pixels
    world = np.random.default_rng(5).uniform([-4,1,-4], [4,8,4], (15,3))
    size = (1000, 750)
    q = look(np.array([3.,5.,13.]), [0,4,0], .8)
    q[7] = .11
    uv, _ = pixels(q, size, world)
    rows = {f'{i:02}': {'world':w.tolist(), 'pixel':p.tolist(), 'angles':[0,90]}
            for i,(w,p) in enumerate(zip(world,uv))}
    good = solve_named(rows, size, 'fixture')
    assert good['validated'] and len([r for r in good['controls'] if r['role']=='holdout']) == 5
    held = next(r['id'] for r in good['controls'] if r['role']=='holdout')
    rows[held]['pixel'][0] += 30
    bad = solve_named(rows, size, 'fixture')
    assert not bad['validated']
    for k in ('intrinsics','rotation','eye_ft'):
        assert np.allclose(good[k], bad[k])
