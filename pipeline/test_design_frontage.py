import json
from pathlib import Path
import unittest

import pymupdf
from shapely.geometry import Polygon
from scene_registration import lot_on_sheet

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'build/cold-address-final/1703-pasadena-dr'
MAP = ROOT / 'build/cold-address-next/1703-pasadena-dr/map-controls.json'


class SyntheticFrontage(unittest.TestCase):
    def test_symmetric_design_does_not_choose_without_independent_driveway(self):
        lot=[(0,0),(50,0),(50,100),(0,100)]
        street=dict(name='TEST DR',src='fixture',paths=[[(0,-15),(50,-15)]])
        with pymupdf.open() as doc:
            p=doc.new_page(width=1000,height=1050)
            for x,y,text in [(60,1020,'SURVEY'),(490,1020,'SITE PLAN'),(490,1030,'1" = 10\'-0"'),
                             (550,955,'TEST DRIVE'),(580,831,'DRIVEWAY')]:
                p.insert_text((x,y),text,fontsize=9)
            for x,y,u,v in [(400,180,760,180),(760,180,760,900),(760,900,400,900),(400,900,400,180)]:
                n=round(((u-x)**2+(v-y)**2)**.5/72)
                for i in range(n):
                    a=i/n; b=(i+.66)/n if i<n-1 else 1
                    p.draw_line((x+(u-x)*a,y+(v-y)*a),(x+(u-x)*b,y+(v-y)*b),width=2)
            p.draw_rect(pymupdf.Rect(555,775,659,900),width=.72)
            drive=dict(attributes={'FEATURE':'Paved Driveway','OBJECTID':1},
                       geometry={'rings':[[(23,-8),(35,-8),(35,15),(23,15),(23,-8)]]})
            audit={}
            self.assertLess(lot_on_sheet(p,lot,street,'10 TEST DR',origin=(0,0),
                                        paving={'rows':[drive]},audit=audit)[0],.01)
            self.assertEqual(len(audit['candidates']),2)
            with self.assertRaisesRegex(ValueError,'not uniquely supported'):
                lot_on_sheet(p,lot,street,'10 TEST DR',origin=(0,0),paving={'rows':[]})


@unittest.skipUnless((BASE/'city/permit_plans.pdf').exists() and MAP.exists(), 'private replay inputs unavailable')
class PasadenaFrontage(unittest.TestCase):
    def test_design_view_registers_independently_of_survey_inset(self):
        topo = json.loads((BASE/'topo.json').read_text())
        records = json.loads(MAP.read_text())['paving']
        audit = {}
        with pymupdf.open(BASE/'city/permit_plans.pdf') as doc:
            try:
                fit = lot_on_sheet(doc[1], topo['lot'], topo['frontage'], topo['address'],
                                   paving=records, origin=topo['origin_xy'], audit=audit)
            except (ValueError, TypeError) as exc:
                self.fail(str(exc))
        self.assertAlmostEqual(fit[2], 7.2)
        self.assertLessEqual(fit[0], 3)
        self.assertEqual(audit['method'], 'design viewport + street + driveway')
        self.assertEqual(sum(r['accepted'] for r in audit['candidates']), 1)
        self.assertGreater(len(audit['candidates']), 1)
        self.assertAlmostEqual(Polygon(fit[3]).area/fit[2]**2, 7399, delta=10)

    def test_combined_floor_sheet_yields_two_scoped_parses(self):
        from parse_plan_pdf import build_house, sheet_info
        from tempfile import TemporaryDirectory
        path=BASE/'city/permit_plans.pdf'
        with pymupdf.open(path) as doc, TemporaryDirectory() as tmp:
            build_house(str(path),doc,tmp,[(2,sheet_info(doc[2]))],(6,7))
            house=json.loads((Path(tmp)/'house.json').read_text())
        self.assertEqual([f['level'] for f in house['floors']], [0,1])
        self.assertTrue(all(f['openings'] for f in house['floors']))
        self.assertEqual(house['floors'][1]['z'],11.5)
        self.assertIn('datum_src',house['floors'][1])

    def test_roof_reader_recognizes_printed_slash_pitch(self):
        from auto_permit_roof import compile_auto_roof
        with pymupdf.open(BASE/'city/permit_plans.pdf') as doc:
            roof=compile_auto_roof(doc,{})
        self.assertEqual(roof['audit']['roof_page'],4)
        self.assertIn('no closed vector faces', roof['errors'][0])

    def test_missing_mapped_driveway_does_not_orient_design(self):
        topo = json.loads((BASE/'topo.json').read_text())
        with pymupdf.open(BASE/'city/permit_plans.pdf') as doc, self.assertRaises(ValueError):
            lot_on_sheet(doc[1], topo['lot'], topo['frontage'], topo['address'], paving={'rows': []},
                         origin=topo['origin_xy'])
