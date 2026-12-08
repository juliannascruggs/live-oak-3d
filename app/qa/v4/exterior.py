"""Render the live WebGL model beside the four v4 site photographs."""
import argparse
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
APP = OUT.parents[1]
VIEWS = [
    (4, [58, 4.3, 70], [57, 6.5, -1], 34),
    (6, [87, 4.1, 47], [45, 8.4, -.5], 40),
    (3, [24, 4.4, 58], [26, 8.4, 0], 35),
    (1, [-60, 4.2, 38], [10, 7.5, -6], 37),
]

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=OUT)
parser.add_argument('--photos', type=int, nargs='+', default=[1, 2, 3, 4])
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)

with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=APP)) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 1440, 'height': 960})
        page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
        page.locator('[data-ready="true"]').wait_for()
        for n, (img, eye, target, fov) in enumerate(VIEWS, 1):
            if n not in args.photos:
                continue
            page.evaluate('''([eye,target,fov]) => {
                document.querySelector('#viewport').style.cssText='position:fixed;inset:0;width:100vw;height:100vh;z-index:10000';
                qaExteriorView(eye,target,fov);
            }''', [eye, target, fov])
            page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            data = page.locator('#viewport canvas').screenshot()
            images = [Image.open(APP.parent / 'photos/site' / f'site_img{img}.jpg'), Image.open(BytesIO(data))]
            panels = [im.convert('RGB').resize((round(im.width * 620 / im.height), 620), Image.Resampling.LANCZOS) for im in images]
            pair = Image.new('RGB', (sum(im.width for im in panels)+8, 650), '#232323')
            draw = ImageDraw.Draw(pair)
            draw.text((12, 9), f'OWNER PHOTO {n}', fill='white')
            draw.text((panels[0].width+20, 9), 'LIVE MODEL', fill='white')
            pair.paste(panels[0], (0, 30))
            pair.paste(panels[1], (panels[0].width+8, 30))
            path = args.output / f'photo-{n}-side-by-side.jpg'
            pair.save(path, quality=92)
            print(path, flush=True)
        browser.close()
