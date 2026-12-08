"""Build 700 px high, unretouched listing/render pairs after check.py."""
from pathlib import Path
import sys
from PIL import Image

root = Path(__file__).resolve().parents[2]
out = root / 'build' / (sys.argv[1] if len(sys.argv) > 1 else 'v3')
out.mkdir(parents=True, exist_ok=True)
for i, (suffix, shot) in enumerate(zip(('001_img4', '004_img1', '038_img39'),
          ('001-img4-bouldin', '004-img1-live-oak-corner', '038-img39-courtyard')), 1):
    panels = []
    for path in (next((root/'photos/mls').glob(f'*_{suffix}.jpg')), root/'app/qa'/f'{shot}.png'):
        with Image.open(path) as image:
            panels.append(image.convert('RGB').resize((round(image.width * 700 / image.height), 700), Image.Resampling.LANCZOS))
    pair = Image.new('RGB', (sum(p.width for p in panels) + 8, 700), '#222222')
    pair.paste(panels[0], (0, 0))
    pair.paste(panels[1], (panels[0].width + 8, 0))
    pair.save(out/f'cmp{i}.jpg', quality=94, subsampling=0)
