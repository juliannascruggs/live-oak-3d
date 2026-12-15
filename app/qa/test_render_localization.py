import unittest

import cv2
import numpy as np

import render_localization as local


class Localization(unittest.TestCase):
    def test_room_grid_and_polygon_exclusion(self):
        poly = [[0, 0], [6, 0], [6, 3], [3, 3], [3, 6], [0, 6]]
        poses = list(local.room_views(poly, 0))
        self.assertGreater(len(poses), 100)
        for q in poses:
            self.assertGreater(cv2.pointPolygonTest(np.float32(poly), tuple(q[[3, 5]]), True), 0)
            self.assertTrue(4 <= q[4] <= 6)

    def test_depth_is_unprojected_in_world_feet_and_rejects_edges(self):
        code = 10 * 16384
        depth = np.zeros((9, 9, 3), dtype=np.uint8)
        depth[:] = [code >> 16, (code >> 8) & 255, code & 255]
        depth[4, 6:] = 0
        cal = dict(intrinsics=[[5, 0, 4.5], [0, 5, 4.5], [0, 0, 1]],
                   rotation=[0, 0, 0], eye=[20, 5, -7])
        world, keep = local.lift(depth, [[4, 4], [5, 4], [0, 4]], cal)
        np.testing.assert_allclose(world[0], [20, 5, 3], atol=1e-8)
        self.assertEqual(keep.tolist(), [True, False, False])

    def test_exterior_fit_rejects_buried_or_inverted_camera(self):
        rng = np.random.default_rng(22)
        camera_points = rng.uniform([-2.8, -1.8, 5], [2.8, 1.8, 8], (700, 3))
        camera_points[:350,2] = 6.8
        camera_points[350:,0] = 2.3
        k = np.array([[660., 0, 500], [0, 660., 333], [0, 0, 1.]])
        size = (1000, 666)
        for eye, rotation, valid in [([0, -4, 13], [np.pi,0,0], False),
                                      ([0, 5, 13], [0,np.pi,0], False),
                                      ([0, 5, 13], [np.pi,0,0], True)]:
            R = cv2.Rodrigues(np.array(rotation))[0]
            world = camera_points @ R + eye
            uv = cv2.projectPoints(world, np.array(rotation), -R @ eye, k, None)[0][:, 0]
            with self.subTest(eye=eye, rotation=rotation):
                call = lambda: local.robust_pose(world, uv, size, k, exterior_grade=-1.)
                if valid:
                    np.testing.assert_allclose(call().eye, eye, atol=.02)
                else:
                    with self.assertRaisesRegex(ValueError, 'buried or inverted'):
                        call()

    def test_wall_plus_scatter_does_not_supply_a_second_plane(self):
        rng = np.random.default_rng(43)
        wall = np.c_[rng.uniform([-2.8,-1.8], [2.8,1.8], (550,2)), np.full(550,6.)]
        clutter = rng.uniform([-2,-1,4], [2,1,8], (65,3))
        xyz = np.vstack([wall,clutter])
        k = np.array([[700.,0,500], [0,700,333], [0,0,1]])
        uv = cv2.projectPoints(xyz, np.zeros(3), np.zeros(3), k, None)[0][:,0]
        with self.assertRaisesRegex(ValueError, 'non-parallel surfaces'):
            local.robust_pose(xyz, uv, (1000,666), k)

    def test_parallel_facades_do_not_supply_a_second_direction(self):
        rng = np.random.default_rng(19)
        xy = rng.uniform([-3,-2], [3,2], (420,2))
        xyz = np.c_[xy, np.repeat([6.,7.2],210)]
        k = np.array([[700.,0,500], [0,700,333], [0,0,1]])
        uv = cv2.projectPoints(xyz, np.zeros(3), np.zeros(3), k, None)[0][:,0]
        with self.assertRaisesRegex(ValueError, 'non-parallel surfaces'):
            local.robust_pose(xyz, uv, (1000,666), k)

    def test_surface_gate_is_reapplied_after_ransac(self):
        rng = np.random.default_rng(10)
        wall = np.c_[rng.uniform([-2.8,-1.8], [2.8,1.8], (420,2)), np.full(420,6.)]
        floor = np.c_[rng.uniform(-2.8,2.8,230), np.full(230,1.8), rng.uniform(4,8,230)]
        xyz = np.vstack([wall,floor])
        k = np.array([[700.,0,500], [0,700,333], [0,0,1]])
        uv = cv2.projectPoints(xyz, np.zeros(3), np.zeros(3), k, None)[0][:,0]
        uv[420:] += [85, -180]
        with self.assertRaisesRegex(ValueError, 'Pose inliers lack'):
            local.robust_pose(xyz, uv, (1000,666), k)

    def test_photo_only_lens_is_recovered_and_kept_fixed(self):
        from photo_lens import fit_lens
        rng = np.random.default_rng(61)
        size = (1000,667)
        k = np.array([[720.,0,500], [0,720,358], [0,0,1]])
        rotation = np.array([2.91,.08,1.01])
        r = cv2.Rodrigues(rotation)[0]
        segments = []
        for axis in range(3):
            for shift in rng.uniform(-4,4,(14,3)):
                p = r[2]*15+shift
                q = np.array([p,p+3*np.eye(3)[axis]]) @ r.T @ k.T
                segments.append(q[:,:2]/q[:,2:])
        with self.assertRaisesRegex(ValueError, 'constrain'):
            fit_lens(segments[:28],size)
        frozen, _ = fit_lens(segments,size)
        np.testing.assert_allclose(frozen,k,atol=1e-5)
        world = np.vstack([np.c_[rng.uniform([-3,-2],[3,2],(390,2)),np.full(390,6.3)],
                          np.c_[rng.uniform(-3,3,280),np.full(280,1.6),rng.uniform(4,8,280)]])
        # Change the dense matches' implied lens, not the calibration input.
        biased = k.copy(); biased[0,0] *= 1.013; biased[1,1] *= 1.013; biased[1,2] += 2
        uv = cv2.projectPoints(world,np.zeros(3),np.zeros(3),biased,None)[0][:,0]
        fit = local.robust_pose(world,uv,size,frozen)
        np.testing.assert_array_equal(fit.matrix,frozen)

    def test_hundreds_of_matches_and_spatial_holdout(self):
        rng = np.random.default_rng(22)
        world = rng.uniform([-3, -2, 4], [3, 2, 9], (700, 3))
        world[:400,2] = 6.2
        world[400:,1] = 1.7
        k = np.array([[800., 0, 500], [0, 800., 333], [0, 0, 1]])
        uv = cv2.projectPoints(world, np.zeros(3), np.array([.1, -.2, .4]), k, None)[0][:, 0]
        fit = local.training_pixels(uv, (1000, 666))
        uv[~fit] += [30, 0]
        c = local.robust_pose(world[fit], uv[fit], (1000, 666), k)
        self.assertGreater(len(c.inliers), 300)
        np.testing.assert_allclose(c.eye, [-.1, .2, -.4], atol=.01)
        self.assertGreater(np.median(np.linalg.norm(c.project(world[~fit])[0] - uv[~fit], axis=1)), 29)
        with self.assertRaises(ValueError):
            local.robust_pose(world[:30], uv[:30], (1000, 666), k)
        one_plane = world[fit].copy()
        one_plane[:, 2] = 5
        with self.assertRaises(ValueError):
            local.robust_pose(one_plane, uv[fit], (1000, 666), k)


if __name__ == '__main__':
    unittest.main()
