"""Check exported floor tags and compare fixed-view floor reflections and joints."""
import json
import struct
import sys
from pathlib import Path


def check_container(path):
    raw = Path(path).read_bytes()
    assert len(raw) < 150_000_000
    size = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20+size])
    layers = {n['extras']['bakedLayer'] for n in doc['nodes'] if n.get('extras', {}).get('bakedFloorFinish')}
    assert layers == {'ground', 'upper'}, f'Both finished floors must be independently tagged for reflections, got {layers}'


# Pixel stations at the diagnosed lower edges in the fixed 830x739 views.
SEAM_STATIONS = {'primary': [(133, 628), (216, 613), (307, 594)],
                 'kitchen': [(390, 495), (456, 498), (514, 502)],
                 'living': [(41, 560), (83, 565), (124, 569)]}


def seam_dips(folder):
    from PIL import Image
    for room, stations in SEAM_STATIONS.items():
        with Image.open(Path(folder)/f'{room}-baked.png') as source:
            image = source.convert('L').resize((830, 739))
        for x, y in stations:
            pixels = image.tobytes()
            profile = [sum(pixels[yy*830+x-2:yy*830+x+3])/5 for yy in range(y-9,y+10)]
            shoulders = min(sum(profile[:4])/4, sum(profile[-4:])/4)
            yield x, y, max(0, shoulders-min(profile[4:-4]))


def check_sheen(folder):
    from PIL import Image
    # Matched views with/without color writes, sampled on foreground floors.
    for room in ('kitchen','living'):
        samples = []
        for suffix in ('baked','no-sheen'):
            with Image.open(Path(folder)/f'{room}-{suffix}.png') as image:
                samples.append(image.convert('L').resize((830,739)).crop((150,580,700,715)).tobytes())
        share = sum(abs(a-b)>3 for a,b in zip(*samples))/len(samples[0])
        print(f'{room}: floor pixels changing by >3/255: {share:.1%}')
        assert share >= .05, (room, share)


if __name__ == '__main__':
    check_container(sys.argv[1])
    if len(sys.argv)>2:
        check_sheen(sys.argv[2])
        dips = list(seam_dips(sys.argv[2]))
        print('Primary, kitchen and living joint luminance dips / 255:', dips)
        assert max(d for _,_,d in dips) <= 8, dips
