import runpy
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from subprocess import CompletedProcess

import public_still


class SingleEditor(unittest.TestCase):
    def test_guard_requires_one_live_oak_editor_and_loopback(self):
        with patch('public_still.subprocess.run', return_value=CompletedProcess([], 0)) as run:
            self.assertTrue(public_still.worker_ready())
        probe = run.call_args.args[0][-1]
        self.assertIn('LiveOak/LiveOak.uproject', probe)
        self.assertIn('30010', probe)
        self.assertNotIn('30011', probe)
        self.assertIn('editors', probe)
        self.assertNotIn('/usr/bin/open', probe)

    def test_busy_world_is_distinct_from_offline(self):
        with patch('public_still.worker_ready', return_value=True), patch('public_still.execute', side_effect=public_still.EditorBusy):
            self.assertEqual(public_still.worker_status(), 'busy')
        with patch('public_still.worker_ready', return_value=False), patch('public_still.execute') as execute:
            self.assertEqual(public_still.worker_status(), 'offline')
            execute.assert_not_called()

    def test_dirty_house_refuses_before_import_or_actor_spawn(self):
        world = SimpleNamespace(get_path_name=lambda: public_still_world())
        editor = SimpleNamespace(get_editor_world=lambda: world, get_game_world=lambda: None)
        unreal = SimpleNamespace(
            UnrealEditorSubsystem=object(),
            get_editor_subsystem=Mock(return_value=editor),
            Paths=SimpleNamespace(get_project_file_path=lambda: public_still.PROJECT+'/LiveOak.uproject'),
            EditorLoadingAndSavingUtils=SimpleNamespace(get_dirty_map_packages=lambda: [object()]),
        )
        with patch.dict('sys.modules', {'unreal': unreal}), tempfile.TemporaryDirectory() as temp:
            script = runpy.run_path(str(public_still.SCRIPT))
            script['run'](temp, [0, 0, 0], [1, 0, 0], 45, 400, 400)
            self.assertEqual((Path(temp)/'status').read_text(), 'busy')
            unreal.get_editor_subsystem.assert_called_once_with(unreal.UnrealEditorSubsystem)


def public_still_world():
    return '/Game/DesignStudio/House.House'
