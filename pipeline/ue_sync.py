"""Mirror a Design Studio JSON (via the real web exporter) or Unreal ZIP to Live Oak."""
import argparse
from contextlib import contextmanager
import fcntl
import functools
import json
import math
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import threading
import uuid
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
SSH = Path.home()/'.hermes/bin/laptop-ssh'
REMOTE = '/Users/julianna/AceUnreal/mirror'


@contextmanager
def editor_lock(*, blocking=True):
    """Serialize sync, capture and maintenance across local bridge processes."""
    path = Path.home()/'.hermes/liveoak-unreal.lock'
    with os.fdopen(os.open(path, os.O_CREAT | os.O_RDWR, 0o600), 'r+') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        yield


def ssh(command, data=None):
    return subprocess.run([SSH, command], input=data, check=True, stdout=subprocess.PIPE, timeout=480).stdout


def execute(command):
    body = json.dumps({'objectPath':'/Script/PythonScriptPlugin.Default__PythonScriptLibrary',
        'functionName':'ExecutePythonCommand','parameters':{'PythonCommand':command}}).encode()
    resp = json.loads(ssh('curl -fsS --max-time 420 -X PUT -H "Content-Type: application/json" --data-binary @- http://127.0.0.1:30010/remote/object/call',body))
    if resp.get('ReturnValue') is not True:
        raise RuntimeError(f'Unreal Python returned {resp}')


class EditorUnavailable(RuntimeError):
    pass


def repair_editor():
    """Start the fixed LiveOak project, never force-quit an editor."""
    try:
        output = ssh('''
set -e
app='/Users/Shared/Epic Games/UE_5.9/Engine/Binaries/Mac/UnrealEditor.app'
project="$HOME/AceUnreal/LiveOak/LiveOak.uproject"
for pid in $(/usr/sbin/lsof -nP -t -iTCP:30010 -sTCP:LISTEN | sort -u); do
    exe=$(/bin/ps -ww -p "$pid" -o comm= | xargs -0)
    case "$exe" in
        '/Users/Shared/Epic Games/UE_5.9/Engine/'*/MacOS/CrashReportClient) kill -TERM "$pid";;
        "$app/Contents/MacOS/UnrealEditor") ;;
        *) printf '%s\\n' 'Unexpected process listening on port 30010' >&2; exit 1;;
    esac
done
launched=no
if ! /usr/bin/pgrep -f '^/[^[:cntrl:]]*/MacOS/UnrealEditor [^[:cntrl:]]*LiveOak[.]uproject' >/dev/null; then
    editors=$(/bin/ps -axww -o command= | /usr/bin/grep -E '^/[^[:cntrl:]]*/MacOS/UnrealEditor( |$)' || true)
    if [ -n "$editors" ]; then
        # Only the bare launch signature is eligible for a graceful quit.
        # A project argument (or any unrecognized launch argument) fails closed.
        if [ "$editors" != "$app/Contents/MacOS/UnrealEditor" ]; then
            printf '%s\\n' wrong_project; exit 0
        fi
        /usr/bin/osascript -e 'with timeout of 15 seconds' -e 'tell application id "com.epicgames.UnrealEditor" to quit' -e 'end timeout' >/dev/null 2>&1 || { printf '%s\\n' chooser_blocked; exit 0; }
        for i in {1..15}; do
            /usr/bin/pgrep -f '^/[^[:cntrl:]]*/MacOS/UnrealEditor( |$)' >/dev/null || break
            /bin/sleep 1
        done
        if /usr/bin/pgrep -f '^/[^[:cntrl:]]*/MacOS/UnrealEditor( |$)' >/dev/null; then
            printf '%s\\n' chooser_blocked; exit 0
        fi
    fi
    test -f "$project" || { printf '%s\\n' project_missing; exit 0; }
    /usr/bin/open -g -a "$app" --args "$project" /Game/DesignStudio/House
    launched=yes
fi
for attempt in {1..75}; do
    if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:30010/remote/info >/dev/null 2>&1; then
        printf '%s\\n' "$launched"
        exit 0
    fi
    /bin/sleep 2
done
printf '%s\\n' editor_unavailable
''').decode().strip()
    except (OSError, subprocess.SubprocessError) as exc:
        code = 'macbook_offline' if getattr(exc, 'returncode', None) == 255 else 'editor_unavailable'
        raise EditorUnavailable(code) from exc
    if output not in {'yes', 'no'}:
        raise EditorUnavailable(output if output in {'wrong_project', 'chooser_blocked', 'project_missing'} else 'editor_unavailable')
    if output == 'yes':
        import time
        for _ in range(30):
            try:
                execute("import unreal; assert unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name() == '/Game/DesignStudio/House.House'")
                break
            except (RuntimeError, subprocess.SubprocessError):
                time.sleep(2)
        else:
            raise EditorUnavailable('editor_unavailable')
    return output == 'yes'


def with_editor_recovery(operation):
    repair_editor()
    try:
        return operation()
    except Exception as original:
        try:
            restarted = repair_editor()
        except EditorUnavailable:
            raise
        except Exception as recovery:
            raise EditorUnavailable('editor_unavailable') from recovery
        if not restarted:
            raise original
        return operation()


def export(design, target):
    from playwright.sync_api import sync_playwright, expect
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *_): pass
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=ROOT/'app')) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser=p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page=browser.new_page(accept_downloads=True)
            three=Path(os.getenv('QA_THREE',ROOT/'build/node_modules/three'))
            if three.is_dir():
                page.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r:r.fulfill(path=three/r.request.url.split('@0.169.0/',1)[1],content_type='text/javascript'))
            page.goto(f'http://127.0.0.1:{server.server_port}/?qa=1')
            page.locator('[data-ready=true]').wait_for(timeout=45000)
            page.locator('[data-tab=files]').click()
            page.locator('#json-file').set_input_files(design)
            expect(page.locator('#status')).to_contain_text('Design loaded.',timeout=30000)
            if 'unavailable' in page.locator('#status').inner_text():
                raise RuntimeError('A referenced product image could not be loaded; refusing finish fallback')
            with page.expect_download(timeout=60000) as dl: page.locator('#unreal').click()
            dl.value.save_as(target)
        finally: server.shutdown()


def sync(package, *, render=False):
    folder = f'{REMOTE}/{uuid.uuid4().hex}'
    try:
        return _sync(package, folder, render)
    finally:
        if render:
            ssh(f'rm -rf -- {folder}')


def _sync(package, folder, render):
    ssh(f'umask 077; mkdir -p {folder}')
    with zipfile.ZipFile(package) as z:
        for name, limit in [('design.json',1_000_000),('design.glb',128_000_000)]:
            if z.getinfo(name).file_size > limit: raise ValueError(f'{name} exceeds mirror limit')
            ssh(f'umask 077; cat > {folder}/{name}', z.read(name))
    script = ROOT/'unreal/sync/ue_apply.py'
    ssh(f'umask 077; cat > {folder}/ue_apply.py',script.read_bytes())
    delta = (script.parent/'glb_delta.py').read_text()
    execute(f"d={{}}; exec({delta!r},d); exec(open({folder+'/ue_apply.py'!r}).read(),d); d['run']({folder!r}, {render!r})")
    result=json.loads(ssh(f'cat {folder}/result.json'))
    if not result['ok']: raise RuntimeError(result['error'])
    return result


def capture(target, eye=None, look_at=None, *, fov=None, aspect=1.6):
    remote = f'{REMOTE}/capture-{uuid.uuid4().hex}.png'
    if eye is None:
        camera = (ROOT/'unreal/remote/frame_house.py').read_text()
    else:
        if look_at is None:
            raise ValueError('A camera target is required')
        e, t = [(x*30.48,z*30.48,y*30.48) for x,y,z in (eye,look_at)]
        camera = (f'import unreal; e=unreal.Vector(*{e!r}); t=unreal.Vector(*{t!r}); '
                  'unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(e,unreal.MathLibrary.find_look_at_rotation(e,t))')
    width, height = (1600,1000) if fov is None else ((1600, round(1600/aspect)) if aspect >= 1 else (round(1600*aspect),1600))
    if fov is not None and eye is not None:
        horizontal = math.degrees(2*math.atan(math.tan(math.radians(fov)/2)*aspect))
        script = (ROOT/'unreal/remote/render_still.py').read_text()
        execute(f"d={{}}; exec({script!r},d); d['render']({remote!r},{e!r},{t!r},{horizontal!r},{width},{height})")
    else:
        execute(camera + f'\nunreal.AutomationLibrary.take_high_res_screenshot({width},{height},{remote!r},delay=2)')
    wait = f'[[ -s {remote} ]]' if fov is not None else f'[[ "$(tail -c 8 {remote} 2>/dev/null | xxd -p)" == "49454e44ae426082" ]]'
    raw = ssh(f'for attempt in {{1..60}}; do if {wait}; then cat {remote}; rm -f {remote}; exit; fi; sleep 1; done; exit 1')
    # Unreal's render-target exporter may append bytes after the logical PNG end.
    if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise RuntimeError('Unreal did not produce a PNG')
    offset = 8
    while offset + 12 <= len(raw):
        length = int.from_bytes(raw[offset:offset+4], 'big')
        kind = raw[offset+4:offset+8]
        offset += length + 12
        if length == 0 and kind == b'IEND' and raw[offset-4:offset] == b'\xaeB`\x82':
            raw = raw[:offset]
            break
    else:
        raise RuntimeError('Unreal PNG is incomplete')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_bytes(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('design', type=Path)
    p.add_argument('--screenshot', type=Path, help='Unreal viewport PNG')
    p.add_argument('--eye', nargs=3, type=float, metavar=('X','Y','Z'))
    p.add_argument('--look-at', nargs=3, type=float, metavar=('X','Y','Z'))
    a=p.parse_args()
    if bool(a.eye) != bool(a.look_at): p.error('--eye and --look-at must be used together')
    with tempfile.TemporaryDirectory() as temp:
        package=a.design
        if a.design.suffix.lower()=='.json':
            package=Path(temp)/'snapshot.zip'; export(a.design,package)
        with editor_lock():
            print(json.dumps(sync(package)), flush=True)
            if a.screenshot:
                capture(a.screenshot, a.eye, a.look_at)


if __name__=='__main__': main()
