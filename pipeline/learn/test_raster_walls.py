"""Wall geometry is read from ink, not from inferred room closure."""
import unittest

import cv2
import numpy as np

from raster_benchmark import passes, score
from raster_plan import wall_runs


class RasterWallInk(unittest.TestCase):
    def test_unequal_overlapping_faces_stay_at_measured_center(self):
        ink = np.zeros((180, 360), np.uint8)
        cv2.line(ink, (20, 41), (300, 41), 255, 3)
        cv2.line(ink, (85, 60), (255, 60), 255, 3)
        # A true opening is not ink; do not connect it.
        ink[:, 145:185] = 0
        found = [r for r in wall_runs(ink, 40, paired=True) if r[0] == 0]
        self.assertEqual(len(found), 2)
        self.assertTrue(all(abs(r[3]-51) <= 1 for r in found))
        self.assertTrue(all(abs(r[4]-19) <= 1 for r in found))
        self.assertTrue(all(r[2] <= 145 or r[1] >= 185 for r in found))

    def test_poche_is_measured_without_splitting_across_junction(self):
        ink = np.zeros((180, 360), np.uint8)
        ink[50:65, 40:320] = 255
        ink[20:94, 160:173] = 255
        found = [r for r in wall_runs(ink, 40, paired=True) if r[0] == 0]
        self.assertEqual(found, [(0, 40, 320, 57.5, 15)])

    def test_wall_judge_rejects_missing_shifted_and_spurious_ink(self):
        reference = [(0, 10, 210, 30, 15), (1, 40, 240, 50, 15)]
        clean = score(reference, reference, 40)
        self.assertEqual(clean['recall']['within_2in'], 1)
        self.assertEqual(clean['precision']['rms_in'], 0)
        self.assertTrue(passes(clean))
        mutated = score(reference, [(0, 10, 210, 38, 15), reference[1], (1, 40, 240, 80, 15)], 40)
        self.assertLess(mutated['recall']['within_2in'], .9)
        self.assertGreater(mutated['precision']['rms_in'], 2)
        self.assertFalse(passes(mutated))
        missing = score(reference, [], 40)
        self.assertEqual(missing['recall']['within_2in'], 0)
        self.assertIsNone(missing['recall']['rms_in'])
