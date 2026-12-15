"""Capture normal-color views from a cold copy of the existing local editor."""
import argparse
import functools
import json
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
    'roof-edge': ([2, 20, 19], [4, 22, 3], 42, 'both'),
    'story-edge': ([4, 10, 15], [5, 11.15, 1], 42, 'both'),
    'perimeter-base': ([16, .1, 10], [12, -.5, 0], 53, 'both'),
    'courtyard-close': ([46, 7, -36], [39, 6, -14], 39, 'both'),
    'parking-side': ([78, 5, -7], [95, 2, 2], 63, 'both'),
    'parking-rear': ([79, 5, -5], [95, 2, -16], 62, 'both'),
    'approach-close': ([60, 3.9, 10], [52, -.5, 1], 55, 'both'),
    'desk-close': ([-12, 15, -9], [0, 14, -9], 52, 'both'),
    'kitchen-closed': ([4, 5.5, -4], [25, 4, -8], 67, 'both'),
    'front-fence-close': ([-36, 4, 21], [-13, 1, 3], 42, 'both'),
})

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def run(app, output, views, geometry=False, photos=None):
    if photos is not None:
        from PIL import Image
        root = Path(__file__).resolve().parents[2]
        for entry in photos:
            with Image.open(root / entry['file']) as photo:
                entry['viewport'] = {'width':round(photo.width / photo.height * 720), 'height':720}
        cameras = {p['id']: (p['pose']['eye'], p['pose']['target'], p['pose']['fov'],
                             'cut' if p['type']=='interior' else 'both') for p in photos}
        viewports = {p['id']:p['viewport'] for p in photos}
    else:
        cameras, viewports = CAMERAS, {}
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
                    eye, target, fov, floor = cameras[view]
                    if view in viewports:
                        page.set_viewport_size(viewports[view])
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
                if geometry:
                    page.route('**/__critic/**', lambda r: r.fulfill(path=Path(__file__).resolve().parents[2] / 'app' / r.request.url.split('/__critic/',1)[1], content_type='text/javascript'))
                    reports = page.evaluate('''async()=>{
                        qaFloor('both');
                        const {run}=await import('/__critic/qa/critic_geometry.js');
                        const plan=(await import('/plan-data.js')).default;
                        const root=qaScene.getObjectByName('900 W Live Oak');
                        return run(root,plan,{overlaps:true});
                    }''')
                    for row in reports:
                        row['coverage'] = page.evaluate('''async ({bounds,views})=>{
                            if(!bounds) return {};
                            const T=await import('three'), out={};
                            for(const [key,[eye,target,fov]] of Object.entries(views)){
                                const c=new T.PerspectiveCamera(fov,1.5,.08,350);
                                c.position.set(...eye); c.lookAt(...target); c.updateMatrixWorld();
                                const pts=[];
                                for(const x of bounds.map(b=>b[0]))for(const y of bounds.map(b=>b[1]))for(const z of bounds.map(b=>b[2])){
                                    const p=new T.Vector3(x,y,z);
                                    if(p.clone().applyMatrix4(c.matrixWorldInverse).z<-.08)pts.push(p.project(c));
                                }
                                if(pts.length){
                                    const box=new T.Box3().setFromPoints(pts);
                                    out[key]=[50*(box.min.x+1)-5,50*(1-box.max.y)-5,50*(box.max.x+1)+5,50*(1-box.min.y)+5];
                                }
                            }
                            return out;
                        }''', {'bounds':row.get('bounds'),'views':{v:CAMERAS[v] for v in views if v!='exterior-1'}})
                    (output/'geometry.json').write_text(json.dumps(reports,indent=2)+'\n')
        server.shutdown()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--app', type=Path, default=Path('app'))
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--geometry', action='store_true')
    ap.add_argument('--photos', nargs='*', metavar='ID', help='Approximate indexed cameras; empty means all photos')
    ap.add_argument('views', nargs='*')
    a = ap.parse_args()
    if a.photos is not None:
        if a.views or a.geometry:
            ap.error('--photos is separate from replay cameras and geometry')
        index = json.loads((Path(__file__).resolve().parents[2]/'pipeline/photo_index.json').read_text())
        photos = [p for p in index if not a.photos or p['id'] in a.photos]
        if set(a.photos)-{p['id'] for p in photos}:
            ap.error('unknown photo ID')
        run(a.app.resolve(), a.output, [p['id'] for p in photos], photos=photos)
        return
    if set(a.views) - CAMERAS.keys():
        ap.error('unknown view name')
    run(a.app.resolve(), a.output, a.views or CAMERAS, geometry=a.geometry)

if __name__ == '__main__':
    main()
