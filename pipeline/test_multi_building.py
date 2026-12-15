import unittest
from shapely import affinity
from shapely.geometry import Polygon
from scene_registration import assign_footprints


def ring(poly):
    return list(poly.exterior.coords)[:-1]


A = Polygon([(0, 0), (22, 0), (22, 14), (12, 14), (12, 26), (0, 26)])
B = Polygon([(0, 0), (14, 0), (14, 24), (7, 24), (7, 17), (0, 17)])


class Buildings(unittest.TestCase):
    def test_assigns_by_shape_even_with_misleading_names_and_order(self):
        x = affinity.translate(affinity.rotate(A, 32), 66, 14)
        y = affinity.translate(affinity.rotate(B, 21), -25, 72)
        found = assign_footprints({'house 1': [A], 'house 2': [B]},
                                  {'house 1': y, 'house 2': x})
        self.assertEqual({k: v['site'] for k, v in found.items()},
                         {'house 1': 'house 2', 'house 2': 'house 1'})
        placed = Polygon([found['house 1']['transform'](p) for p in ring(A)])
        self.assertLess(placed.hausdorff_distance(x), .01)

    def test_equal_shapes_need_labels(self):
        x, y = A, affinity.translate(A, 50)
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            assign_footprints({'x': [A], 'y': [A]}, {'a': x, 'b': y})
        match = assign_footprints({'a': [A], 'b': [A]}, {'b': y, 'a': x})
        self.assertEqual(match['a']['site'], 'a')

    def test_each_foundation_uses_its_own_floor_height(self):
        from multi_building import audit_buildings
        from shared_building_bundle import combine_buildings
        houses = {k: {'floors': [{'level':0, 'z':0, 'ceiling':9, 'outline':ring(p), 'walls':[]}],
                     'scale_log':[]} for k,p in [('a',A),('b',B)]}
        structures = [dict(name=k, footprint=ring(affinity.translate(p,x,0)), ground_ffe_ft=z, src=k)
                      for k,p,x,z in [('a',A,2,104),('b',B,44,107)]]
        dem = dict(grid_size=[5,5], cell_ft=[25,25], origin_elevation_ft=100, vertical_datum='NAVD88',
                   vertices=[[25*j,50-25*i,0] for i in range(5) for j in range(5)],src='test DEM')
        topo = {'terrain':dem}
        site = dict(structures=structures,benchmark_navd88='survey benchmark',attachment='permit',
                    permit_number='test',permit_sha256='test')
        checks, failure = audit_buildings(houses,structures,topo,site)
        self.assertIsNone(failure)
        preview = combine_buildings(houses,checks,topo,site)
        self.assertEqual([(f['building'],f['story'],f['level'],f['z']) for f in preview['house']['floors']],
                         [('a',0,0,4),('b',0,1,7)])
        self.assertEqual([b['top_ft'] for b in preview['foundations']], [4,7])
        site['benchmark_navd88'] = None
        blocked, _ = audit_buildings(houses,structures,topo,site)
        with self.assertRaisesRegex(ValueError,'terrain evidence'):
            combine_buildings(houses,blocked,topo,site)

    def test_repeated_dimension_chain_must_be_confirmed(self):
        import pymupdf
        from multi_building import measured_plate_stack
        with pymupdf.open() as doc:
            for i in range(2):
                p=doc.new_page()
                p.insert_text((60,350), 'SCALE : 1/4\"=1\'-0\"')
                ys=[50,194,218,398]
                for y in ys:
                    p.draw_line((80,y),(108,y))
                    p.draw_line((97,y-3),(103,y+3))
                for a,b in zip(ys,ys[1:]):
                    p.draw_line((100,a+1),(100,b-1))
            self.assertIsNone(measured_plate_stack(doc,[1]))
            self.assertEqual(measured_plate_stack(doc,[1,2])[:3], (10, 4/3, 8))

    def test_no_stretch_to_fit_wrong_area(self):
        with self.assertRaisesRegex(ValueError, 'complete'):
            assign_footprints({'a': [A], 'b': [B]},
                              {'a': affinity.scale(A, 1.02, 1), 'b': affinity.translate(B, 50)})

    def test_overlapping_site_loops_do_not_create_two_buildings(self):
        with self.assertRaisesRegex(ValueError, 'overlap'):
            assign_footprints({'a': [A], 'b': [B]}, {'a': A, 'b': B})
