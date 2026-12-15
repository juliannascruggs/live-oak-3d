import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from city_portal import result_count


class NativePortal(unittest.TestCase):
    def test_singular_angular_result_counter(self):
        self.assertEqual(result_count('Detail\n1 Result\n\nFooter'), 1)
        self.assertEqual(result_count('11 Results\n12'), 11)
        self.assertIsNone(result_count('Footer only'))
