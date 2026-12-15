"""Render a private generated scene and verify a persisted edit and GLB export."""
import json
import math
from pathlib import Path
import sys
from playwright.sync_api import expect, sync_playwright
from design_tool import download
from photo_views import capture
from scene_selector import APP, routes, serve


def main(out):
    parts=['house','facades','site']
    house=json.loads((out/'house.json').read_text())
    assert len(house['floors'])==2
    x=sum(p[0] for p in house['floors'][0]['outline'])/len(house['floors'][0]['outline'])
    z=-sum(p[1] for p in house['floors'][0]['outline'])/len(house['floors'][0]['outline'])
    with sync_playwright() as api, serve(APP) as url:
        browser=api.chromium.launch(channel='chromium',args=['--enable-unsafe-swiftshader'])
        ctx=browser.new_context(viewport={'width':1100,'height':780}); routes(ctx)
        for name in parts:
            ctx.route(f'**/data/{name}.json',lambda req,*,name=name:req.fulfill(path=out/f'{name}.json'))
        page=ctx.new_page(); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url.split('?')[0]+'?gen=1&qa')
        expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=90000)
        expect(page.locator('h1')).to_contain_text('Pasadena')
        page.locator('#both').click()
        assert page.evaluate("[0,1].every(i=>qaScene.getObjectByName('floor'+i).children.some(m=>m.userData.kind==='wall')) && qaScene.getObjectByName('LiDAR terrain').geometry.index.count>0")
        (out/'pasadena-preview.png').write_bytes(capture(page,[x+37,72,z-86],[x,4,z],46))
        page.locator('#viewport').evaluate("el=>el.removeAttribute('style')")
        page.locator('[data-tab=add]').click()
        page.locator('#object-type').select_option('furniture')
        page.locator('#object-form button').click()
        obj=page.evaluate('designView().objects.at(-1)'); assert obj['id']
        page.locator('[data-tab=files]').click()
        page.locator('#save').click()
        page.reload();expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=90000)
        page.locator('[data-tab=files]').click();page.locator('#load').click()
        assert page.evaluate('id=>designView().objects.some(o=>o.id===id)',obj['id'])
        page.evaluate('localStorage.clear()');page.reload()
        expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=90000)
        assert not page.evaluate('designView().objects.length')
        page.locator('#both').click()
        page.locator('[data-tab=files]').click()
        _,glb=download(page,'#glb');assert glb[:4]==b'glTF' and len(glb)>10000
        (out/'1703-pasadena-permit-preview.glb').write_bytes(glb)
        assert not errors, errors
        print(f'PASS two floors and LiDAR mesh, persisted edit, clean GLB ({len(glb):,} bytes)',flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
