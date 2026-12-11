"""Assemble four owner-photo/model pairs after a successful fast render."""
import argparse
from pathlib import Path
from PIL import Image

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('round', type=int)
p.add_argument('--input', type=Path, default=Path('build/fast6'))
p.add_argument('--output', type=Path, default=Path('build/quick'))
a = p.parse_args()
a.output.mkdir(parents=True, exist_ok=True)
sheet = Image.new('RGB', (2000, 1000), '#232323')
for i in range(4):
    with Image.open(a.input / f'photo-{i+1}-side-by-side.jpg') as pair:
        pair.thumbnail((992, 492), Image.Resampling.LANCZOS)
        sheet.paste(pair, (i % 2 * 1000 + (1000-pair.width)//2, i // 2 * 500))
for name in (f'round-{a.round}.jpg', 'latest.jpg'):
    dest = a.output / name
    tmp = dest.with_suffix('.tmp')
    sheet.save(tmp, format='JPEG', quality=92)
    tmp.replace(dest)
    print(dest)
