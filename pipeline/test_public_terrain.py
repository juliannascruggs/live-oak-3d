import unittest
from unittest.mock import patch
import public_terrain as p

class TerrainTest(unittest.TestCase):
    def test_address_validation(self):
        self.assertEqual(p.normalize_address('1504 Princeton Avenue, Austin, TX'), '1504 PRINCETON AVE')
        for value in (None, 'x'*121, '1600 Pennsylvania Ave NW, Washington DC', '12', '123 Main St; arbitrary'):
            with self.assertRaises(ValueError): p.normalize_address(value)

    def test_city_limits_checked_before_dem(self):
        with patch.object(p, 'locate', return_value=((1,2), [], {}, '', '', {})), patch.object(p, 'query', return_value=([], '')), patch.object(p, 'lidar') as lidar:
            with self.assertRaises(p.Unavailable) as e: p.build('123 MAIN ST')
            self.assertEqual(e.exception.code, 'outside')
            lidar.assert_not_called()

    def test_cache_and_admission_bounds(self):
        q=p.Jobs()
        token=q.admit('a', '123 MAIN ST', 0)[0]
        self.assertEqual(q.admit('b', '123 MAIN ST', 0)[0], token)
        self.assertEqual(q.admit('b', '124 MAIN ST', 0)[1], 'busy')
        q.finish(token, {'state':'ready'}, 1)
        for _ in range(4): self.assertEqual(q.admit('a','123 MAIN ST',2)[0], token)
        self.assertEqual(q.admit('a','123 MAIN ST',2)[0], token)
        self.assertEqual(q.admit('a','123 MAIN ST',2)[1], 'rate')
        self.assertNotEqual(q.admit('a','123 MAIN ST',p.TTL+601)[0], token)

    def test_elevation_range_uses_lot_not_margin(self):
        dem={'vertices':[[0,2,0],[1,2,1],[2,2,2],[0,1,0],[1,1,1],[2,1,2],[0,0,0],[1,0,1],[2,0,2]], 'grid_size':[3,3], 'cell_ft':[1,1]}
        self.assertAlmostEqual(p.relief([(0.2,0.2),(0.2,1.8),(0.8,1.8),(0.8,0.2)],dem),.6)
