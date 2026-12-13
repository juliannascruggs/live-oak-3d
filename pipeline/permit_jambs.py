"""Conservative permit-raster jamb candidate extraction (never infer jambs from ticks)."""
from argparse import ArgumentParser
from itertools import groupby
from pathlib import Path
import hashlib
import json


LIVE_OAK_BANDS = {'F1-W00-3': (549, 1469, 642, 1485),
                  'F1-W04-0': (832, 1470, 896, 1488)}


def runs(values):
    for active, group in groupby(enumerate(values), key=lambda pair: pair[1]):
        indices = [i for i, _ in group]
        if active:
            yield indices[0], indices[-1]


def inspect_band(image, box):
    """Return candidates bracketed by ink through the wall and paired glazing.

    Work in the wall band only, with the wall along x and no dimensions in
    the crop. This deliberately does not certify corner-abutting symbols;
    if the symbol and corner share ink, retain the ambiguity for review.
    """
    band = image.convert('L').crop(box)
    w, h = band.size
    ink = [[band.getpixel((x, y)) < 150 for x in range(w)] for y in range(h)]
    full = list(runs(sum(ink[y][x] for y in range(h)) >= .85*h for x in range(w)))
    candidates = []
    for (left_start, left), (right, right_end) in zip(full, full[1:]):
        # A one-pixel separator or isolated corner stroke is not a solid
        # flanking wall. A thick continuous stroke isn't a glazing line.
        if right-left < 6 or min(left-left_start, right_end-right) < 2:
            continue
        lines = list(runs(sum(row[left+1:right]) >= .90*(right-left-1) for row in ink))
        if (len(lines) == 2 and lines[1][0]-lines[0][1] >= 2
                and all(end-start+1 <= .20*h for start, end in lines)):
            candidates.append((box[0]+left, box[0]+right))
    return candidates


def main():
    from PIL import Image

    parser = ArgumentParser(description=__doc__)
    parser.add_argument('sheet', type=Path)
    args = parser.parse_args()
    image = Image.open(args.sheet).transpose(Image.Transpose.ROTATE_90)
    if image.size != (3416, 2212):
        parser.error('p10 bands are picked in 3416×2212 upright pixels')
    result = {'sheet_sha256': hashlib.sha256(args.sheet.read_bytes()).hexdigest(),
              'units': 'upright native pixels, 90 degrees CCW',
              'openings': {oid: {'band': box, 'candidates': inspect_band(image, box)}
                           for oid, box in LIVE_OAK_BANDS.items()}}
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
