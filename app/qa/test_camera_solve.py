import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))


class CameraTest(unittest.TestCase):
    def test_recovers_feet_from_oblique_view_with_bad_control(self):
        from camera_solve import solve_camera, intersect_plane

        rng = np.random.default_rng(42)
        points = rng.uniform([0, 0, 0], [20, 10, 12], (18, 3))
        # Camera looks along +Z with its image Y down.
        cam = points + [-6, -4, 36]
        pixels = cam[:, :2] / cam[:, 2:] * 925 + [600, 400]
        pixels[4] += [100, -85]
        result = solve_camera(points, pixels, (1200, 800))
        self.assertNotIn(4, result.inliers)
        self.assertLess(result.rms_px, 0.01)
        x = intersect_plane(result, [588.4375, 423.125], [0, 0, 4], [0, 0, 1])
        np.testing.assert_allclose(x, [5.5, 5, 4], atol=.005)

    def test_metric_jamb_delta_reports_a_five_foot_shift(self):
        from camera_solve import Camera, compare_jambs

        c = Camera(np.array([[100., 0, 200], [0, 100., 200], [0, 0, 1]]),
                   np.zeros(3), np.array([0, 0, 20]), (), 0.)
        result = compare_jambs(c, [[210, 200], [225, 200]], [0, 0, 0], [20, 0, 0],
                               [2, 5], [7, 10])
        self.assertEqual(result['scene_minus_photo_ft'], [5., 5.])
        self.assertEqual(result['plan_minus_photo_ft'], [0., 0.])
        self.assertFalse(result['pass'])

    def test_edited_photo_can_recover_effective_intrinsics(self):
        from camera_solve import solve_projective

        world = np.random.default_rng(2).uniform([0, 0, 0], [20, 10, 12], (12, 3))
        cam = world + [-6, -4, 36]
        xy = cam[:, :2] / cam[:, 2:]
        image = xy @ [[900, 0], [80, 750]] + [490, 460]
        solved = solve_projective(world, image, (1200, 800))
        np.testing.assert_allclose(solved.eye, [6, 4, -36], atol=.005)
        self.assertLess(solved.rms_px, .01)

    def test_projective_fit_minimizes_pixel_error(self):
        from camera_solve import solve_projective
        rng = np.random.default_rng(782)
        world = rng.uniform([0, 0, 0], [40, 20, 15], (24, 3))
        cam = world + [-16, -10, 46]
        image = cam[:, :2] / cam[:, 2:] @ [[1200, 0], [24, 1100]] + [980, 520]
        image += rng.normal(0, 1, image.shape)
        solved = solve_projective(world, image, (1600, 1067))
        # At a geometric least-squares minimum translating the principal
        # point cannot reduce residuals in either image axis.
        np.testing.assert_allclose((solved.project(world)[0] - image).mean(0), 0, atol=1e-5)

    def test_coplanar_control_cannot_solve_unknown_focal(self):
        from camera_solve import solve_camera

        with self.assertRaisesRegex(ValueError, 'noncoplanar'):
            solve_camera([[i, i**2, 0] for i in range(10)], [[i, i**2] for i in range(10)], (100, 100))
