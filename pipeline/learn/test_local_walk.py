import unittest
from round import eligibility, raster_complete, unique_local_sets
from scan_answer_key import metric_floor


class LocalWalk(unittest.TestCase):
    def test_scanned_record_set_is_admitted_for_local_discovery(self):
        case = dict(folderrsn='123', permit_number='2026-123 PR', project_name='1 TEST RD')
        report = dict(status='unverified_sheets', source_type='austin_build_connect', normalized='1 TEST RD',
                      selected={**case, 'match':'exact_street', 'number_of_units':'1'},
                      portal={'inventory_complete':True}, attachment={'name':'Record Set.pdf'})
        self.assertIsNone(eligibility(report, case))
        self.assertIsNotNone(eligibility(report, case | {'permit_number':'wrong'}))

    def test_complete_count_keeps_missing_floors_unknown_and_collapses_repeated_art(self):
        row = dict(pages=[], expected_levels='2')
        def sheet(level, art):
            return dict(page=level, level=level, scale_verified=True, metric_floor='test.json', artwork_sha256=art)
        floors=[sheet(1,'a'),sheet(2,'b')]
        self.assertTrue(raster_complete(row,floors))
        self.assertFalse(raster_complete(row,floors[:1]))
        self.assertFalse(raster_complete(row,[floors[0],floors[1] | {'level':1}]))
        def result(floors):
            return {'measurement':{'all_floor_sheets_measured':raster_complete(row,floors),'raster':floors}}
        groups=unique_local_sets({'first':result(floors),'copy':result(floors),
                                  'distinct':result([floors[0],sheet(2,'c')]),'partial':result(floors[:1])})
        self.assertEqual(groups,[['first','copy'],['distinct']])

    def test_only_symbol_backed_clear_interior_gap_becomes_portal(self):
        def cell(poly):
            return dict(poly=poly, holes=[], labels=[])
        m = dict(outline=[[0,0],[200,0],[200,100],[0,100]], runs=[(1,0,30,100,4),(1,60,100,100,4)],
                 swing_seals=[(1,30,60,100,4)], labels=[], cells=[cell([[0,0],[98,0],[98,100],[0,100]]),
                 cell([[102,0],[200,0],[200,100],[102,100]])])
        meta = dict(page=1, level=1, scale_control=dict(status='PASS',px_per_ft=10))
        original = metric_floor(m,meta)
        self.assertEqual(len(original['openings']),1)
        self.assertEqual(original['openings'][0]['width'],3)
        self.assertEqual(metric_floor(m | {'swing_seals':[]},meta)['openings'],[])
        self.assertEqual(metric_floor(m | {'runs':[(1,0,100,100,4)]},meta)['openings'],[])
        self.assertIsNone(metric_floor(m,meta | {'scale_control':{'status':'UNKNOWN'}}))
