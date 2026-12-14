"""Render the walkable GLB next to every verified local listing source."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re

from photo_crosscheck import ROOT, digest, inputs


def listing_inventory():
    photos, _, _ = inputs(ROOT / 'app')
    return sorted((p for p in photos if p['file'].startswith('photos/mls/')),
                  key=lambda p: listing_number(p['file']))


def listing_number(path):
    match = re.search(r'_img(\d+)\.jpg$', path)
    if not match:
        raise ValueError(f'Unrecognized listing filename: {path}')
    return int(match[1])


def camera_status(solve):
    return 'Validated angle' if solve and solve.get('validated') is True else 'Estimated angle'


def photo_floor(photo):
    # A photographic camera belongs inside the intact building. Cutaway
    # would remove upper ceilings and the roof over single-story rooms.
    if photo['type'] not in ('exterior', 'interior'):
        raise ValueError(f"Unexpected photographic view type: {photo['type']}")
    return 'both'


def render(args):
    from PIL import Image, ImageDraw, ImageFont
    from playwright.sync_api import sync_playwright
    from design_tool_outdoor import serve, editor
    from photo_views import capture

    photos = listing_inventory()
    solves = json.loads((ROOT/'pipeline/cameras/liveoak.json').read_text())
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = {'model': args.glb.name, 'model_sha256': digest(args.glb), 'photos': []}
    with sync_playwright() as pw, serve(ROOT/'app') as url:
        browser = pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        with editor(browser, url) as page:
            page.locator('#baked-file').set_input_files(args.glb)
            try:
                page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=30000)
            except Exception as exc:
                raise RuntimeError(page.locator('#status').text_content()) from exc
            for p in photos:
                if args.only and p['id'] not in args.only:
                    continue
                # No rejected calibration is applied; the logged viewing pose is a provisional seed.
                quality = camera_status(None)
                pose = p['pose']
                num = listing_number(p['file'])
                with Image.open(ROOT/p['file']) as raw:
                    h = args.height
                    w = round(raw.width/raw.height*h)
                    source = raw.convert('RGB').resize((w,h), Image.Resampling.LANCZOS)
                page.set_viewport_size({'width':w,'height':h})
                page.evaluate('f=>qaFloor(f)', photo_floor(p))
                model = Image.open(BytesIO(capture(page, pose['eye'], pose['target'], pose['fov']))).convert('RGB')
                if model.size != source.size:
                    raise RuntimeError(f'{p["id"]}: expected {source.size}, got {model.size}; do not stretch a camera image')
                page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=1000)
                title = f'{num:02d} / {p["id"]}   {p["view"]}  ·  {quality}'
                pair = Image.new('RGB',(2*w+8,h+66),'#202422')
                draw = ImageDraw.Draw(pair)
                font = ImageFont.load_default(size=18)
                draw.text((12,7),title,font=font,fill='white')
                draw.text((12,37),'Real photo',font=font,fill='white')
                draw.text((w+20,37),'Our model',font=font,fill='white')
                pair.paste(source,(0,66))
                pair.paste(model,(w+8,66))
                path = args.out/f'{num:02d}-{p["id"]}.jpg'
                pair.save(path,quality=91)
                manifest['photos'].append(dict(id=p['id'], listing_number=num, view=p['view'], source_sha256=p['sha256'],
                    filename=path.name, camera_status=quality, pose=pose, calibration=solves.get(p['id'], {}).get('status','not solved')))
                (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
                print(path,flush=True)
        browser.close()
    expected = {p['id'] for p in photos if not args.only or p['id'] in args.only}
    if {p['id'] for p in manifest['photos']} != expected:
        raise RuntimeError('Incomplete comparison run')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--height',type=int,default=560)
    render(parser.parse_args())
