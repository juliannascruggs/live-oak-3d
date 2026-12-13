import unittest
from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pipeline'))


class PermitJambsTest(unittest.TestCase):
    def test_live_oak_p10_corners_do_not_supply_measurements(self):
        from permit_jambs import LIVE_OAK_BANDS, inspect_band
        path = Path(__file__).resolve().parents[2] / 'source/pages/plan_p10.png'
        with Image.open(path) as sheet:
            upright = sheet.transpose(Image.Transpose.ROTATE_90)
            for oid, band in LIVE_OAK_BANDS.items():
                with self.subTest(opening=oid):
                    self.assertEqual(inspect_band(upright, band), [])

    def test_wall_corners_alone_are_not_jambs(self):
        from permit_jambs import inspect_band
        image = Image.new('L', (100, 16), 255)
        draw = ImageDraw.Draw(image)
        draw.rectangle((2, 2, 98, 6), fill=0)
        draw.line((2, 2, 2, 13), fill=0)
        draw.line((98, 2, 98, 13), fill=0)
        self.assertEqual(inspect_band(image, (2, 2, 99, 14)), [])

    def test_accepts_pair_with_parallel_glazing_and_wall_on_both_sides(self):
        from permit_jambs import inspect_band
        image = Image.new('L', (100, 16), 255)
        draw = ImageDraw.Draw(image)
        for x0, x1 in [(2, 20), (60, 98)]:
            draw.rectangle((x0, 2, x1, 13), fill=0)
        for y in (4, 11):
            draw.line((20, y, 60, y), fill=0)
        self.assertEqual(inspect_band(image, (2, 2, 99, 14)), [(20, 60)])
