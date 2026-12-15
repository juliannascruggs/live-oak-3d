"""Browser acceptance for D7–D9, D11, and the owner-approved exterior."""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
import struct
import subprocess
from tarfile import open as open_tar
from tempfile import TemporaryDirectory
import threading
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

APP = Path(__file__).resolve().parents[1]
BASELINE = APP / 'qa/baselines/owner-approved-2026-12-13'


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@contextmanager
def serve(directory):
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=directory)) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/index.html?qa'
        finally:
            server.shutdown()
            worker.join()


@contextmanager
def editor(browser, url):
    context = browser.new_context(viewport={'width': 1440, 'height': 960}, accept_downloads=True)
    try:
        three = Path(os.getenv('QA_THREE', APP.parent / 'build/node_modules/three'))
        if three.is_dir():
            context.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r: r.fulfill(
                path=three / r.request.url.split('@0.169.0/', 1)[1], content_type='text/javascript'))
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url)
        try:
            page.locator('[data-ready="true"]').wait_for(timeout=120000)
        except Exception as exc:
            raise RuntimeError(f'Editor did not start at {url}: {errors}; {page.locator("#startup").text_content()}') from exc
        yield page
        assert not errors, errors
    finally:
        context.close()


def renders(page, views, capture_view):
    return [Image.open(BytesIO(capture_view(page, *view[1:]))).convert('RGB') for view in views]


def exterior(browser, page, out=None):
    # The approval commit records the exact source revision shown on the boards.
    # Render it with the same browser, rather than comparing against local-only JPEGs.
    ref = BASELINE.joinpath('COMMIT').read_text().strip()
    archive = subprocess.check_output(['git', 'archive', '--format=tar', ref, 'app'], cwd=APP.parent)
    with TemporaryDirectory() as tree:
        with open_tar(fileobj=BytesIO(archive)) as tar:
            tar.extractall(tree, filter='data')
        baseline_app = Path(tree) / 'app'
        reference = run_path(str(baseline_app / 'qa/photo_views.py'))
        views, capture_view = reference['VIEWS'], reference['capture']
        assert len(views) == 4, 'Expected the four approved exterior views'
        with serve(baseline_app) as url, editor(browser, url) as approved_page:
            approved = renders(approved_page, views, capture_view)
    realistic = page.locator('#realistic')
    if realistic.count():
        assert realistic.get_attribute('aria-pressed') == 'false', 'Realistic view must be off by default'
    failed = []
    for i, (expected, actual) in enumerate(zip(approved, renders(page, views, capture_view)), 1):
        if out:
            actual.save(out / f'default-exterior-{i}.png')
        if expected.size != actual.size:
            failed.append(f'{i} (size {expected.size} → {actual.size})')
            continue
        diff = ImageChops.difference(expected, actual)
        if bounds := diff.getbbox():
            count = sum(pixel != (0, 0, 0) for pixel in diff.crop(bounds).getdata())
            failed.append(f'{i} ({count} changed pixels within {bounds})')
            if out:
                expected.save(out / f'approved-exterior-{i}.png')
                diff.save(out / f'exterior-diff-{i}.png')
                x, y, right, bottom = bounds
                crop = (max(0, x-18), max(0, y-18), min(actual.width, right+18), min(actual.height, bottom+18))
                a, b = expected.crop(crop), actual.crop(crop)
                board = Image.new('RGB', (a.width*2+8, a.height+22), '#272727')
                draw = ImageDraw.Draw(board)
                for offset, image, title in ((0, a, 'Approved'), (a.width+8, b, 'Current')):
                    board.paste(image, (offset, 22))
                    draw.text((offset+4, 4), title, fill='white')
                board.save(out / f'exterior-diff-{i}.jpg', quality=98)
    assert not failed, f'Exterior no longer matches the approved render ({ref}); views: {", ".join(failed)}'
    print(f'PASS exterior lock: 4 pixel-identical default views against {ref}', flush=True)


def outdoor(page, out):
    click = lambda label: page.get_by_role('button', name=label, exact=True).click(timeout=30000)
    click('Roof deck')
    click('Add flat deck')
    state = page.evaluate('designView()')
    assert len(state['deckCornersY']) > 4, 'The deck must follow the roof outline, not a fixed rectangle'
    assert max(state['deckCornersY']) - min(state['deckCornersY']) < 1e-6
    limits = page.evaluate('''async () => {
      const T = await import('three');
      const shell = qaScene.getObjectByName('Sloped roof and parapet');
      const platform = qaScene.getObjectByName('Deck platform');
      return [new T.Box3().setFromObject(shell,true).max.y, new T.Box3().setFromObject(platform,true).min.y];
    }''')
    assert limits[1] > limits[0], limits
    click('Exterior stair')
    click('Outdoor kitchen')
    click('Hot tub')
    click('Lounge chair')
    assert 'engineer' in page.locator('#selection-hint').inner_text().lower() or 'engineer' in page.locator('#status').inner_text().lower() or page.get_by_text('Needs an engineer to check', exact=False).first.is_visible()
    if out:
        page.screenshot(path=out / 'deck-staged.png')
    click('Yard')
    click('Add a plant')
    plant = page.locator('#tree-distance').inner_text()
    assert 'from' in plant and 'ft' in plant, plant
    click('Add fence run')
    fence = page.locator('#tree-distance').inner_text()
    click('Rotate 90°')
    assert fence != page.locator('#tree-distance').inner_text(), 'Fence clearance did not update on rotation'
    if out:
        page.screenshot(path=out / 'yard-tree-clearance.png')
    click('Realistic view')
    assert page.locator('#realistic').get_attribute('aria-pressed') == 'true'
    assert page.evaluate('qaScene.background.isTexture && qaScene.environment.isTexture')
    assert page.evaluate("!!qaScene.getObjectByName('Dark-clad neighboring house') && !!qaScene.getObjectByName('Bouldin Avenue')")
    if out:
        page.screenshot(path=out / 'realistic-surroundings.png')
    click('Realistic view')
    assert page.evaluate('qaScene.background.isColor')
    click('Files')
    click('Ground only')
    with page.expect_download(timeout=60000) as download:
        click('Download Unreal package (.zip)')
    with ZipFile(download.value.path()) as z:
        assert z.testzip() is None and {'design.glb', 'build_level.py', 'README.md'} <= set(z.namelist())
        raw = z.read('design.glb')
        script = z.read('build_level.py').decode()
        compile(script, 'build_level.py', 'exec')
    magic, version, size, length, tag = struct.unpack_from('<4sIII4s', raw)
    assert (magic, version, size, tag) == (b'glTF', 2, len(raw), b'JSON')
    glb = json.loads(raw[20:20+length])
    root = next(n for n in glb['nodes'] if n.get('extras', {}).get('exportUnits') == 'meters')
    scale = root.get('scale') or root['matrix'][::5][:3]
    assert all(abs(k - .3048) < 1e-6 for k in scale) and all(m.get('name') for m in glb['materials'])
    names = {n.get('name') for n in glb['nodes']}
    assert {'Roof deck', 'Hot tub', 'Drainage roof', 'Fence run'} <= names
    print('PASS D7–D9 and D11 desktop browser journey', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--exterior-only', action='store_true')
    mode.add_argument('--outdoor-only', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p, serve(APP) as url:
        browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        if not args.outdoor_only:
            with editor(browser, url) as page:
                exterior(browser, page, args.output)
        if not args.exterior_only:
            with editor(browser, url) as page:
                outdoor(page, args.output)
        browser.close()


if __name__ == '__main__':
    main()
