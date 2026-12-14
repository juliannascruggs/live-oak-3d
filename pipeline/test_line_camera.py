import unittest
import cv2
import numpy as np


class LineCameraTest(unittest.TestCase):
    def test_recovers_pose_from_lines_and_two_anchors(self):
        from line_camera import solve, project
        size = (1000, 667)
        k = np.array([[720., 0, 500], [0, 720, 333.5], [0, 0, 1]])
        r = cv2.Rodrigues(np.array([2.91, .08, 1.01]))[0]
        eye = np.array([2., 4.8, 11.])
        center = eye + r[2] * 15
        data = []
        for axis in range(3):
            for shift in ([-2, 1, -1], [1, -1, 0], [2, 1, 2]):
                p = center + shift
                data.append((axis, project(k, r, eye, [p, p + 4*np.eye(3)[axis]])))
        world = center + [[-2, -1, 0], [2, 2, -1], [1, -1, 1], [-1, 3, 2]]
        uv = project(k, r, eye, world)
        pose = solve(size, data, world[:2], uv[:2], eye, world[2:], uv[2:])
        self.assertTrue(pose['validated'])
        np.testing.assert_allclose(pose['eye_ft'], eye, atol=1e-5)
        self.assertAlmostEqual(pose['intrinsics'][0][0], 720, places=4)
        bad = solve(size, data, world[:2], uv[:2], eye, world[2:], uv[2:] + 40)
        self.assertFalse(bad['validated'])
        np.testing.assert_allclose(bad['eye_ft'], pose['eye_ft'])
        self.assertEqual(bad['rotation'], pose['rotation'])
        with self.assertRaisesRegex(ValueError, 'three|Manhattan'):
            solve(size, [row for row in data if row[0] != 1], world[:2], uv[:2], eye, world[2:], uv[2:])
        with self.assertRaisesRegex(ValueError, 'must be distinct'):
            solve(size, data, world[:2], uv[:2], eye, world[[0, 3]], uv[[0, 3]])
