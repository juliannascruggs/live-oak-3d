"""Compare cold editor snapshots: no mesh, transform, vertex or index changes."""
import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from design_tool_outdoor import serve
from design_tool import tell

ROOT = Path(__file__).resolve().parents[2]


def snapshot(app, smoke=False):
    with sync_playwright() as p, serve(app) as url:
        browser = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
        page = browser.new_page()
        three = ROOT/'build/node_modules/three'
        if three.is_dir():
            page.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r: r.fulfill(
                path=three/r.request.url.split('@0.169.0/', 1)[1], content_type='text/javascript'))
        page.goto(url, wait_until='domcontentloaded')
        page.wait_for_function('typeof qaExteriorView === "function"', timeout=35000)
        data = page.evaluate('''async()=>{
            const root=qaScene.getObjectByName('900 W Live Oak');
            root.updateMatrixWorld(true);
            const geo=[], finishes={};
            root.traverse(o=>{
              if(!o.isMesh)return;
              geo.push([o.name,o.visible,o.matrixWorld.elements.slice(),Array.from(o.geometry.attributes.position.array),
                        o.geometry.index ? Array.from(o.geometry.index.array) : null]);
              if(!o.visible)return;
              const path=[];for(let m=o;m&&m!==root;m=m.parent)path.unshift(m.name);
              for(const m of [].concat(o.material)) {
                (finishes[path.join('/')]??=[]).push(m.name);
              }
            });
            return {geo,finishes};
        }''')
        if smoke:
            floor = '''()=>{const m=qaScene.getObjectByName('Floor slab');
                       return [m.material.name,Array.from(m.geometry.attributes.uv.array)];}'''
            default = page.evaluate(floor)
            tell(page, 'all floors in walnut', 'Applied Walnut')
            assert page.evaluate(floor)[0] == 'Walnut'
            tell(page, 'all floors in white oak', 'Applied White oak')
            assert page.evaluate(floor) == default, 'Reset did not restore the photo finish and UV mapping'
        return hashlib.sha256(json.dumps(data['geo'], separators=(',', ':')).encode()).hexdigest(), data['finishes'], len(data['geo'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline', type=Path)
    p.add_argument('--candidate', type=Path, default=ROOT/'app')
    a = p.parse_args()
    before, _, count = snapshot(a.baseline.resolve())
    after, finishes, _ = snapshot(a.candidate.resolve(), smoke=True)
    assert before == after, (before, after)
    expectations = {
        'Tall pantry cabinet · Module 1': 'White painted cabinetry',
        'Diamond tile backsplash cooking wall': 'Diamond ceramic tile',
        'Island counter': 'White island stone',
        'Firebox surround jamb': 'Brushed firebox steel',
        '/entry · ': 'Clear entry leaf',
        'Ground bedroom bath/Vanity': 'Dark painted vanity',
        'Ground bedroom bath/Shower glass': 'Clear shower glass',
        'Rectangular concrete patio': 'Mottled courtyard concrete',
        'Slab control joint': 'Dark courtyard joints',
        'Upper floor/Floor slab': 'Upper floor · photo finishes',
        'Upper floor/Facade': 'Muted bedroom green',
        'Wood siding band below upper stucco': 'black wood',
    }
    missing = {key: material for key, material in expectations.items() if not any(
        key in path and material in names for path, names in finishes.items())}
    assert not missing, missing
    print(f'{count} unchanged meshes, transforms, vertices and indices; {len(expectations)} photo finishes wired')


if __name__ == '__main__':
    main()
