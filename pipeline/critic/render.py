"""Capture normal-color views from a cold copy of the existing local editor."""
import argparse
import functools
import os
from pathlib import Path
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app/qa'))
from photo_views import VIEWS, capture

CAMERAS = {f'exterior-{i}': (*v[1:], 'both') for i, v in enumerate(VIEWS, 1)}
CAMERAS.update({
    'arrival': ([95, 4.7, 13], [76, 4.5, -1], 56, 'both'),
    'courtyard': ([42, 6, -43], [32, 6, -12], 63, 'both'),
    'stair-side': ([46, 7, -36], [39, 6, -14], 39, 'both'),
    'stair-interior': ([41, 7.65, -9.4], [38.3, 6.6, -14.15], 72, 'both'),
    'entry': ([36, 5.5, -1], [43, 4, -5], 75, 'cut'),
    'kitchen': ([4, 5.5, -4], [25, 4, -8], 67, 'cut'),
    'primary': ([5, 17.6, -10], [0, 15.3, 0], 75, 'cut'),
    'primary-side': ([-19, 16, 15], [0, 14, 6.5], 58, 'both'),
    'living': ([5, 5.5, -16], [9, 4, -1], 75, 'cut'),
    'bath': ([12.4, 17.1, -11.2], [10.4, 14, -13.1], 75, 'cut'),
    'upstairs-hall': ([49, 17.3, 2], [46, 15.7, 0], 73, 'cut'),
    'ground-overhead': ([41, 65, -8.9], [41, 0, -9], 75, 'ground'),
    'upper-overhead': ([41, 76, -8.9], [41, 12, -9], 75, 'cut'),
})

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def run(app, output, views):
    output.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=app)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            with p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=[
                '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']) as browser:
                page = browser.new_page(viewport={'width': 1200, 'height': 800})
                three = Path(__file__).resolve().parents[2] / 'build/node_modules/three'
                if three.is_dir():
                    page.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r: r.fulfill(
                        path=three / r.request.url.split('@0.169.0/',1)[1], content_type='text/javascript'))
                # Some archived builds take longer than the editor's usual startup.
                page.set_default_timeout(100000)
                page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa', wait_until='domcontentloaded')
                page.wait_for_function('typeof qaExteriorView === "function" && !!document.querySelector("#viewport canvas")')
                page.wait_for_timeout(700)
                for view in views:
                    eye, target, fov, floor = CAMERAS[view]
                    page.evaluate('f=>window.qaFloor?.(f)', floor)
                    if view.endswith('-overhead'):
                        page.evaluate('''async level=>{
                            qaScene.getObjectByName('Inspection outline')?.removeFromParent();
                            const p=(await import('/plan-data.js')).default;
                            const T=await import('three');
                            const points=p.floors[level].outline.map(([x,z])=>new T.Vector3(x, level ? 22 : 10.2,-z));
                            const line=new T.LineLoop(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:0x00bbb5,depthTest:false}));
                            line.name='Inspection outline'; line.renderOrder=9999; qaScene.add(line);
                        }''', int(view.startswith('upper')))
                    data = capture(page, eye, target, fov)
                    if view.endswith('-overhead'):
                        page.evaluate("qaScene.getObjectByName('Inspection outline')?.removeFromParent()")
                    path = output / f'{view}.png'
                    path.write_bytes(data)
                    print(path, flush=True)
        server.shutdown()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--app', type=Path, default=Path('app'))
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('views', nargs='*')
    a = ap.parse_args()
    if set(a.views) - CAMERAS.keys():
        ap.error('unknown view name')
    run(a.app.resolve(), a.output, a.views or CAMERAS)

if __name__ == '__main__':
    main()
