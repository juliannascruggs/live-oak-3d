import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fpg_geometry


class ExteriorMarksTest(unittest.TestCase):
    def test_full_wall_symbol_with_mixed_color_jambs(self):
        lines = [('A',255,(2,0),(5,0)),('B',255,(5,-.5),(2,-.5)),
                 ('C',0,(2,0),(2,-.5)),('D',0,(5,0),(5,-.5)),
                 ('F',13,(7,-.5),(9,-.5)),('G',13,(9,-.7),(7,-.7))]
        self.assertEqual(fpg_geometry.exterior_spans((0,0),(10,0),.5,lines),
                         [dict(startIn=24, widthIn=36, mark='A', inside='B', color=255)])

    def test_reversed_wall_and_fixture_rectangle_not_in_wall(self):
        lines = [('A',4,(2,0),(5,0)),('B',4,(2,-.5),(5,-.5)),
                 ('C',4,(2,0),(2,-.5)),('D',4,(5,0),(5,-.5))]
        self.assertEqual(fpg_geometry.exterior_spans((10,-.5),(0,-.5),.5,lines)[0]['startIn'],60)

    def test_paired_wall_gaps_require_return_jambs(self):
        lines = [('1',0,(0,0),(2,0)),('2',0,(5,0),(10,0)),
                 ('3',0,(0,-.5),(2,-.5)),('4',0,(5,-.5),(10,-.5)),
                 ('5',0,(2,0),(2,-.5)),('6',0,(5,0),(5,-.5))]
        self.assertEqual(fpg_geometry.exterior_spans((0,0),(10,0),.5,lines),
                         [dict(startIn=24, widthIn=36, mark='5', inside='6', color=0)])
        self.assertEqual(fpg_geometry.exterior_spans((0,0),(10,0),.5,lines[:-1]),[])
