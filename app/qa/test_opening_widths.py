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

    def test_photo_landmark_is_separate_from_dxf_and_needs_passing_scene_evidence(self):
        measured = dict(kind='glazing', facadeWall='Facade 1', openingId='W', planIds=['W'],
                        pts=[(2, 1, -.25), (5, 1, -.25)])
        slit = dict(kind='glazing', facadeWall='Facade 1', openingId='P', factId='P',
                    openingSource='photo-landmark', planIds=[], pts=[(0, 1, -.25), (1, 1, -.25)])
        accepted = {'P': {'pass': True}}
        good = check(Source(), [[measured, slit]], self.plan, {}, accepted)
        self.assertTrue(good['pass_'])
        self.assertEqual(good['audited'], 1)
        self.assertEqual(good['walls']['1:1']['photoLandmarks'], ['P'])
        self.assertFalse(check(Source(), [[measured, slit]], self.plan, {})['pass_'])
        self.assertFalse(check(Source(), [[measured, slit, slit]], self.plan, {}, accepted)['pass_'])

    def test_permit_window_needs_independent_span_and_two_photo_confirmations(self):
        plan = {'floors': [dict(self.plan['floors'][0], openings={'0': [
            dict(id='P', source='Permit plan', planMarks=[], startIn=24, widthIn=36)]})]}
        mesh = dict(kind='glazing', facadeWall='Facade 1', openingId='P', planIds=['P'],
                    openingSource='Permit plan', pts=[(2, 1, -.25), (5, 1, -.25)])
        evidence = dict(floor=0, wall=0, span=[24,60], citationVerified=True, confirmedPhotos=['a','b'])
        def audit(e, meshes=None):
            return check(Source(), [meshes if meshes is not None else [mesh]], plan, {}, permit={'P':e})
        self.assertTrue(audit(evidence)['pass_'])
        self.assertFalse(audit({})['pass_'])
        self.assertFalse(audit(dict(evidence, citationVerified=False))['pass_'])
        self.assertFalse(audit(evidence, [dict(mesh, pts=[(2, 1, -.25), (5.25, 1, -.25)])])['pass_'])
        self.assertFalse(audit(evidence, [dict(mesh, pts=[(2, 1, .5), (5, 1, .5)])])['pass_'])
        self.assertFalse(audit(dict(evidence, confirmedPhotos=['a','a']))['pass_'])
        self.assertFalse(audit(dict(evidence, span=None))['pass_'])
        self.assertFalse(audit(dict(evidence, wall=1))['pass_'])
        self.assertFalse(audit(evidence, [dict(mesh, pts=[(2.25, 1, -.25), (5.25, 1, -.25)])])['pass_'])
        self.assertFalse(audit(evidence, [mesh,mesh])['pass_'])
        self.assertFalse(audit(evidence, [])['pass_'])

    def test_unmapped_geometry_fails(self):
        self.assertFalse(self.measure(plan_ids=())['pass_'])
