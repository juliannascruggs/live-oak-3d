import unittest

import numpy as np


class PhotoLineup(unittest.TestCase):
    def setUp(self):
        self.edges = np.zeros((240, 400), bool)
        self.edges[20:220, 50] = True
        self.edges[20:220, 300] = True
        self.mask = np.zeros_like(self.edges)
        self.mask[20:220, 50:301] = True
        self.landmarks = {'eave:left': 1, 'eave:right': 2, 'door:jamb': 1}

    def test_all_four_metrics_are_required(self):
        from photo_lineup import assess
        def check(model=self.edges, mask=self.mask, landmarks=self.landmarks):
            return assess(model, self.edges, mask, self.mask, landmarks)
        self.assertTrue(check()['passed'])
        self.assertFalse(check(model=np.roll(self.edges, 4, axis=1))['passed'])
        # Most architecture still aligns; a shifted local feature cannot hide in the median.
        shifted = self.edges.copy()
        shifted[20:120, 300] = False
        shifted[20:120, 315] = True
        row = check(model=shifted)
        from listing_bake_audit import edge_distance
        self.assertEqual(edge_distance(shifted, self.edges), 0)
        self.assertLess(row['median_width_fraction'], .01)
        self.assertGreaterEqual(row['p90_width_fraction'], .025)
        self.assertFalse(row['passed'])
        self.assertFalse(check(mask=np.roll(self.mask, 50, axis=1))['passed'])
        self.assertFalse(check(mask=None)['passed'])
        self.assertFalse(check(landmarks={})['passed'])
        self.assertFalse(check(landmarks=dict(self.landmarks, **{'door:jamb': 6}))['passed'])
        self.assertFalse(check(landmarks=dict(self.landmarks, **{'door:jamb': None}))['passed'])

    def test_edges_missing_from_model_do_not_disappear_from_score(self):
        from photo_lineup import assess
        model = self.edges.copy()
        model[:, 300] = False
        row = assess(model, self.edges, self.mask, self.mask, self.landmarks)
        self.assertFalse(row['passed'])
        self.assertGreater(row['p90_width_fraction'], .025)

    def test_landmark_is_remeasured_on_render_not_copied_from_projection(self):
        import cv2
        from PIL import Image
        from photo_lineup import rendered_landmarks
        raster = np.zeros((240, 400, 3), np.uint8)
        cv2.rectangle(raster, (70, 50), (300, 200), (255, 255, 255), -1)
        controls = [{'id': 'corner', 'role': 'holdout', 'observed_px': [70, 50],
                     'projected_px': [70, 50], 'angles': [0, 90]}]
        good = rendered_landmarks(Image.fromarray(raster), controls)
        self.assertLess(good['corner'], 2)
        self.assertIsNone(rendered_landmarks(Image.fromarray(np.roll(raster, 24, axis=1)), controls)['corner'])
