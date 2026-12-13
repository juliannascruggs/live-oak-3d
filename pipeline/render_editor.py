#!/usr/bin/env python3
"""Screenshot app/index.html?gen=1: roof-hidden top views per floor and two exteriors."""
import functools, json, os, sys, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
house = json.loads((ROOT / 'app/data/house.json').read_text())
fl = house['floors']
xs = [p[0] for f in fl for p in f['outline']]; ys = [p[1] for f in fl for p in f['outline']]
cx, cy = (min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2  # world z = -plan y
span = max(max(xs) - min(xs), max(ys) - min(ys))

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_): pass

with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=ROOT / 'app')) as srv:
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),
                                  args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page = b.new_page(viewport={'width': 1440, 'height': 960})
            errors = []
            page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.set_default_timeout(30000)
            page.goto(f'http://127.0.0.1:{srv.server_port}/index.html?gen=1&qa')
            page.locator('[data-ready="true"]').wait_for()
            assert page.title() != 'Generated model unavailable', errors
            canvas = page.locator('#viewport canvas')
            def shoot(name, eye, target, fov, up=None):
                page.evaluate('([e,t,f,u]) => { qaExteriorView(e,t,f); }', [eye, target, fov, up])
                canvas.screenshot(path=out / f'{name}.png', animations='disabled')
            def top(name, fid, z):
                page.get_by_role('button', name='Ground floor' if fid == 0 else 'Cut upper', exact=False).first.click() if False else page.locator('#ground' if fid == 0 else '#cut').click()
                h = span * 1.1 / 0.7 + z
                page.evaluate('''([e,t]) => { qaExteriorView(e,t,35); }''', [[cx, h, cy + .001], [cx, z, cy]])
                canvas.screenshot(path=out / f'floor-{fid}.png', animations='disabled')
            top('floor-0', 0, 0)
            top('floor-1', 1, fl[1]['z'] if len(fl) > 1 else 0)
            page.locator('#both').click()
            d = span * 1.6
            shoot('exterior-front', [cx - d * .5, 18, cy + d], [cx, 8, cy], 40)
            shoot('exterior-rear', [cx + d * .6, 22, cy - d], [cx, 8, cy], 40)
            b.close()
        if errors:
            print('console errors:', errors[:5]); sys.exit(1)
    finally:
        srv.shutdown()
