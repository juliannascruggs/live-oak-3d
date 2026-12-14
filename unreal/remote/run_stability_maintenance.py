"""Safely derive the archive list inside Unreal before shutting down for maintenance."""
from pathlib import Path
import time
from ue_sync import execute, ssh, ROOT


def main():
    script = (ROOT/'unreal/sync/ue_apply.py').read_text()
    probe = '''
import unreal
from pathlib import Path
assert unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name() == WORLD
assert not unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()
assert not unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()
p = Path.home()/'AceUnreal/LiveOak/Content/DesignStudio/Mirror'
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
active = {revision(c.static_mesh.get_path_name()) for a in actors for c in a.get_components_by_class(unreal.StaticMeshComponent) if c.static_mesh} - {None}
assert active
previous = max((f for f in p.iterdir() if revision(MIRROR+'/'+f.name) and f.name not in active), key=lambda f: f.stat().st_mtime, default=None)
keep = active | ({previous.name} if previous else set())
obsolete = prune_plan(p, keep)
(p.parents[3]/'archive-plan.txt').write_text(' '.join(sorted(obsolete)))
if obsolete:
    unreal.SystemLibrary.quit_editor()
'''
    base = '$HOME/AceUnreal'
    ssh(f'rm -f "{base}/archive-plan.txt"')
    try:
        execute(script+'\n'+probe)
    except Exception:
        # Quit can close the HTTP connection before its response is flushed.
        pass
    plan = ssh(f'cat "{base}/archive-plan.txt"').decode().split()
    if not plan:
        print('No obsolete revisions to archive')
        return
    for _ in range(15):
        if not ssh("pgrep -f '^/[^[:cntrl:]]*/MacOS/UnrealEditor [^[:cntrl:]]*LiveOak[.]uproject' || true").strip():
            break
        time.sleep(2)
    else:
        raise RuntimeError('Editor did not exit safely; no files were moved')
    assert all(len(x) == 21 and x[0]=='R' and all(c in '0123456789abcdef' for c in x[1:]) for x in plan)
    print(ssh(f'/usr/bin/python3 - {" ".join(plan)}', (ROOT/'unreal/remote/stabilize_laptop.py').read_bytes()).decode(), end='')
    app = '/Users/Shared/Epic Games/UE_5.9/Engine/Binaries/Mac/UnrealEditor.app'
    ssh(f'/usr/bin/open -g -a "{app}" --args "{base}/LiveOak/LiveOak.uproject" /Game/DesignStudio/House')


if __name__ == '__main__':
    main()
