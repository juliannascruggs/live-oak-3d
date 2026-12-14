"""Render the walkable GLB next to every verified local listing source."""
import argparse
from io import BytesIO
import json
import math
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


def matched_camera(photo, solve, size):
    if (not solve or solve.get('validated') is not True or solve.get('sha256') != photo['sha256']
            or solve.get('size_px') != list(size) or any(c.get('holdout') for c in solve.get('missing_landmarks', []))):
        return None
    errors = [c['error_px'] for c in solve.get('controls', []) if c['role'] == 'holdout']
    if not errors or any(not math.isfinite(e) or e < 0 or e > 5 for e in errors):
        return None
    try:
        k, r, eye = (solve[key] for key in ('intrinsics', 'rotation', 'eye_ft'))
        if len(k) != 3 or any(len(row) != 3 for row in k) or len(r) != 3 or len(eye) != 3:
            return None
        if not all(map(math.isfinite, [*sum(k, []), *r, *eye])) or min(k[0][0], k[1][1]) <= 0 or k[2] != [0, 0, 1] or k[1][0] != 0:
            return None
    except (TypeError, KeyError):
        return None
    return {'eye': eye, 'rotation': r, 'intrinsics': k, 'size': list(size)}


def edge_distance(model_edges, photo_edges):
    """Median one-way edge distance in units of the full image width."""
    import cv2
    import numpy as np
    if model_edges.shape != photo_edges.shape or model_edges.ndim != 2:
        raise ValueError('Edge maps must share the same raster')
    if not model_edges.any() or not photo_edges.any():
        return math.inf
    distance = cv2.distanceTransform(np.uint8(~photo_edges), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    return float(np.median(distance[model_edges])) / model_edges.shape[1]


def edge_overlay(source, model):
    import cv2
    import numpy as np
    from PIL import Image

    def lines(im):
        gray = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY)
        # Keep supported long segments rather than counting tile, upholstery,
        # or lightmap texture as evidence of architectural alignment.
        detected = cv2.createLineSegmentDetector().detect(gray)[0]
        mask = np.zeros(gray.shape, np.uint8)
        if detected is not None:
            for ax, ay, bx, by in detected.reshape(-1, 4):
                if math.hypot(bx-ax, by-ay) >= gray.shape[1] * .045:
                    cv2.line(mask, (round(ax), round(ay)), (round(bx), round(by)), 1)
        return mask.astype(bool)

    model_edges, photo_edges = lines(model), lines(source)
    overlay = np.asarray(source).copy()
    overlay[model_edges] = (0, 255, 235)
    return edge_distance(model_edges, photo_edges), Image.fromarray(overlay)


def photo_floor(photo):
    # A photographic camera belongs inside the intact building. Cutaway
    # would remove upper ceilings and the roof over single-story rooms.
    if photo['type'] not in ('exterior', 'interior'):
        raise ValueError(f"Unexpected photographic view type: {photo['type']}")
    return 'both'


def approved_exteriors():
    """Same captures as the owner-approved boards; these are reference poses, not solves."""
    from photo_views import VIEWS
    return {photo: (eye, target, fov) for photo, (_, eye, target, fov) in
            zip(('P11', 'P42', 'P16', 'P12'), VIEWS, strict=True)}


def render(args):
    from PIL import Image, ImageDraw, ImageFont
    from base64 import b64decode
    import numpy as np
    from photo_lineup import assess, edge_map, rendered_landmarks

    masks = json.loads(args.masks.read_text()) if args.masks else {}

    def source_mask(photo, size):
        entry = masks.get(photo['id'])
        if not entry or entry.get('photo_sha256') != photo['sha256']:
            return None
        path = args.masks.parent / entry['file']
        if not path.is_file() or digest(path) != entry.get('mask_sha256'):
            return None
        with Image.open(path) as im:
            a = np.asarray(im.convert('L'))
            if im.size != size or not np.isin(a, [0, 255]).all():
                return None
            return a > 0
    from playwright.sync_api import sync_playwright
    from design_tool_outdoor import serve, editor
    from photo_views import capture, capture_calibrated

    inventory = listing_inventory()
    unknown = set(args.only or ()) - {p['id'] for p in inventory}
    if unknown:
        raise ValueError(f'Unknown listing IDs in --only: {sorted(unknown)}')
    photos = [p for p in inventory if not args.only or p['id'] in args.only]
    solves = json.loads(args.cameras.read_text()) if args.cameras else {}
    if args.line_controls:
        from listing_line_cameras import solve_listing
        solves.update(solve_listing(ROOT, inventory,
                                    json.loads(args.line_controls.read_text()), only=args.only))
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory so stale pairs cannot be mistaken for verified output')
    manifest = {'model': args.glb.name, 'model_sha256': digest(args.glb), 'photos': [], 'unmatched': [], 'edge_checks': {}}
    manifest['camera_checks'] = {}
    manifest['unmatched_reasons'] = {}
    references = approved_exteriors() if args.approved_exteriors else {}
    manifest['reference_pairs'] = []
    pending = []
    for p in photos:
        row = solves.get(p['id'], {'status': 'UNVERIFIED', 'reason': 'No registered photo line/feature evidence'})
        manifest['camera_checks'][p['id']] = row
        with Image.open(ROOT/p['file']) as raw:
            calibration = matched_camera(p, row, raw.size)
        if calibration:
            pending.append((p, calibration, None))
            continue
        manifest['unmatched_reasons'][p['id']] = row.get('reason', 'Camera evidence did not pass export checks')
        if p['id'] in references:
            pending.append((p, None, references[p['id']]))
        else:
            manifest['unmatched'].append(p['id'])
    # Even the zero-success run produces evidence without opening the browser.
    def save_manifest():
        (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    if not pending:
        save_manifest()
        print(f"Verified comparisons: 0/{len(manifest['unmatched'])}")
        return int(args.gate)
    with sync_playwright() as pw, serve(ROOT/'app') as url:
        browser = pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        with editor(browser, url) as page:
            page.locator('#baked-file').set_input_files(args.glb)
            try:
                page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=30000)
            except Exception as exc:
                raise RuntimeError(page.locator('#status').text_content()) from exc
            overlays = args.out/'internal-overlays'
            overlays.mkdir(exist_ok=True)
            for p, calibration, reference in pending:
                num = listing_number(p['file'])
                with Image.open(ROOT/p['file']) as raw:
                    w, h = raw.size
                    source = raw.convert('RGB')
                page.set_viewport_size({'width':w,'height':h})
                page.evaluate('f=>qaFloor(f)', photo_floor(p))
                data = capture_calibrated(page, calibration) if calibration else capture(page, *reference)
                model = Image.open(BytesIO(data)).convert('RGB')
                if model.size != source.size:
                    raise RuntimeError(f'{p["id"]}: expected {source.size}, got {model.size}; do not stretch a camera image')
                page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=1000)
                photo_mask = source_mask(p, (w, h))
                encoded = page.evaluate('qaListingMask()')
                model_mask = None
                if encoded:
                    with Image.open(BytesIO(b64decode(encoded.split(',', 1)[1]))) as mask:
                        model_mask = np.asarray(mask.convert('L')) >= 128
                a = edge_map(model, model_mask if photo_mask is not None else None)
                b = edge_map(source, photo_mask)
                row = manifest['camera_checks'][p['id']]
                # Bad poses can still supply diagnostic landmarks but cannot certify anything.
                landmarks = rendered_landmarks(model, row.get('controls', []))
                score = assess(a, b, model_mask, photo_mask, landmarks)
                pixels = np.asarray(source).copy()
                pixels[a] = (0, 255, 235)
                overlay_path = overlays/f'{num:02d}-{p["id"]}.png'
                Image.fromarray(pixels).save(overlay_path)
                manifest['edge_checks'][p['id']] = {**score, 'passed': bool(calibration and score['passed']),
                    'pose_kind': 'calibrated' if calibration else 'reference',
                    'overlay': str(overlay_path.relative_to(args.out))}
                if calibration and not score['passed']:
                    manifest['unmatched_reasons'][p['id']] = 'Line-up failed: ' + ', '.join(
                        key for key, passed in score['checks'].items() if not passed)
                    manifest['unmatched'].append(p['id'])
                    continue
                quality = 'Verified angle' if calibration else 'Unverified reference angle'
                title = f'{num:02d} / {p["id"]}   {p["view"]}  ·  {quality}'
                pair = Image.new('RGB',(2*w+8,h+66),'#202422')
                draw = ImageDraw.Draw(pair)
                font = ImageFont.load_default(size=18)
                draw.text((12,7),title,font=font,fill='white')
                draw.text((12,37),'Real photo',font=font,fill='white')
                draw.text((w+20,37),'Our model',font=font,fill='white')
                pair.paste(source,(0,66))
                pair.paste(model,(w+8,66))
                destination = args.out if calibration else args.out/'reference-only'
                destination.mkdir(exist_ok=True)
                path = destination/f'{num:02d}-{p["id"]}.jpg'
                pair.save(path,quality=91)
                item = dict(id=p['id'], listing_number=num, view=p['view'], source_sha256=p['sha256'],
                            filename=str(path.relative_to(args.out)), camera_status=quality, pose=calibration or reference,
                            calibration=solves.get(p['id'], {}).get('status','not solved'))
                if calibration:
                    manifest['photos'].append(item)
                else:
                    manifest['reference_pairs'].append(item)
                    manifest['unmatched'].append(p['id'])
                print(path,flush=True)
        browser.close()
    expected = {p['id'] for p in photos}
    if ({p['id'] for p in manifest['photos']} | set(manifest['unmatched'])) != expected or len(manifest['photos']) + len(manifest['unmatched']) != len(expected):
        raise RuntimeError('Incomplete comparison run')
    (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(f"Independently verified cameras: {len(manifest['photos'])}/{len(expected)}")
    if references:
        print(f"Unverified reference angles rendered for diagnostics: {len(manifest['reference_pairs'])}/{len(references.keys() & expected)}")
    return int(args.gate and bool(manifest['unmatched']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--masks',type=Path,help='JSON index of independently annotated native photo masks')
    parser.add_argument('--cameras',type=Path,help='Optional legacy camera report (not used for line-controlled photos)')
    parser.add_argument('--line-controls',type=Path,default=ROOT/'pipeline/cameras/liveoak-lines.json')
    parser.add_argument('--approved-exteriors',action='store_true',help='Render reference poses for internal comparison; never count them as solved')
    parser.add_argument('--gate', action='store_true', help='Exit nonzero if any selected comparison is unverified')
    raise SystemExit(render(parser.parse_args()))
