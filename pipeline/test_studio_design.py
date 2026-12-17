import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from studio_design import StudioDesign


def design(n=0):
    return json.dumps({'version': 1, 'objects': [], 'finishes': {}, 'directEdits': [{'n': n}],
                       'history': {'cursor': 0, 'entries': [{}]}})


class StudioDesignTest(unittest.TestCase):
    def test_shared_revision_conflict_and_scratch_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'designs.db'
            with sqlite3.connect(path) as a, sqlite3.connect(path) as b:
                one, two = StudioDesign(a), StudioDesign(b)
                self.assertEqual(one.load('owner'), {'rev': 0, 'design': None})
                self.assertEqual(one.save('owner', 0, design(1), 'a'), {'rev': 1})
                self.assertEqual(two.load('owner'), {'rev': 1, 'design': design(1)})
                self.assertEqual(two.save('owner', 0, design(2), 'b'), {'rev': 1, 'conflict': True})
                self.assertEqual(two.save('owner', 0, design(1), 'a'), {'rev': 1})
                self.assertEqual(two.save('scratch', 0, design(2), 'b'), {'rev': 1})
                self.assertEqual(one.load('owner')['design'], design(1))

    def test_seed_keeps_exact_bytes_and_never_overwrites(self):
        db = sqlite3.connect(':memory:')
        store = StudioDesign(db)
        raw = design(1) + '\n' + ' ' * 5_200_000
        self.assertEqual(store.seed(raw), 1)
        self.assertEqual(store.load('owner')['design'], raw)
        store.save('owner', 1, design(2), 'browser')
        self.assertEqual(store.seed(raw), 1)
        self.assertEqual(store.seed(design(3)), 0)
        self.assertEqual(store.load('owner')['design'], design(2))
        with self.assertRaises(ValueError):
            store.save('owner', 2, ' ' * (8 * 1024 * 1024 + 1), 'browser')
        self.assertEqual(store.load('owner')['rev'], 2)
