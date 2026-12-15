import unittest
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from scan_answer_key import metric_floor


def ring(poly):
    return list(poly.exterior.coords)[:-1]


class FloorSupport(unittest.TestCase):
    def fixture(self):
        return dict(outline=ring(box(0,0,200,120)), runs=[(1,60,95,100,4)],
                    cells=[dict(poly=ring(box(a,10,b,55)), holes=[], labels=[])
                           for a,b in [(10,75),(125,190)]],
                    labels=[dict(text='ENTRY',name='hall',at=(100,30))],
                    floor_voids=[dict(poly=ring(box(25,75,55,110)), src='pdf:p8:marked-stair-cut')]), dict(
                        page=8, level=2, scale_control=dict(status='PASS',px_per_ft=10))

    def test_entry_support_spans_unassigned_interval(self):
        model,meta=self.fixture()
        floor=metric_floor(model,meta)
        support=unary_union([Polygon(r['poly'],r.get('holes',[])) for r in floor.get('uncounted_floor_faces',[])])
        self.assertTrue(support.covers(Point(10,-3)), 'Entry drawn inside the shell has no floor')
        self.assertEqual(len(floor['rooms']),2)
        self.assertEqual(floor['labels'][0]['text'],'ENTRY')
        self.assertEqual(floor['openings'],[])
        self.assertEqual(floor['floor_coverage']['status'],'PASS')
        self.assertGreaterEqual(floor['floor_coverage']['ratio'],.98)

    def test_support_does_not_span_a_wall_a_void_or_outside(self):
        model,meta=self.fixture()
        floor=metric_floor(model,meta)
        support=unary_union([Polygon(r['poly'],r.get('holes',[])) for r in floor.get('uncounted_floor_faces',[])])
        self.assertTrue(support.covers(Point(10,-3)))
        for p in [Point(10,-8),Point(4,-9),Point(24,-6),Point(4,-3)]:
            self.assertFalse(support.covers(p),p)

    def test_coverage_detects_deleted_patch(self):
        from floor_support import coverage
        envelope=box(0,0,20,10)
        self.assertEqual(coverage(envelope,[box(0,0,8,10),box(12,0,20,10)])['status'],'FAIL')
        self.assertEqual(coverage(envelope,[envelope])['status'],'PASS')
