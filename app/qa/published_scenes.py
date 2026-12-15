"""Test the encrypted release as served, with no app/ data or scene service.

Run: uv run --with playwright python app/qa/published_scenes.py [site/index.html]
"""
import argparse
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SCENES = {
    '900-w-live-oak-st': '900 W Live Oak St',
    '4513-hank-ave': '4513 Hank Ave',
    '4700-banister-ln': '4700 Banister Ln',
    '803-herndon-ln': '803 Herndon Ln',
}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def unlock(page, password):
    page.locator('#password').fill(password)
    page.locator('#login button:not([disabled])').click()


def test_page(html, screenshots):
    secret = subprocess.run([
        str(Path.home()/'.hermes/bin/op-cli'), 'item', 'get',
        'kktnubehmvicov7zefnndug2n4', '--vault', 'Ace', '--fields', 'password', '--reveal',
    ], capture_output=True, text=True, timeout=120)
    if secret.returncode or not secret.stdout.strip():
        raise RuntimeError('Could not resolve the shared dashboard password')
    password = secret.stdout.strip()
    with TemporaryDirectory() as served, ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(QuietHandler, directory=served)
    ) as server, sync_playwright() as p:
        copy = Path(served)/'index.html'
        shutil.copyfile(html, copy)
        print(f'{html.name}: {copy.stat().st_size:,} bytes; SHA256 {sha256(copy.read_bytes()).hexdigest()}', flush=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f'http://127.0.0.1:{server.server_port}/'
        failed = []
        try:
            browser = p.chromium.launch(channel='chromium', args=[
                '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
            ])
            for slug, name in SCENES.items():
                # No saved scene data, cookies, or password state from any prior run.
                context = browser.new_context(viewport={'width': 1280, 'height': 900})
                page = context.new_page()
                errors, bad, scene_requests = [], [], []

                def response(r):
                    path = urlsplit(r.url).path
                    if r.url.startswith(url) and r.status >= 400 and path != '/favicon.ico':
                        bad.append((r.status, path))
                    if '/data/scenes/' in path or '/api/scene' in path:
                        scene_requests.append(path)

                page.on('response', response)
                page.on('pageerror', lambda error: errors.append(type(error).__name__))
                # Optional product/texture requests are not part of opening a model.
                page.on('console', lambda msg: errors.append('model load error')
                        if msg.type == 'error' and msg.text.startswith('Generated model failed') else None)
                try:
                    page.goto(url)
                    if slug == next(iter(SCENES)):
                        unlock(page, 'deliberately-invalid-password')
                        expect(page.locator('#error')).to_contain_text('did not work')
                    unlock(page, password)
                    expect(page.locator('#scene-list a')).to_have_count(len(SCENES))
                    page.get_by_role('link', name=f'{name}, Austin, TX', exact=True).click()
                    # Scene links navigate; the existing lock asks again on the new page.
                    if page.locator('#login').count():
                        unlock(page, password)
                    page.wait_for_function('document.body.dataset.ready === "true" || '
                                           'document.querySelector("#scene-status")?.textContent.includes("model is unavailable")',
                                           timeout=60000)
                    assert page.locator('body').get_attribute('data-ready') == 'true', page.locator('#scene-status').inner_text()
                    heading = {'900-w-live-oak-st': '900 W Live Oak',
                               '803-herndon-ln': '803 Herndon Lane'}.get(slug, name)
                    expect(page.locator('h1')).to_contain_text(heading)
                    expect(page.locator('#viewport canvas[aria-label^="3D model"]')).to_be_visible()
                    assert not (bad or errors or scene_requests), 'Unexpected browser errors or scene requests'
                    if screenshots:
                        page.screenshot(path=screenshots/f'package-scene-{slug}.png', timeout=30000)
                    print(f'PASS {name}: editor ready, 3D canvas visible, no scene requests/404s or JS errors', flush=True)
                except Exception as exc:
                    failed.append(slug)
                    # Do not print Playwright exception traces: a fill trace may contain the secret.
                    status = page.locator('#scene-status').text_content(timeout=1000) if page.locator('#scene-status').count() else ''
                    detail = str(exc).replace(password, '[redacted]').splitlines()[:6] if isinstance(exc, AssertionError) else []
                    print(f'FAIL {name}: {type(exc).__name__}; {status}; {detail}; HTTP {bad}; browser errors {errors}; scene requests {scene_requests}', flush=True)
                finally:
                    context.close()
            browser.close()
        finally:
            server.shutdown()
            thread.join()
        if failed:
            raise SystemExit(f'Failed scenes: {", ".join(failed)}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path, nargs='?', default=ROOT/'site/index.html')
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    test_page(args.html, args.screenshots)
