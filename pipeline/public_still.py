"""Still-only bridge to the existing Live Oak editor. No launch or recovery."""
import json
import math
import subprocess
import uuid

from ue_sync import ROOT, SSH, ssh, editor_lock

PROJECT = '/Users/julianna/AceUnreal/LiveOak'
JOBS = '/Users/julianna/AceUnreal/still-jobs'
GUARD = r'''
set -e
editors=$(/bin/ps -axww -o pid=,command= | /usr/bin/awk '$0 ~ /^[[:space:]]*[0-9]+[[:space:]]+\/.*\/MacOS\/UnrealEditor([[:space:]]|$)/ {print $1}')
pid=$(/usr/sbin/lsof -nP -t -iTCP@127.0.0.1:30010 -sTCP:LISTEN)
[ -n "$pid" ] && [ "$editors" = "$pid" ] || exit 71
/bin/ps -ww -p "$pid" -o command= | /usr/bin/grep -F -- '/Users/julianna/AceUnreal/LiveOak/LiveOak.uproject ' >/dev/null || exit 71
'''
HASH = f'/usr/bin/shasum -a 256 {PROJECT}/Content/DesignStudio/House.umap {PROJECT}/Saved/ace-mirror-state.json'
SCRIPT = ROOT/'unreal/remote/single_editor_still.py'


class EditorBusy(RuntimeError):
    pass


class EditorOffline(RuntimeError):
    pass


# Fail closed for the service lifetime once an invariant fails.
unsafe = False


def worker_ready():
    if unsafe:
        return False
    try:
        return subprocess.run([SSH, '-o', 'ConnectTimeout=2', GUARD +
                               '/usr/bin/curl -fsS --max-time 2 http://127.0.0.1:30010/remote/info >/dev/null'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def execute(script, *, seconds=10):
    body = json.dumps({'objectPath':'/Script/PythonScriptPlugin.Default__PythonScriptLibrary', 'functionName':'ExecutePythonCommand', 'parameters':{'PythonCommand':script}}).encode()
    result = json.loads(ssh(GUARD + f'/usr/bin/curl -fsS --max-time {seconds} -X PUT -H "Content-Type: application/json" --data-binary @- http://127.0.0.1:30010/remote/object/call', body))
    if result.get('ReturnValue') is not True:
        raise EditorBusy('Unreal is busy — try again in a minute.')


def worker_status():
    if not worker_ready():
        return 'offline'
    try:
        code = SCRIPT.read_text() + '\nassert current_world() is not None'
        execute(code, seconds=3)
        return 'ready'
    except EditorBusy:
        return 'busy'
    except (OSError, subprocess.SubprocessError, ValueError):
        return 'offline'


def still(glb, camera):
    global unsafe
    folder = JOBS+'/'+uuid.uuid4().hex
    if not worker_ready():
        raise EditorOffline('Unreal rendering is offline right now.')
    with editor_lock(blocking=False):
        before = ssh(GUARD + HASH)
        ssh(f'umask 077; mkdir -p {folder}')
        try:
            ssh(f'umask 077; cat > {folder}/mesh.glb',glb)
            eye, target = [(x*30.48,z*30.48,y*30.48) for x,y,z in (camera['eye'],camera['target'])]
            aspect = camera['aspect']
            width, height = (1600, round(1600/aspect)) if aspect >= 1 else (round(1600*aspect),1600)
            fov = math.degrees(2*math.atan(math.tan(math.radians(camera['fov'])/2)*aspect))
            try:
                execute(SCRIPT.read_text()+f'\nrun({folder!r},{eye!r},{target!r},{fov!r},{width},{height})', seconds=120)
                status = ssh(f'for i in {{1..125}}; do if test -f {folder}/status; then cat {folder}/status; exit; fi; sleep 1; done; exit 1').decode()
            except (OSError, subprocess.SubprocessError, ValueError):
                # Cleanup could not be confirmed; stop accepting work in this editor.
                unsafe = True
                raise EditorOffline('Unreal render cleanup could not be confirmed')
            try:
                verified = ssh(GUARD + HASH) == before and status in ('ready', 'busy', 'failed')
            except (OSError, subprocess.SubprocessError):
                verified = False
            if not verified:
                unsafe = True
                raise EditorOffline('Unreal render safety check failed')
            if status == 'busy':
                raise EditorBusy('Unreal is busy — try again in a minute.')
            if status != 'ready':
                raise RuntimeError('Temporary Unreal render failed')
            return ssh(f'cat {folder}/still.png')
        finally:
            ssh(f'rm -rf -- {folder}')
