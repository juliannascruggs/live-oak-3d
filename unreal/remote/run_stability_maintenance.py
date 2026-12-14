"""Archive unreferenced generated revisions when the saved House is idle and clean."""
import json
import subprocess
import time
import uuid
from ue_sync import execute, ssh, ROOT, repair_editor, editor_lock


def maintain():
    script = (ROOT/'unreal/sync/ue_apply.py').read_text()
    token = uuid.uuid4().hex
    filename = f'ace-archive-{token}.json'
    probe = f'''
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
utils = unreal.EditorLoadingAndSavingUtils
assert editor.get_editor_world().get_path_name() == WORLD and not editor.get_game_world()
assert not utils.get_dirty_map_packages() and not utils.get_dirty_content_packages()
state = json.loads(state_path().read_text())
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
assert [t for a in actors if OWNER in tags(a) for t in tags(a) if t.startswith(STATE_TAG)] == [STATE_TAG+state['revision']]
p = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))/'DesignStudio/Mirror'
active = revision_assets(actors)
assert set(state['active']) <= active and active
pins = set()
pin_file = state_path().with_name('ace-mirror-pins.json')
if pin_file.exists():
    pins.update(json.loads(pin_file.read_text()))
obsolete = sorted(prune_plan(p, active | set(state['previous']) | pins))
(state_path().parent/{filename!r}).write_text(json.dumps(obsolete))
if obsolete:
    unreal.SystemLibrary.quit_editor()
'''
    dest = f'"$HOME/AceUnreal/LiveOak/Saved/{filename}"'
    try:
        execute(script+'\n'+probe)
    except (RuntimeError, subprocess.SubprocessError):
        # An editor quit may close the HTTP connection before its reply.
        pass
    data = ssh(f'if test -f {dest}; then cat {dest}; rm -f {dest}; fi')
    if not data:
        return {'deferred':'House is not clean or the registry could not be verified'}
    names = json.loads(data)
    if not isinstance(names, list) or any(not isinstance(n, str) or len(n)!=21 or n[0]!='R' or any(c not in '0123456789abcdef' for c in n[1:]) for n in names):
        raise RuntimeError('Invalid Unreal archive plan')
    if names:
        for _ in range(20):
            if not ssh("pgrep -f '^/[^[:cntrl:]]*/MacOS/UnrealEditor [^[:cntrl:]]*LiveOak[.]uproject' || true").strip():
                break
            time.sleep(1)
        else:
            raise RuntimeError('Editor did not exit safely; no files moved')
    try:
        return json.loads(ssh('/usr/bin/python3 - '+ ' '.join(names), (ROOT/'unreal/remote/archive_mirror.py').read_bytes()))
    finally:
        if names:
            repair_editor()


if __name__ == '__main__':
    with editor_lock(blocking=False):
        print(json.dumps(maintain()))
