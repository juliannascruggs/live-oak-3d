import unittest
from scene_pipeline import terrain_grid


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
