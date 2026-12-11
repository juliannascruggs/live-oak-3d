import unittest
from opening_widths import check


class Source:
    def line(self, handle, floor):
        z = {'A': 0, 'B': -.5}[handle]
        return [(2, z), (5, z)]


class ExteriorAuditTest(unittest.TestCase):
    plan = {'floors': [{'outline': [(0,0),(10,0)], 'facadeDepths': [.5, 0],
                        'openings': {'0': [{'id':'W', 'planMarks':['A','B'],
                                             'startIn':999, 'widthIn':999}]}}]}

    def measure(self, lo=2.0, hi=5.0, plan_ids=('W',)):
        mesh = dict(kind='glazing', facadeWall='Facade 1', openingId='W', planIds=plan_ids,
                    pts=[(lo, 1, -.25), (hi, 1, -.25)])
        return check(Source(), [[mesh]], self.plan, {})

    def test_uses_raw_marks_not_generated_dimensions(self):
        self.assertTrue(self.measure()['pass_'])

    def test_shift_and_resize_fail_independently(self):
        self.assertFalse(self.measure(lo=2.25, hi=5.25)['pass_'])
        self.assertFalse(self.measure(hi=5.25)['pass_'])

    def test_unmapped_geometry_fails(self):
        self.assertFalse(self.measure(plan_ids=())['pass_'])
