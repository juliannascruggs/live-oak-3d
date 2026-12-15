"""Start one bounded handoff to the existing crawler, never overlap it."""
import fcntl
import os
from pathlib import Path
import signal
import subprocess


def acquire(pipe, city, directory, log):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory/'.acquisition.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {'status':'already_running'}
    # bulk.py also claims this lock before any portal access, closing the race
    # with a manually launched downloader between our probe and the spawn.
    uv = Path.home()/'.local/bin/uv'
    cmd = [str(uv), 'run', '--offline','--with','pymupdf==2.2','--with','shapely==2.2.0',
           '--with','playwright==1.66.0','python3','-u',str(pipe/'corpus/bulk.py'),
           '--city',str(city),'--out',str(directory),'--limit','8','--archive-to-laptop',
           '--skip-permit','2026-153149 PR','--skip-permit','2026-152823 PR','--skip-permit','2026-152178 PR']
    env = dict(os.environ, PATH='/opt/homebrew/bin:'+os.environ.get('PATH','/usr/bin:/bin'))
    with log.open('w') as stream:
        child = subprocess.Popen(cmd, stdout=stream, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        try:
            code = child.wait(timeout=320)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
            return {'status':'time_budget_reached'}
    return {'status':'finished' if code==0 else 'failed_or_overlap', 'exit_code':code}
