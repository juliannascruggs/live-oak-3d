import tempfile
import unittest
from pathlib import Path
from shutil import which

import cv2
import numpy as np

from raster_house import assemble, corner_bridges
from scan_answer_key import build, sheet_candidate, room_match, metric_floor, room_labels, site_footprint
from test_metric_raster import scan
from round import read
from shapely.geometry import box


class ScanTopology(unittest.TestCase):
    @unittest.skipUnless(which('tesseract') or which('swiftc'), 'local OCR required')
    def test_pdf_only_build_exports_verified_closed_floor(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            pdf=Path(scan(root, plan_title=True)['path'])
            out=root/'automatic'
            build(pdf,out,[],False)
            manifest=read(out/'automatic.json')
            self.assertEqual([(s['page'],s['level']) for s in manifest['sheets']], [(1,1)])
            self.assertTrue(manifest['sheets'][0]['scale_verified'], manifest['sheets'][0]['scale_control'])
            model=read(out/'house.json')
            self.assertEqual({r['name'] for r in model['floors'][0]['rooms']},{'living','bedroom'})
            self.assertFalse(model['release_ready'])

    def test_site_area_ignores_other_areas_and_conflicting_readings(self):
        self.assertEqual(site_footprint([('BUILDING FOOTPRINT: 1,250 SF', [])]),1250)
        self.assertIsNone(site_footprint([('LOT AREA: 1,250 SF', [])]))
        self.assertIsNone(site_footprint([(f'BUILDING FOOTPRINT: {n} SF', []) for n in (1250,1550)]))

    def test_title_and_room_evidence_select_plan_not_framing(self):
        lines = [(s, [0, i*20, 100, i*20+12]) for i, s in enumerate(
            ['SECOND FLOOR', 'BEDRM 2', 'BEDRM 3', 'BATH 2', 'A2.1'])]
        self.assertEqual(sheet_candidate(lines)['level'], 2)
        self.assertIsNone(sheet_candidate(lines + [('ROOF FRAMING PLAN', [0, 0, 90, 12])]))
        self.assertIsNone(sheet_candidate(lines[2:]))

    def test_room_match_does_not_credit_one_merged_room_twice(self):
        truth = [box(0, 0, 10, 10), box(10, 0, 20, 10)]
        self.assertEqual(len(room_match(truth, [box(0, 0, 20, 10)])), 1)
        self.assertEqual(len(room_match(truth, [box(0, 0, 4, 10)])), 0)

    def test_metric_floor_needs_verified_scale_and_never_exports_seals_as_walls(self):
        poly = [(0,0),(400,0),(400,400),(0,400)]
        model = dict(outline=poly, cells=[dict(poly=poly,holes=[],labels=['BEDROOM'])],
                     labels=[dict(text='BEDROOM',name='bedroom',at=[200,200])],
                     runs=[(0,0,400,0,16)], virtual_seals=[(1,20,100,0,16)])
        self.assertIsNone(metric_floor(model, dict(page=2,level=1,scale_control=dict(status='UNKNOWN'))))
        floor=metric_floor(model,dict(page=2,level=1,scale_control=dict(status='PASS',px_per_ft=40)))
        self.assertEqual((len(floor['walls']),floor['rooms'][0]['area_sf'],floor['rooms'][0]['name']), (1,100,'bedroom'))
        self.assertIsNone(floor['z'])

    def test_stacked_owner_label_needs_a_unique_overlapping_prefix(self):
        a=("OWNER'S",[14,10,63,29]); b=('RETREAT',[10,52,68,69])
        self.assertEqual([x['text'] for x in room_labels([a,b])], ["OWNER'S RETREAT"])
        self.assertFalse(room_labels([a,a,b]))

    def test_short_corner_repairs_require_ink(self):
        gray = np.full((300, 300), 255, np.uint8)
        runs = [(0,40,200,50,12),(1,65,250,203,12)]
        self.assertFalse(list(corner_bridges(gray,runs,40)))
        cv2.line(gray,(203,50),(203,66),0,2)
        self.assertTrue(list(corner_bridges(gray,runs,40)))

    def test_two_sided_corner_requires_stroke_support_on_both_legs(self):
        gray = np.full((300,300),255,np.uint8)
        runs=[(0,40,157,50,14),(1,86,260,195,14)]
        cv2.line(gray,(157,50),(195,50),0,2)
        self.assertFalse(list(corner_bridges(gray,runs,40)))
        cv2.line(gray,(195,50),(195,86),0,2)
        self.assertEqual(len(list(corner_bridges(gray,runs,40))),2)

    def test_small_interior_door_symbol_closes_second_cell(self):
        gray = np.full((700, 700), 255, np.uint8)
        runs = [(0,100,600,100,14),(0,100,600,600,14),
                (1,100,600,100,14),(1,100,600,600,14),
                (1,100,250,350,14),(1,370,600,350,14)]
        # Swing with hinge at upper end; leaf opens to the right.
        cv2.line(gray, (350,250), (470,250), 0, 2)
        cv2.ellipse(gray,(350,250),(120,120),0,0,90,0,2)
        result = assemble(gray,runs,40,[], allow_swing=True)
        self.assertEqual(len(result['cells']),2)
        self.assertEqual(len(result['bridges']),1)
        gray.fill(255)
        self.assertEqual(len(assemble(gray,runs,40,[], allow_swing=True)['cells']),1)
        self.assertIsNone(assemble(gray,runs,40,[], allow_swing=True, site_area_sf=80))


if __name__ == '__main__':
    unittest.main()
