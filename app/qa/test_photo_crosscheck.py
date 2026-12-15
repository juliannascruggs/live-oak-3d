import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from photo_crosscheck import aggregate, witnessed_item


class CoverageTest(unittest.TestCase):
    def test_two_views_cannot_outvote_a_contradiction(self):
        self.assertEqual(aggregate({'a','b','c'}, {'a':'PASS','b':'PASS','c':'FAIL'}), 'FAIL')

    def test_one_missing_view_blocks(self):
        self.assertEqual(aggregate({'a','b'}, {'a':'PASS'}), 'UNVERIFIED')

    def test_no_views_are_not_a_pass(self):
        self.assertEqual(aggregate(set(), {}), 'UNVERIFIED')

    def test_every_applicable_view_must_pass(self):
        self.assertEqual(aggregate({'a','b'}, {'a':'PASS','b':'PASS'}), 'PASS')

    def test_owner_photo_evidence_requires_current_report_and_all_views(self):
        item = {'views': ['a', 'b']}
        snapshot = {'scene': 'sha'}
        with TemporaryDirectory() as tmp, patch('photo_crosscheck.inputs', return_value=([], {'O22': item}, snapshot)):
            path = Path(tmp) / 'report.json'
            self.assertFalse(witnessed_item(None, path, 'O22'))
            a = {'status': 'PASS', 'reason': 'visible desk'}
            for hashes, results, expected in [
                (snapshot, {'a': a, 'b': a}, True),
                ({}, {'a': a, 'b': a}, False),
                (snapshot, {'a': a}, False),
                (snapshot, {'a': a, 'b': {'status': 'UNVERIFIED', 'reason': 'cropped'}}, False),
            ]:
                path.write_text(json.dumps({'snapshot': hashes, 'items': {'O22': {'status': 'PASS', 'results': results}}}))
                self.assertEqual(witnessed_item(None, path, 'O22'), expected)
