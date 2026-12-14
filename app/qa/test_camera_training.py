import cv2
import numpy as np


def fixture():
    from camera_training import pixels
    size = (1000, 667)
    eye = np.array([2., 5., 11.])
    r = cv2.Rodrigues(np.array([2.91, .08, 1.01]))[0]
    q = np.r_[cv2.Rodrigues(r)[0].ravel(), eye, np.log(.64), -.09, -.07]
    center = eye + r[2] * 15
    lines = np.array([[p, p + 3*np.eye(3)[axis]] for axis in range(3)
                      for s in ([-3, 1, -1], [1, -3, 0], [2, 3, 2], [4, -2, -3])
                      for p in [center + s]])
    uv, _ = pixels(q, size, lines)
    return size, q, lines, uv


def test_refinement_recovers_camera_from_many_named_lines():
    from camera_training import refine, pixels
    size, truth, lines, uv = fixture()
    seed = truth + [.01, -.04, .02, .4, -.3, .5, .12, .09, .07]
    answer, rms = refine(seed, size, lines, uv)
    assert rms < .12
    uv2, _ = pixels(answer, size, lines)
    assert np.max(np.linalg.norm(uv2-uv, axis=-1)) < .6
    assert answer[7] < -.04 and answer[8] < -.04


def test_critic_does_not_feed_heldout_pixels_back_into_fit():
    from train_listing_cameras import attempts
    from camera_training import pixels
    size, truth, lines, uv = fixture()
    world = lines[::4, 0] + [[0,.5,.6],[.8,.5,0],[0,-.5,.6]]
    hold, _ = pixels(truth, size, world)
    clean = [{'id': str(i), 'world': p, 'pixel': v, 'angles': [0, 90]} for i,(p,v) in enumerate(zip(world, hold))]
    changed = [{**p, 'pixel': p['pixel']+[60,0]} for p in clean]
    seed = truth + [.01, -.04, .02, .4, -.3, .5, .12, .09, .07]
    good = next(attempts(size, uv, lines, [seed], clean, None))
    bad = next(attempts(size, uv, lines, [seed], changed, None))
    assert not bad['camera_holdouts_passed']
    assert bad['criticism'][0]['id'] in {'0','1','2'}
    assert all(row['dx_px'] < -45 for row in bad['criticism'])
    assert good['camera'] == bad['camera']


def test_missing_independent_evidence_never_gets_validated():
    from train_listing_cameras import attempts
    size, q, lines, uv = fixture()
    row = next(attempts(size, uv, lines, [q], [], 'Missing independent named junctions'))
    assert not row['camera_holdouts_passed']
    assert row['critic_verdict'] == 'Missing independent named junctions'


def test_room_eye_seeds_stay_inside_polygon_at_human_height():
    from camera_training import room_seeds
    room = np.array([[0,0],[5,0],[5,2],[1,2],[1,7],[0,7]], np.float32)
    seeds = room_seeds(room, 10, 1)
    assert len(seeds) >= 12
    for q in seeds:
        assert 13.5 <= q[4] <= 16
        assert cv2.pointPolygonTest(room, (q[3], q[5]), True) > 0


def test_radial_warp_uses_same_projection_for_mask_and_color():
    from camera_training import pixels, warp_maps
    size = (301, 251)
    q = np.r_[np.zeros(6), np.log(.6), .12, -.20]
    point = np.array([.4, -.22, 1.])
    ideal = q.copy(); ideal[8] = 0
    uv, _ = pixels(q, size, point)
    p, _ = pixels(ideal, size, point)
    x, y = np.rint(uv).astype(int)
    mx, my = warp_maps(q, size)
    assert np.linalg.norm([mx[y,x]-p[0],my[y,x]-p[1]]) < 1


def test_native_gate_rechecks_model_hash_and_distinct_landmarks():
    from listing_bake_audit import debate_cameras
    size, q, lines, uv = fixture()
    from camera_training import camera
    c = camera(q,size)
    p = {'sha256':'photo'}
    candidate = {'validated':True, 'round':1, **p, 'intrinsics':c['intrinsics'], 'eye_ft':c['eye'],
                 'rotation':c['rotation'], 'size_px':list(size), 'radial_k1':q[8],
                 'controls':[{'role':'holdout','id':str(i),'error_px':2.} for i in range(3)]}
    record = {'model_sha256':'glb','candidates':[candidate]}
    assert len(debate_cameras(p,record,size,'glb')) == 1
    assert not debate_cameras(p,record,size,'wrong-glb')
    assert not debate_cameras({'sha256':'wrong-photo'},record,size,'glb')
    candidate['controls'][1]['id'] = candidate['controls'][0]['id']
    assert not debate_cameras(p,record,size,'glb')


def test_semantic_mask_does_not_consult_model_raster():
    from camera_training import semantic_mask
    labels = np.array([[1,1,1,1,2,2,2,2],[1,1,1,1,2,2,2,2],[0,0,8,25,2,2,2,2],
                       [0,0,8,25,3,3,3,3],[0,0,8,25,3,3,3,3]], np.uint8)
    outer = semantic_mask(labels, 'exterior')
    inner = semantic_mask(labels, 'interior')
    assert outer[0,1] and outer[3,3] and not outer[4,7]
    assert inner[3,0] and inner[3,2] and inner[4,7] and not inner[0,1]
