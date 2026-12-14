import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely.geometry import Polygon

from scene_pipeline import run_placement, terrain_grid
from scene_registration import register_parcel, fit_footprint, grade_contact


class StageOrder(unittest.TestCase):
    def test_prior_site_from_another_terrain_run_is_rejected(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            scene = root/'123-test-st'
            scene.mkdir()
            for name, generated_at, extra in [('topo','later',{}),('site-plan','old',{'topo_generated_at':'earlier'})]:
                (scene/f'{name}.json').write_text(json.dumps(dict(address='123 TEST ST',status='ready',generated_at=generated_at,**extra)))
            result = run_placement('123 Test St',root=root)
            self.assertEqual(result['status'],'blocked')
            self.assertIn('changed',result['reason'])
            self.assertEqual(json.loads((scene/'placement.json').read_text()),result)


class Grade(unittest.TestCase):
    def test_buried_finished_floor_is_flagged_without_moving_terrain(self):
        terrain = terrain_grid([[200,200],[200,201]], (0,0,20,20), (0,0))
        original = deepcopy(terrain['vertices'])
        audit = grade_contact(terrain, [(10,10),(12,10),(12,8),(10,8)], 200/.3048 - 3)
        self.assertTrue(audit['below_grade'])
        self.assertEqual(terrain['vertices'], original)


class Placement(unittest.TestCase):
    def test_unique_turn_and_translation(self):
        outline = [(0,0),(12,0),(12,6),(4,6),(4,9),(0,9)]
        target = Polygon([(25-y,40+x) for x,y in outline])
        transform, residual = fit_footprint(outline, target)
        self.assertLess(residual, .01)
        self.assertEqual(transform((4,9)), [16.,44.])

    def test_square_does_not_choose_a_rotation(self):
        outline = [(0,0),(12,0),(12,12),(0,12)]
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            fit_footprint(outline, Polygon(outline))


class Site(unittest.TestCase):
    def test_permit_corner_fit_keeps_orientation(self):
        sheet = [(0, 0), (0, 600), (300, 600), (300, 0)]
        lot = [(13, 20), (73, 20), (73, 50), (13, 50)]
        fit, error = register_parcel(sheet, lot, 10)
        for actual, expected in zip(fit((100, 150)), (28, 30)):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertLess(error, .01)

    def test_mirror_or_wrong_corner_fails(self):
        sheet = [(0, 0), (0, 601), (330, 640), (300, 0)]
        lot = [(13, 20), (73, 20), (73, 50), (13, 50)]
        with self.assertRaises(ValueError):
            register_parcel(sheet, lot, 10)


class Terrain(unittest.TestCase):
    def test_grid_keeps_measured_relief_and_north_up(self):
        result = terrain_grid([[200, 201], [199, 200]], (100, 200, 108, 208), (100, 200))
        self.assertEqual(result['vertices'][0][:2], [2, 6])
        self.assertEqual(result['vertices'][2][:2], [2, 2])
        self.assertAlmostEqual(result['vertices'][1][2] - result['vertices'][0][2], 1/.3048, places=4)
        self.assertEqual(len(result['triangles']), 2)

    def test_no_fabricated_ground_when_nodata(self):
        with self.assertRaisesRegex(ValueError, 'NoData'):
            terrain_grid([[200, -9999], [201, 202]], (100, 200, 108, 208), (100, 200))
