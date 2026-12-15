"""Wall geometry is read from ink, not from inferred room closure."""
import unittest

import cv2
import numpy as np

from raster_benchmark import passes, score
from raster_plan import read_wall_runs, wall_runs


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

    def test_detached_schedule_is_not_a_wall(self):
        gray = np.full((650, 950), 255, np.uint8)
        for a, b in [((100, 100), (530, 100)), ((100, 500), (530, 500)),
                     ((100, 100), (100, 500)), ((530, 100), (530, 500))]:
            cv2.line(gray, a, b, 0, 15)
        # Detached title-box rules have the same fill and thickness as walls.
        cv2.line(gray, (680, 250), (900, 250), 0, 15)
        found = read_wall_runs(gray, 40)
        self.assertGreaterEqual(len(found), 4)
        self.assertFalse(any(r[0] == 0 and r[1] > 650 for r in found))

    def test_room_anchor_disambiguates_two_plan_sized_regions(self):
        gray = np.full((650, 1350), 255, np.uint8)
        for x in (90, 760):
            cv2.rectangle(gray, (x, 100), (x+470, 520), 0, 15)
        found = read_wall_runs(gray, 40, [(300, 300)])
        self.assertGreaterEqual(len(found), 4)
        self.assertTrue(all((mid if ax else end) < 600 for ax, _, end, mid, _ in found))

    def test_repeated_tread_bank_is_not_a_partition(self):
        gray = np.full((650, 950), 255, np.uint8)
        for a, b in [((100, 100), (650, 100)), ((100, 500), (650, 500)),
                     ((100, 100), (100, 500)), ((650, 100), (650, 500))]:
            cv2.line(gray, a, b, 0, 15)
        for y in range(220, 390, 32):
            cv2.line(gray, (300, y), (460, y), 0, 2)
        found = read_wall_runs(gray, 40)
        self.assertFalse(any(r[0] == 0 and 200 < r[3] < 400 for r in found))

    def test_filled_wall_with_faint_adjacent_ink_keeps_its_faces(self):
        gray = np.full((650, 950), 255, np.uint8)
        gray[95:112, 90:650] = 0
        gray[480:497, 90:650] = 0
        gray[95:497, 90:107] = 0
        gray[95:497, 633:650] = 0
        # Dark face outlines, gray poche, and a touching scan-tone veil.
        gray[285:342, 115:625] = 175
        gray[306:322, 115:625] = 126
        gray[306:309, 115:625] = 0
        gray[319:322, 115:625] = 0
        found = read_wall_runs(gray, 40)
        self.assertTrue(any(r[0] == 0 and abs(r[3]-314) <= 1 and r[2]-r[1] >= 500
                            for r in found))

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
