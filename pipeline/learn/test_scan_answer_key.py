import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from city_plans import classify
from round import challenge, dump, sha


class ScanSeparation(unittest.TestCase):
    def test_corrects_tilt_without_rotating_clean_plan(self):
        import cv2
        import numpy as np
        from raster import deskew
        gray = np.full((600, 800), 255, np.uint8)
        for x in (65, 285, 465, 605):
            cv2.rectangle(gray, (x, 100), (x+135, 290), 20, 3)
        affine = cv2.getRotationMatrix2D((400, 300), 1.25, 1)
        skewed = cv2.warpAffine(gray, affine, (800, 600), borderValue=255)
        fixed, angle = deskew(skewed)
        self.assertAlmostEqual(angle, -1.25, delta=.18)
        self.assertEqual(deskew(fixed)[1], 0)
        self.assertEqual(deskew(gray)[1], 0)

    def test_dominant_plan_region_excludes_detached_schedule(self):
        from raster_plan import dominant_plan_runs
        def box(x, y, w, h):
            return [(0,x,x+w,y,5), (0,x,x+w,y+h,5), (1,y,y+h,x,5), (1,y,y+h,x+w,5)]
        plan, schedule = box(20,20,240,210), box(470,20,95,90)
        self.assertEqual(dominant_plan_runs(plan+schedule,10), plan)
        self.assertEqual(dominant_plan_runs(plan+box(470,20,240,210),10), plan+box(470,20,240,210))

    def test_scan_titles_need_no_plan_suffix(self):
        for title, level in [('FIRST FLOOR "A"', 1), ('SECOND FLOOR "B"', 2)]:
            row = classify(title, False)
            self.assertEqual((row['kind'], row['level']), ('floor_plan', level))
        self.assertEqual(classify('SECOND FLOOR "B"\nFRAMING PLAN', False)['kind'], 'unclassified')
        self.assertEqual(classify('FIRST FLOOR NOTES', False)['kind'], 'unclassified')

    def test_reference_never_scores_as_auto(self):
        for marker in ({'reviewed_scan': True}, {'reference': True}):
            with tempfile.TemporaryDirectory() as temp:
                out = Path(temp)
                dump(out/'house.json', dict(marker, raster_local_only=True, floors=[dict(
                    raster_page=4, level=0, outline=[[0, 0], [10, 0], [0, 10]], walls=[],
                    rooms=[dict(poly=[[0, 0], [10, 0], [0, 10]])])]))
                row = dict(pages=[dict(kind='floor_plan', page=4)], expected_levels=1)
                checks, detail = challenge(row, dict(status='PASS', sha256=sha(out/'house.json'),
                    raster=[dict(page=4, level=1, status='READ', scale_verified=True)]), out)
                self.assertNotIn('PASS', checks.values())
                self.assertFalse(detail['automatic_eligible'])
