"""One-time, reversible laptop maintenance; run only with LiveOak closed."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import time


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('revisions', nargs='+')
    args = p.parse_args()
    base = Path.home() / 'AceUnreal'
    project = base / 'LiveOak'
    mirror = project / 'Content/DesignStudio/Mirror'
    paths = [mirror / name for name in args.revisions]
    if len(set(paths)) != len(paths) or any(not re.fullmatch(r'R[0-9a-f]{20}', f.name) or f.is_symlink() or f.parent != mirror or not f.is_dir() for f in paths):
        p.error('Unexpected revision paths')
    if any(line.strip().endswith('/MacOS/UnrealEditor') for line in subprocess.check_output(['/bin/ps', '-axo', 'comm='], text=True).splitlines()):
        p.error('Close Unreal before archiving revisions')
    ini = project / 'Config/DefaultEngine.ini'
    original = ini.read_text()
    section = '[/Script/Engine.RendererSettings]'
    if original.count(section) != 1:
        p.error('Expected a single renderer settings section')
    updated = re.sub(r'(?m)^\s*r\.Nanite(?:\.ProjectEnabled)?\s*=.*$', '', original)
    updated = updated.replace(section, section+'\nr.Nanite.ProjectEnabled=0\nr.Nanite=0')
    http_section = '[HTTPServer.Listeners]'
    override = '+ListenerOverrides=(Port=30010,BindAddress=localhost,ReuseAddressAndPort=true)'
    if http_section not in updated:
        updated = updated.rstrip() + f'\n\n{http_section}\n{override}\n'
    elif override not in updated:
        p.error('Inspect existing HTTP listener overrides before enabling fast restart')
    backup = base / 'backups' / ('stability-' + time.strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(mode=0o700, parents=True)
    shutil.copy2(ini, backup / ini.name)
    tmp = ini.with_suffix('.tmp')
    tmp.write_text(updated)
    os.replace(tmp, ini)
    for f in paths:
        f.rename(backup / f.name)
    print(f'Archived {len(paths)} revisions in {backup}')


if __name__ == '__main__':
    main()
