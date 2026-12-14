import unittest
from bake_rules import atlas_layer, missing_triangles


class BakeRules(unittest.TestCase):
    def test_zero_texel_chart_is_flagged_without_touching_neighbor(self):
        triangles = [(0, ((0, 0), (.4, 0), (0, .4))),
                     (1, ((.51, .51), (.52, .51), (.51, .52)))]
        self.assertEqual(missing_triangles(triangles, 32), {1})

    def test_local_fill_refuses_wrong_surface_or_unbounded_power(self):
        from bake_rules import ceiling_fill_power
        self.assertEqual(ceiling_fill_power(700, -1, 1.4), 20)
        for args in [(700, 1, 1.4), (10000, -1, 1.4), (700, -1, .2), (True, -1, 1.4)]:
            self.assertIsNone(ceiling_fill_power(*args))

    def test_generated_floor_names_are_not_site(self):
        self.assertEqual(atlas_layer(['floor0']), 'ground')
        self.assertEqual(atlas_layer(['floor1']), 'upper')
        self.assertEqual(atlas_layer(['Ground floor']), 'ground')
        self.assertEqual(atlas_layer(['roof', 'floor0']), 'roof')
        self.assertEqual(atlas_layer(['yard']), 'site')


if __name__ == '__main__':
    unittest.main()
