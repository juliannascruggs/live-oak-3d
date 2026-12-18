import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

CHECK = Path(__file__).with_name('check_ace_review.py')


class ReleaseReview(unittest.TestCase):
    def check(self, changes=None, enabled=True):
        with TemporaryDirectory() as folder:
            artifact, report = (Path(folder)/name for name in ('artifact.html', 'review.md'))
            artifact.write_bytes(b'candidate')
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            text = (f'# Consensus screen review\nSamples per screen: 3\nReviewed artifact SHA-256: {digest}\n'
                    '## preview.png — NO CONSENSUS BLOCKER\n### Consensus blockers\n'
                    '### Singleton blockers\n- [BLOCKER] isolated vote\n### Other findings\n'
                    '**1 screens; 0 consensus blockers; 0 failed screens.**\n')
            for old, new in (changes or {}).items():
                text = text.replace(old, new)
            report.write_text(text)
            return subprocess.run([sys.executable, str(CHECK), str(artifact)], capture_output=True, text=True,
                                  env={**os.environ, 'ACE_RELEASE_REVIEW': str(report) if enabled else ''})

    def test_singleton_is_not_a_release_blocker(self):
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_rejects_red_or_incomplete_or_mismatched_evidence(self):
        for change in [{'0 consensus':'1 consensus'}, {'0 failed':'1 failed'}, {'NO CONSENSUS BLOCKER':'FAILED'},
                       {'NO CONSENSUS BLOCKER':'BLOCKER'}, {'**1 screens':'**2 screens'},
                       {'SHA-256: ':'SHA-256: 0'}, {'Samples per screen: 3':'Samples per screen: 5'},
                       {'**1 screens':'**0 screens'}, {'### Singleton blockers':'- [BLOCKER] real blocker\n### Singleton blockers'},
                       {'**1 screens; 0 consensus blockers; 0 failed screens.**':''}]:
            with self.subTest(change=change):
                self.assertNotEqual(self.check(change).returncode,0)

    def test_non_ace_publish_stays_unchanged(self):
        self.assertEqual(self.check({'SHA-256: ':'SHA-256: 0'},enabled=False).returncode,0)


if __name__ == '__main__':
    unittest.main()
