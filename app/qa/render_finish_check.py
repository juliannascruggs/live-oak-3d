"""Fixed-camera checks for Live Oak's render correction (Pillow only)."""
import argparse
from pathlib import Path
from statistics import median
from PIL import Image, ImageStat


def diagonal(image, start, end):
    """Median luminance step across a known interior wall seam, excluding ends."""
    im = image.convert('L')
    x0, y0 = start
    dx, dy = end[0] - x0, end[1] - y0
    def samples(shift):
        return [im.getpixel((round(x0 + dx*t/100 + shift), round(y0 + dy*t/100))) for t in range(16, 89)]
    return median(abs(a-b) for a,b in zip(samples(-4), samples(4)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('bake', type=Path)
    p.add_argument('unreal', type=Path)
    a = p.parse_args()
    seams = {'primary': ((449,585),(829,56)), 'kitchen': ((265,412),(498,161))}
    for room, segment in seams.items():
        with Image.open(a.bake/f'{room}-baked.png') as im:
            assert im.size == (830,739), im.size
            value = diagonal(im, *segment)
        print(f'{room} diagonal luminance step: {value}/255')
        assert value <= 2, f'{room}: visible diagonal seam'
    screen = Image.open(a.bake/'living-baked.png').convert('L').crop((435,260,575,350))
    value = ImageStat.Stat(screen).mean[0]
    print(f'Screen luminance: {value:.1f}/255')
    assert 28 < value < 90, 'Screen should read as powered-off glass, not a black hole or white panel'
    with Image.open(a.bake/'bath-baked.png') as im:
        value = ImageStat.Stat(im.convert('L').crop((200,200,650,650))).mean[0]
    print(f'Primary bath luminance: {value:.1f}/255')
    assert 40 < value < 248, 'Primary bath should not be a blackout or whiteout'
    for filename in ('ue-kitchen.png','ue-primary.png','ue-living.png'):
        with Image.open(a.unreal/filename) as im:
            # At least one channel pinned at 255 (including saturated color).
            clipped = sum(max(px)==255 for px in im.convert('RGB').get_flattened_data())/(im.width*im.height)
            print(f'{filename}: {clipped:.2%} clipped')
            assert clipped < .02, filename


if __name__ == '__main__':
    main()
