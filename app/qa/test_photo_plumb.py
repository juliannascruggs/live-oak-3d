import unittest

import cv2
import numpy as np

from photo_plumb import fit_distortion, unbend


class PlumbTest(unittest.TestCase):
    size = (1000, 667)

    def traces(self, k):
        rng = np.random.default_rng(31)
        tracks = []
        for angle, offset in [(0,-.27),(0,-.17),(0,.21),(0,.28),
                              (90,-.39),(90,-.25),(90,.25),(90,.40),
                              (30,.18),(-30,-.18),(20,.27),(-20,-.24)]:
            a = np.deg2rad(angle)
            xy = (np.linspace(-.25,.25,64)[:,None]*[np.cos(a),np.sin(a)] * (.8 if angle else 1)
                  + offset*np.array([-np.sin(a),np.cos(a)]))
            uv = xy*(1+k*np.sum(xy**2,axis=1,keepdims=True))
            tracks.append(1000*uv+np.array(self.size)/2+rng.normal(0,.14,uv.shape))
        return tracks

    def test_recovers_barrel_and_validates_on_separate_traces(self):
        tracks = self.traces(-.22)
        got = fit_distortion(tracks, self.size)
        self.assertAlmostEqual(got['k_width'], -.22, delta=.02)
        self.assertGreater(got['held_improvement_px'], .4)
        self.assertGreaterEqual(len(got['held_indices']), 3)
        self.assertFalse(set(got['fit_indices']) & set(got['held_indices']))

    def test_no_false_correction_on_uncurved_native_image(self):
        self.assertEqual(fit_distortion(self.traces(0.), self.size)['k_width'], 0.)

    def test_abstains_on_duplicate_edges(self):
        edge = self.traces(-.22)[0]
        with self.assertRaises(ValueError):
            fit_distortion([edge] * 10, self.size)

    def test_inverse_matches_opencv_forward_projection(self):
        k = -.22
        xy = np.array([[.41,.28],[-.37,-.29],[.0,.0],[.21,-.3]])
        K = np.array([[1000,0,500],[0,1000,333.5],[0,0,1.]])
        uv = cv2.projectPoints(np.c_[xy,np.ones(4)],np.zeros(3),np.zeros(3),K,np.array([k,0,0,0.]))[0][:,0]
        np.testing.assert_allclose(unbend(uv,self.size,k),xy*1000+K[:2,2],atol=.001)

    def test_frozen_radial_camera_passes_untouched_junctions(self):
        from camera_training import look, warp_maps
        from exterior_lens_audit import solve_pose

        w, h = self.size
        focal = 830.
        K = np.array([[focal,0,w/2],[0,focal,h/2],[0,0,1.]])
        seed = look([8,4,24],[4,5,0])
        R = cv2.Rodrigues(seed[:3])[0]
        points = np.array([[-6,0,0],[-6,9,0],[6,0,0],[6,9,0],[-6,0,-7],[-6,9,-7],
                           [-3,1,-5],[-3,6,-5],[3,7,1],[18,1,2],[-10,9,5],[11,14,2]],float)
        k_width = -.22
        k1 = k_width*(focal/w)**2
        distorted = cv2.projectPoints(points,seed[:3],-R@seed[3:6],K,np.array([k1,0,0,0.]))[0][:,0]
        rows = [dict(id=str(i),role='fit' if i<9 else 'holdout',world=p.tolist(),
                     pixel=uv.tolist(),angles=[0,90]) for i,(p,uv) in enumerate(zip(points,distorted))]
        got = solve_pose(rows,self.size,k_width,K)
        self.assertTrue(got['validated'])
        self.assertLess(got['held_max_px'], .01)
        self.assertFalse(solve_pose(rows,self.size,0.,K)['validated'])
        mx, my = warp_maps(np.r_[np.zeros(6),np.log(focal/w),0.,k1], self.size)
        uv = np.array([[9,23],[499,340],[935,640]])
        expected = unbend(uv,self.size,k_width)
        np.testing.assert_allclose(np.c_[mx[uv[:,1],uv[:,0]],my[uv[:,1],uv[:,0]]],expected,atol=.06)


if __name__ == '__main__':
    unittest.main()
