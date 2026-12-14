"""Compare locked camera smooth-wall patches; run after baked_model.py (WebKit)."""
from pathlib import Path
import argparse
from statistics import median
from PIL import Image, ImageFilter


def patch(path, box):
    image = Image.open(path).convert('L').crop(box)
    smooth = image.filter(ImageFilter.MedianFilter(3))
    pixels = sorted(image.tobytes())
    residual = sorted(abs(v-w) for v,w in zip(image.tobytes(), smooth.tobytes()))
    return median(pixels), residual[int(.95*len(residual))]


def check(folder):
    # Fixed cameras/viewport from baked_model.py. No edges or deliberate material grain.
    results = []
    for name, box in [('kitchen',(750,260,800,425)), ('primary',(220,190,330,270))]:
        brightness, speckle = patch(folder/f'{name}-baked.png', box)
        print(f'{name}: wall median={brightness}, median-filter residual p95={speckle}')
        results.append((name,brightness,speckle))
    assert all(brightness >= 105 and speckle <= 5 for _,brightness,speckle in results), results


def check_unreal(folder):
    for name in ('kitchen','primary','front','living'):
        with Image.open(folder/f'ue-final-{name}.png') as im:
            hist = im.convert('L').histogram()
            count = im.width*im.height
        low, high = sum(hist[:3])/count, sum(hist[-3:])/count
        print(f'Unreal {name}: near black={low:.2%}, near white={high:.2%}')
        assert max(low,high) <= .02, (name,low,high)
    brightness,_ = patch(folder/'ue-final-kitchen.png', (400,320,490,430))
    assert 140 <= brightness <= 225, f'Unreal kitchen wall brightness {brightness}'


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder', type=Path)
    cli.add_argument('--unreal', type=Path)
    args = cli.parse_args()
    check(args.folder)
    if args.unreal:
        check_unreal(args.unreal)
