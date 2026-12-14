import runpy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, MagicMock
import sys


class RetentionTest(TestCase):
    def test_keeps_current_previous_and_dependencies_of_retained_packages(self):
        with patch.dict(sys.modules, unreal=MagicMock()):
            scope = runpy.run_path(str(Path(__file__).with_name('ue_apply.py')))
        roots = ['R'+c*20 for c in 'abcde']
        a,b,c,d,e = roots
        refs = {a: {'@map'}, b: set(), c: {b}, d: {e}, e: {d}, 'Misc': set()}
        prune = scope.get('obsolete_revisions')
        self.assertIsNotNone(prune, 'no dependency-aware revision retention')
        self.assertEqual(prune(refs, {a,b}), {d,e})
