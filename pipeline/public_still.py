"""Render browser snapshots only in the separate DesignEaseStill project."""
import json
from pathlib import Path
import subprocess
import uuid

from ue_sync import ROOT, SSH, ssh

PROJECT = '/Users/julianna/AceUnreal/DesignEaseStill'
WORLD = '/Game/DesignStudio/House.House'
GUARD = f"assert Path(unreal.Paths.get_project_file_path()).resolve() == Path({PROJECT+'/DesignEaseStill.uproject'!r}); assert unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name() == {WORLD!r}"


def worker_ready():
    """Bound the entire laptop probe, including connection setup. Never launch Unreal."""
    probe = f'''
set -e
pid=$(/usr/sbin/lsof -nP -t -iTCP@127.0.0.1:30011 -sTCP:LISTEN)
/bin/ps -ww -p "$pid" -o command= | /usr/bin/grep -F -- '{PROJECT}/DesignEaseStill.uproject ' >/dev/null
/usr/bin/curl -fsS --connect-timeout 1 --max-time 2 http://127.0.0.1:30011/remote/info >/dev/null
'''
    try:
        return subprocess.run([SSH, '-o', 'ConnectTimeout=2', probe],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=4).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def execute(script):
    command = 'import unreal; from pathlib import Path\n'+GUARD+'\n'+script
    body = json.dumps({'objectPath':'/Script/PythonScriptPlugin.Default__PythonScriptLibrary', 'functionName':'ExecutePythonCommand', 'parameters':{'PythonCommand':command}}).encode()
    result = json.loads(ssh('curl -fsS --max-time 95 -X PUT -H "Content-Type: application/json" --data-binary @- http://127.0.0.1:30011/remote/object/call',body))
    if result.get('ReturnValue') is not True:
        raise RuntimeError('Scratch Unreal rejected the request')


def still(glb, camera):
    import math
    folder = PROJECT+'/jobs/'+uuid.uuid4().hex
    ssh(f'umask 077; mkdir {folder}')
    try:
        ssh(f'umask 077; cat > {folder}/mesh.glb',glb)
        eye, target = [(x*30.48,z*30.48,y*30.48) for x,y,z in (camera['eye'],camera['target'])]
        aspect = camera['aspect']
        width, height = (1600, round(1600/aspect)) if aspect >= 1 else (round(1600*aspect),1600)
        fov = math.degrees(2*math.atan(math.tan(math.radians(camera['fov'])/2)*aspect))
        capture = (ROOT/'unreal/remote/render_still.py').read_text().replace('if map_clean:', 'if False:')
        assert 'if False:' in capture
        script = (ROOT/'unreal/remote/public_still_job.py').read_text()
        execute(f"d={{}}; exec({capture!r},d); exec({script!r},d); d['run']({folder!r},{eye!r},{target!r},{fov!r},{width},{height})")
        return ssh(f'for i in {{1..60}}; do if test -f {folder}/ready && test -s {folder}/still.png; then cat {folder}/still.png; exit; fi; sleep 1; done; exit 1')
    finally:
        ssh(f'rm -rf -- {folder}')
