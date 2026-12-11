import unittest
from photo_crosscheck import aggregate


class CoverageTest(unittest.TestCase):
    def test_two_views_cannot_outvote_a_contradiction(self):
        self.assertEqual(aggregate({'a','b','c'}, {'a':'PASS','b':'PASS','c':'FAIL'}), 'FAIL')

    def test_one_missing_view_blocks(self):
        self.assertEqual(aggregate({'a','b'}, {'a':'PASS'}), 'UNVERIFIED')

    def test_no_views_are_not_a_pass(self):
        self.assertEqual(aggregate(set(), {}), 'UNVERIFIED')

    def test_every_applicable_view_must_pass(self):
        self.assertEqual(aggregate({'a','b'}, {'a':'PASS','b':'PASS'}), 'PASS')
