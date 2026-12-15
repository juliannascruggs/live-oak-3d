import unittest
from finder import grade, adjudicate, choose

class FinderTests(unittest.TestCase):
    def test_matching_requires_location_and_kind_and_counts_fixed_control(self):
        key = {'bad': [['support', 'front']], 'fixed': []}
        got = {'bad': [{'kind':'support','zone':'front'}, {'kind':'support','zone':'back'}],
               'fixed': [{'kind':'support','zone':'front'}]}
        self.assertEqual((grade(key, got)['tp'],grade(key, got)['fp']), (1,2))

    def test_challenge_fails_closed_and_does_not_vote_on_missing_rows(self):
        found = [{'id':'a'},{'id':'b'}]
        self.assertEqual(adjudicate(found,[{'id':'a','verdict':'survives','counter':'shadow; the background still shows through','reason':'sky visible behind the seam'},
                                             {'id':'b','verdict':'uncertain','counter':'could be cropped','reason':'edge is outside image'}]),[found[0]])
        with self.assertRaises(ValueError): adjudicate(found,[])

    def test_ratchet_requires_recall_increase_and_no_precision_loss(self):
        parent={'recall':.5,'precision':.9}
        self.assertTrue(choose(parent,{'recall':.6,'precision':.9}))
        self.assertFalse(choose(parent,{'recall':.8,'precision':.7}))
        self.assertFalse(choose(parent,{'recall':.5,'precision':1}))
