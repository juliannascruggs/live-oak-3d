import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from archive_mirror import TTL, expire


class ArchiveTest(TestCase):
    def test_expiry_preserves_recent_manual_unverified_and_symlink(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            now = 3 * TTL
            revision = 'R' + 'a'*20
            batches = [root/('mirror-'+c*32) for c in 'abcd']
            for batch, age in zip(batches[:3], [TTL, TTL-1, TTL]):
                (batch/revision).mkdir(parents=True)
                (batch/'archive.json').write_text(json.dumps({'archived_at':now-age,'revisions':[revision]}))
            manual = root/'stability-original'
            manual.mkdir()
            (batches[2]/'unknown.txt').touch()
            batches[3].symlink_to(manual, target_is_directory=True)
            self.assertEqual(expire(root, now), [batches[0].name])
            self.assertFalse(batches[0].exists())
            self.assertTrue(all(b.exists() for b in batches[1:] + [manual]))
