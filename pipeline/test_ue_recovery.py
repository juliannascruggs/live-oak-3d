from unittest import TestCase
from unittest.mock import patch
import ue_sync


class RecoveryTest(TestCase):
    def test_retries_once_after_crash(self):
        calls = []
        def render():
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError('editor went away')
            return 'image'
        retry = getattr(ue_sync, 'with_editor_recovery', None)
        self.assertTrue(callable(retry), 'render recovery is not wired')
        with patch.object(ue_sync, 'repair_editor', side_effect=[False, True]) as repair:
            self.assertEqual(retry(render), 'image')
            self.assertEqual(repair.call_count, 2)
        self.assertEqual(len(calls), 2)

    def test_healthy_editor_does_not_retry_application_error(self):
        with patch.object(ue_sync, 'repair_editor', return_value=False, create=True):
            retry = getattr(ue_sync, 'with_editor_recovery', None)
            self.assertTrue(callable(retry))
            with self.assertRaisesRegex(ValueError, 'bad model'):
                retry(lambda: (_ for _ in ()).throw(ValueError('bad model')))
