import json
from pathlib import Path
import unittest

from shapely.geometry import Polygon
from scene_permits import register_site

CASE = Path(__file__).resolve().parents[1]/'build/cold-address-outline/8510-basil-hayden-ln'

import pymupdf
from shapely.geometry import box
from city_plans import classify
from setback_site import bind_offsets, solve_offsets


class SetbackSiteTests(unittest.TestCase):
    def test_plot_ocr_title_with_address(self):
        self.assertEqual(classify('SITE PLAN FOR:\n8821 PALLAS CAT DRIVE', False)['kind'], 'site_plan')

    def test_witnessed_offsets_not_minimum_building_line(self):
        doc = pymupdf.open()
        p = doc.new_page()
        p.insert_text((32, 29), "10'-0\"", fontsize=7)
        p.insert_text((32, 65), "5' BUILDING LINE", fontsize=7)
        p.draw_line((20, 33), (56, 33), width=.48)
        p.draw_line((20, 33), (20, 38), width=.48)
        p.draw_line((56, 33), (56, 38), width=.48)
        offsets = bind_offsets(p, box(20, 12, 200, 300), box(56, 22, 156, 230), 3.6)
        self.assertEqual([r['written'] for r in offsets], ["10'-0\""])

    @unittest.skipUnless((CASE/'city/report.json').is_file(), 'Private verified City fixture unavailable')
    def test_real_permit_slab_matches_area_and_offsets(self):
        folder = CASE/'city'
        topo = json.loads((CASE/'topo.json').read_text())
        report = json.loads((folder/'report.json').read_text())
        site = register_site(topo,(report,folder),CASE)
        self.assertEqual(site['site_page'], 1)
        self.assertLessEqual(site['parcel_fit_max_ft'], 3)
        slab, = site['structures']
        audit = slab['setback_placement']
        self.assertEqual(audit['written_slab_sqft'], 2062)
        self.assertLess(abs(audit['measured_slab_sqft']/2062-1), .01)
        self.assertLess(audit['max_offset_error_ft'], .30)
        self.assertTrue(Polygon(topo['lot']).covers(Polygon(slab['footprint'])))
        self.assertIsNone(slab['ground_ffe_ft'])

    def test_holdout_rejects_misplacement(self):
        rows = [dict(axis=0, face=0, target=8), dict(axis=1, face=1, target=47),
                dict(axis=0, face=1, target=25)]
        self.assertIsNone(solve_offsets(box(0,0,20,30), rows))
        rows[-1]['target'] = 28
        self.assertEqual(solve_offsets(box(0,0,20,30), rows), (8,17))
