"""Build a matched-camera render comparison board."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

before, after, output = map(Path, sys.argv[1:])
views = ['kitchen', 'primary', 'living', 'bath', 'front']
rows = [(before, 'ue-{}.png', 'Unreal before'), (after, 'ue-{}.png', 'Unreal after'),
        (before if (before/'kitchen-baked.png').is_file() else before/'final', '{}-baked.png', 'Walk-through before'), (after, '{}-baked.png', 'Walk-through after')]
width, height, label = 378, 336, 26
board = Image.new('RGB', (len(views)*(width+4), len(rows)*(height+label+4)), '#212121')
draw = ImageDraw.Draw(board)
for row, (folder, template, caption) in enumerate(rows):
    for col, name in enumerate(views):
        x, y = col*(width+4), row*(height+label+4)
        with Image.open(folder/template.format(name)) as im:
            tile = ImageOps.contain(im.convert('RGB'), (width, height), Image.Resampling.LANCZOS)
        board.paste(tile, (x, y+label))
        draw.text((x+6, y+7), f'{name.title()} | {caption}', fill='white')
board.save(output, quality=94, subsampling=0)
