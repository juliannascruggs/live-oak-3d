import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))
from camera_solve import solve_camera


def test_exif_focal_fixed_only_for_unwarped_export():
    from camera_solve import exif_intrinsics
    tags = {272: 'Canon EOS-1D X Mark III'}
    capture = {37386: 33}
    neutral = b'<x crs:HasCrop="False" crs:PerspectiveUpright="0" crs:LensProfileEnable="0" />'
    np.testing.assert_allclose(exif_intrinsics((1600, 1067), tags, capture, neutral)['matrix'],
                               [[1600*33/36, 0, 800], [0, 1600*33/36, 533.5], [0, 0, 1]])
    assert exif_intrinsics((1000, 667), tags, capture, neutral)['matrix'][0][0] == pytest.approx(916.667, abs=.001)
    for xmp in (neutral.replace(b'False', b'True'), neutral.replace(b'Upright="0"', b'Upright="3"'),
                neutral.replace(b'Enable="0"', b'Enable="1"')):
        row = exif_intrinsics((1600, 1067), tags, capture, xmp)
        assert row['nominal_focal_px'] == pytest.approx(1466.667, abs=.001)
        assert row['matrix'] is None and row['edited']
    assert exif_intrinsics((1600, 1067), tags, {}, neutral)['matrix'] is None


def test_fixed_intrinsics_recover_pose_and_wrong_focal_is_rejected():
    world = np.random.default_rng(29).uniform([0, 0, 0], [20, 12, 14], (16, 3))
    xyz = world + [-8, -6, 28]
    image = xyz[:, :2] / xyz[:, 2:] * 1466.6666666667 + [800, 533.5]
    K = np.array([[1466.6666666667, 0, 800], [0, 1466.6666666667, 533.5], [0, 0, 1.]])
    camera = solve_camera(world[:-2], image[:-2], (1600, 1067), matrix=K)
    np.testing.assert_array_equal(camera.matrix, K)
    np.testing.assert_allclose(camera.project(world[-2:])[0], image[-2:], atol=1e-5)
    K[:2, :2] *= 1.35
    with pytest.raises(ValueError, match='consensus'):
        solve_camera(world[:-2], image[:-2], (1600, 1067), .5, matrix=K)
