import unittest
import pymupdf
from parse_plan_pdf import parse_sheet


class PortalTest(unittest.TestCase):
    def test_swing_locates_both_jambs_across_split_wall(self):
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=480, height=400)
            for r in [(60,60,300,69),(60,240,300,249),(60,69,69,240),(291,69,300,240),
                      (69,150,156,157),(210,150,291,157)]:
                page.draw_rect(r, color=(0,0,0), width=.5)
            page.draw_bezier((156,211),(186,211),(210,187),(210,157),color=(0,0,0),width=.5)
            result = parse_sheet(page, 0, 18, 0, None)
            doors = [o for o in result['openings'] if o['kind'] == 'door']
            self.assertEqual(len(doors), 1)
            d = doors[0]
            w = next(w for w in result['walls'] if w['id'] == d['wall'])
            self.assertAlmostEqual(w['a'][0]+d['at'],156/18,places=2)
            self.assertAlmostEqual(d['width'],3,places=2)
            self.assertGreaterEqual(w['b'][0],210/18)
