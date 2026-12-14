"""Offline mover for freshly validated generated Unreal revisions."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid

REV = re.compile(r'R[0-9a-f]{20}')
BATCH = re.compile(r'mirror-[a-f0-9]{32}')
TTL = 7 * 86400


def checked(path):
    if path.resolve() != path.absolute() or path.is_symlink():
        raise ValueError(f'Unexpected symlink: {path}')
    return path


def expire(root, now):
    expired = []
    for batch in root.iterdir():
        if not BATCH.fullmatch(batch.name) or batch.is_symlink() or not batch.is_dir():
            continue
        marker = batch/'archive.json'
        try:
            data = json.loads(checked(marker).read_text())
            names = data['revisions']
            if not names or not all(REV.fullmatch(n) for n in names) or now-data['archived_at'] < TTL:
                continue
            entries = set(batch.iterdir())
            if entries != {marker, *(batch/n for n in names)} or any(f.is_symlink() or not f.is_dir() for f in entries-{marker}):
                continue
        except (OSError, ValueError, TypeError, KeyError):
            continue
        shutil.rmtree(batch)
        expired.append(batch.name)
    return sorted(expired)


def archive(base, names):
    if len(names) != len(set(names)) or not all(REV.fullmatch(n) for n in names):
        raise ValueError('Invalid revision names')
    if names and any(line.strip().endswith('/MacOS/UnrealEditor') for line in subprocess.check_output(['/bin/ps','-axo','comm='], text=True).splitlines()):
        raise RuntimeError('Refusing to move assets while Unreal is open')
    mirror = checked(base/'LiveOak/Content/DesignStudio/Mirror')
    root = checked(base/'backups/mirror-managed')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    sources = [checked(mirror/n) for n in names]
    if any(not f.is_dir() or any(p.is_symlink() for p in f.rglob('*')) for f in sources):
        raise ValueError('Revision path changed since validation')
    now = time.time()
    if sources:
        batch = root/('mirror-'+uuid.uuid4().hex)
        batch.mkdir(mode=0o700)
        moved = []
        try:
            for f in sources:
                f.rename(batch/f.name)
                moved.append(f)
            (batch/'archive.json').write_text(json.dumps({'archived_at':now,'revisions':names}))
        except Exception:
            for f in reversed(moved):
                (batch/f.name).rename(f)
            raise
    return {'archived':names, 'expired':expire(root, now)}


if __name__ == '__main__':
    import sys
    print(json.dumps(archive(Path.home()/'AceUnreal', sys.argv[1:])))
