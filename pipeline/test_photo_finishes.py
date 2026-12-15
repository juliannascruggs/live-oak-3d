import unittest

from photo_finishes import consolidate, delta_e


class FinishTest(unittest.TestCase):
    def test_conflict_abstains_and_duplicate_does_not_corroborate(self):
        def row(photo, rgb):
            return dict(target='panel', photo=photo, sha256=photo, rgb=rgb, family='paint', box=[.2,.2,.4,.4], confidence=.9)
        self.assertEqual(consolidate([row('a',[100]*3),row('a',[100]*3)], ['panel'])['finishes'], {})
        self.assertEqual(consolidate([row('a',[100]*3),row('b',[220]*3)], ['panel'])['finishes'], {})
        good = consolidate([row('a',[100]*3),row('b',[104]*3)], ['panel'])['finishes']['panel']
        self.assertEqual(good['color'], '#666666')
        self.assertAlmostEqual(delta_e([0]*3,[255]*3),100,places=3)
