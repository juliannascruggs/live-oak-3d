"""Fixed-view visual regressions for the kitchen wall and hall."""
import argparse
from pathlib import Path
from statistics import mean, median
from PIL import Image


def image(folder, name):
    with Image.open(folder/f'{name}-baked.png') as source:
        return source.convert('L').resize((830, 739))


def seam_score(im):
    # Ray-checked wall patch just to the left of the actual kitchen corner.
    # Sample a slanted 5px band following the former black seam, not the corner.
    rows = []
    for y in range(165, 336):
        x = round(188+(y-170)*.025)
        row = [im.getpixel((i,y)) for i in range(x-8,x+9)]
        rows.append(max(0,min(mean(row[:4]),mean(row[-4:]))-min(row[6:11])))
    return median(rows)


def metrics(folder):
    kitchen = image(folder, 'kitchen')
    hall = image(folder, 'hall')
    return {'kitchen seam dip / 255': seam_score(kitchen),
            'hall / kitchen mean': mean(hall.tobytes())/mean(kitchen.tobytes())}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    measured = metrics(args.folder)
    print(measured)
    failures = {k:v for (k,v), check in zip(measured.items(),(lambda x:x<=3,lambda x:x>=.6)) if not check(v)}
    assert not failures, failures
    # Deliberately broken 2px seam on a uniform wall must fail the same metric.
    broken = Image.new('L',(830,739),140)
    for y in range(165,336):
        broken.putpixel((round(188+(y-170)*.025),y),90)
    assert seam_score(broken) > 3
