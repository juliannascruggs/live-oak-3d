"""Cold editor integration: same mesh fingerprint, finish readback, edit/reset."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
from design_tool_outdoor import serve

ROOT=Path(__file__).resolve().parents[2]
SCENES=('900-w-live-oak-st','4513-hank-ave','4700-banister-ln','803-herndon-ln')


def snapshot(page):
    page.locator('[data-ready=true]').wait_for(timeout=45000)
    rows, materials=page.evaluate('''()=>{
      const root=qaScene.children.find(o=>o.userData.sourceUnits==='feet');
      root.updateMatrixWorld(true);
      const geo=[], materials={};
      root.traverse(o=>{
        if(!o.isMesh)return;
        geo.push([o.name,o.visible,o.matrixWorld.elements.slice(),Array.from(o.geometry.attributes.position.array),
                 o.geometry.index?Array.from(o.geometry.index.array):null]);
        for(const mat of new Set([].concat(o.material)))if(mat.userData.photoFinish){
          const k=mat.userData.photoFinish;(materials[k]??=[]).push('#'+mat.color.getHexString());
        }
      });return [geo,materials];
    }''')
    return dict(meshes=len(rows),digest=sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest(),
                finishes={k:sorted(set(v)) for k,v in materials.items()})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path)
    args=parser.parse_args()
    with serve(ROOT/'app') as url, serve(args.baseline) as hand, sync_playwright() as p:
        with p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-angle=swiftshader','--enable-unsafe-swiftshader']) as browser:
            ctx=browser.new_context(); three=ROOT/'build/node_modules/three'
            ctx.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**',lambda r:r.fulfill(path=three/r.request.url.split('@0.169.0/',1)[1],content_type='text/javascript'))
            page=ctx.new_page(); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            for slug in SCENES:
                page.goto((hand if slug==SCENES[0] else url)+'&scene='+slug+'&photo-finishes=off',wait_until='domcontentloaded')
                before=snapshot(page)
                page.goto(url+'&scene='+slug,wait_until='domcontentloaded')
                after=snapshot(page)
                expected=json.loads((ROOT/'app/data/scenes'/slug/'finishes.json').read_text())['finishes']
                assert before['digest']==after['digest'],(slug,before,after)
                assert after['finishes']=={k:[v['color']] for k,v in expected.items()},(slug,after)
                if slug==SCENES[0]:
                    material="()=>qaScene.getObjectByName('Kitchen · Tall pantry cabinet · Module 1').material.name"
                    first=page.evaluate(material)
                    assert first.startswith('Photo finish')
                    page.locator('#surface').select_option('cabinets')
                    for key, name in [('walnut','Walnut'),('white',first)]:
                        page.locator('#finish').select_option(key)
                        page.locator('#material-form button').click()
                        assert page.evaluate(material)==name
                    assert page.evaluate(material)==first, page.evaluate(material)
                assert not errors,errors
                print(slug,json.dumps(after),flush=True)


if __name__=='__main__': main()
