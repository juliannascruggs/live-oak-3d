"""Run the optional walkable output of the existing private render bridge."""
import json
import struct
import uuid
from ue_sync import ROOT, ssh


def bake(design, glb):
    size, kind = struct.unpack_from('<I4s', glb, 12)
    if kind != b'JSON' or size > len(glb)-20 or size > 10_000_000:
        raise ValueError('Invalid scene header')
    doc = json.loads(glb[20:20+size])
    if any('uri' in row for key in ('images','buffers') for row in doc.get(key, [])):
        raise ValueError('Scene must be self-contained')
    # Nick's rule (Dec 14 2026): never run Blender on the laptop while Unreal is open.
    if b'OPEN' in ssh('pgrep -x UnrealEditor >/dev/null && echo OPEN || echo CLOSED'):
        raise RuntimeError('Unreal is open on the laptop; Blender bake refused')
    folder = '$HOME/AceUnreal/baker/job-'+uuid.uuid4().hex
    ssh(f'umask 077; mkdir {folder}')
    try:
        for name, data in [('design.glb', glb), ('design.json', json.dumps(design).encode()),
                           ('bake.py', (ROOT/'unreal/remote/bake_cycles.py').read_bytes()),
                           ('bake_rules.py', (ROOT/'unreal/remote/bake_rules.py').read_bytes())]:
            ssh(f'umask 077; cat > {folder}/{name}', data)
        return ssh(f'cd {folder} && BAKE_METAL=1 ../Blender.app/Contents/MacOS/Blender -b -t 10 --python-exit-code 1 --python bake.py -- design.glb design.json baked.glb > bake.log && test -s baked.glb && test $(wc -c < baked.glb) -lt 150000000 && cat baked.glb')
    finally:
        ssh(f'rm -rf -- {folder}')
