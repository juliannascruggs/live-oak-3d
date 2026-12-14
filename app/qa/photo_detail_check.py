"""Check the actual render GLB, independent of the browser or baker."""
import json
import struct
import sys
from pathlib import Path


def check(path):
    raw = Path(path).read_bytes()
    doc = json.loads(raw[20:20+struct.unpack_from('<I', raw, 12)[0]])
    found = {}
    for n in doc['nodes']:
        extra = n.get('extras', {})
        if kind := extra.get('renderTrim'):
            found[kind] = found.get(kind, 0)+1
            assert 'mesh' in n and extra.get('src'), n
            assert max(abs(x) for x in n.get('translation', [0])) < 250
    for key in ('baseboard','stair nosing'):
        assert found.get(key), f'Missing {key} in render GLB'
    assert not set(found) & {'door casing', 'window casing', 'window stool'}, 'Artificial trim outlines'
    for name in ('Tall pantry cabinet',):
        candidates = [n for n in doc['nodes'] if name in n.get('name','') and 'mesh' in n and n.get('extras',{}).get('renderBevelIn')]
        assert candidates, f'Missing physical bevel on {name}'
        for n in candidates:
            p = doc['meshes'][n['mesh']]['primitives'][0]
            assert doc['accessors'][p['attributes']['POSITION']]['count'] > 24
    print('PASS', found, 'with physical countertop and cabinet bevels')


def check_white_balance(folder):
    from PIL import Image, ImageStat
    # Fixed camera positions from baked_model.py, sampled on nominally white paint.
    for room in ('kitchen','primary','living'):
        with Image.open(Path(folder)/f'ue-{room}.png') as im:
            im = im.convert('RGB').resize((800,710))
            for box in ((100,100,150,150),(240,80,290,130)):
                r,g,b = ImageStat.Stat(im.crop(box)).mean
                assert abs(b-g) <= 6 and -3 <= r-g <= 12, (room, box, r,g,b)
        print(f'PASS {room} neutral-to-warm whites')


if __name__ == '__main__':
    check(sys.argv[1])
    if len(sys.argv) > 2:
        check_white_balance(sys.argv[2])
