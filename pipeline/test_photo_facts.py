import unittest

from photo_facts import merge


class PhotoFactsTest(unittest.TestCase):
    def setUp(self):
        self.walls = {'1:1': {'length': 20, 'label': 'street'}}

    def row(self, id_, *, left='start', spans=(), clear=(), kind='window'):
        return {'id': id_, 'sha256': id_, 'notes': '', 'views': [
            {'wall':'1:1','left':left,'anchor':'corner','clear':list(clear),
             'openings':[{'kind':kind,'span':s,'height':[.2,.7], 'landmark':'by cladding'} for s in spans]}]}

    def merge(self, *rows):
        return merge(rows, self.walls, rows)['walls']['1:1']

    def test_reverse_view_and_singleton_do_not_add_rogue(self):
        r = self.merge(self.row('P1', spans=([.2,.28], [.75,.81]), clear=([0,1],)),
                       self.row('P2', left='end', spans=([.72,.8],), clear=([0,1],)),
                       self.row('P3', spans=([.22,.29],), clear=([0,1],)))
        self.assertEqual(len(r['openings']), 1)
        self.assertEqual(r['openings'][0]['photos'], ['P1','P2','P3'])
        self.assertAlmostEqual(r['openings'][0]['span'][0], .2)
        self.assertTrue(r['complete'])

    def test_occlusion_is_not_a_vote_against(self):
        r = self.merge(self.row('P1', spans=([.42,.48],)), self.row('P2', clear=([0,.25],)))
        self.assertEqual(r['unresolved'][0]['photos'], ['P1'])
        self.assertEqual(r['openings'], [])
        self.assertFalse(r['complete'])

    def test_majority_selects_type(self):
        r = self.merge(self.row('P1', spans=([.42,.48],)), self.row('P2', spans=([.43,.49],)),
                       self.row('P3', spans=([.42,.49],), kind='door'))
        self.assertEqual(r['openings'][0]['kind'], 'window')
        self.assertEqual(r['openings'][0]['photos'], ['P1','P2'])

    def test_missing_or_stale_photo_cannot_pass(self):
        p = self.row('P1')
        with self.assertRaises(ValueError):
            merge([], self.walls, [p])
        with self.assertRaises(ValueError):
            merge([dict(p, sha256='changed')], self.walls, [p])


if __name__ == '__main__':
    unittest.main()
