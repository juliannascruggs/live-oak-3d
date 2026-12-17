"""Run: uv run --with playwright --with pillow python app/qa/design_tool.py."""
import functools
import json
import math
import os
import struct
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FIX = Path(__file__).with_name('design-fixtures')
OUT = ROOT / 'build/quick'
PRODUCT = 'https://catalog.example'

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def open_editor(browser, url, touch=False, *, height=None, record=None):
    viewport = {'width': 1180 if touch else 1440, 'height': height or (820 if touch else 960)}
    context = browser.new_context(viewport=viewport, has_touch=touch, accept_downloads=True,
                                  **({'record_video_dir': record, 'record_video_size': viewport} if record else {}))
    three = Path(os.environ.get('QA_THREE', ROOT / 'build/node_modules/three'))
    if three.is_dir():
        context.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda route: route.fulfill(
            path=three / route.request.url.split('@0.169.0/', 1)[1], content_type='text/javascript'))
    def product(route):
        path = FIX / route.request.url.rsplit('/', 1)[-1]
        route.fulfill(path=path, headers={'access-control-allow-origin': '*'},
                      content_type='image/png' if path.suffix=='.png' else 'text/html')
    context.route(PRODUCT+'/**', product)
    context.route('**/data/products/*.json', lambda r: r.fulfill(status=404))
    if 'gen=1' in url:
        mini = ROOT / 'pipeline/fixtures/mini'
        house = json.loads((mini/'house.json').read_text())
        house['name'] = 'Design test house'
        house['floors'] = house['floors'][:1]
        house['floors'][0]['rooms'][0]['name'] = 'kitchen'
        house['floors'][0]['rooms'].append({'id':'stair', 'name':'stair', **{k:house['floors'][0]['stairs'][0][k] for k in ('poly','src')}})
        context.route('**/data/house.json', lambda r: r.fulfill(json=house))
        for name in ('facades','site'):
            context.route(f'**/data/{name}.json', lambda r: r.fulfill(path=mini/r.request.url.rsplit('/',1)[-1]))
    page = context.new_page()
    page.set_default_timeout(9000)
    errors=[]
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('console', lambda event: print(event.text, flush=True) if event.type == 'error' and '404' not in event.text else None)
    page.goto(url)
    try:
        page.locator('[data-ready=true]').wait_for(timeout=20000)
    except Exception as exc:
        raise AssertionError((url, errors, page.locator('#startup').text_content(timeout=2000))) from exc
    assert not errors, errors
    return context, page, errors


def open_tab(page, name, action=None):
    button = page.locator(f'nav [data-tab="{name}"]')
    if action is None:
        action = lambda loc: loc.click()
    group = button.evaluate('e => e.closest(".tool-items")?.id')
    if group and not button.is_visible():
        if not page.locator('#tool-directory').is_visible():
            action(page.locator('#tool-toggle'))
        if not page.locator(f'#{group}').is_visible():
            action(page.locator(f'[aria-controls="{group}"]'))
    action(button)


def click(page, selector):
    page.locator(selector).click()


def tell(page, text, response):
    click(page, '[data-tab=ace]')
    page.locator('#ace-request').fill(text)
    click(page, '#ace-submit')
    if response:
        try:
            page.wait_for_function('s => document.querySelector("#ace-result").textContent.includes(s)', arg=response)
        except Exception as exc:
            raise AssertionError((text,page.locator('#ace-result').inner_text(),page.locator('#product-missing').is_visible())) from exc


def download(page, selector):
    try:
        with page.expect_download(timeout=60000 if selector=='#glb' else 12000) as event:
            click(page, selector)
    except Exception as exc:
        raise AssertionError((selector,page.locator('#status').inner_text())) from exc
    return event.value.suggested_filename, Path(event.value.path()).read_bytes()


def edit_placed(browser, url, touch):
    ctx, page, errors = open_editor(browser, url, touch)
    act = lambda selector: page.locator(selector).tap() if touch else click(page, selector)
    act('[data-tab=add]')
    page.locator('#object-type').select_option('furniture')
    act('#object-form button')
    old=page.evaluate('designView().objects.at(-1)')
    act('#ground')
    page.evaluate('o => qaEditView([o.x,8,o.z+0.5],[o.x,o.h/12,o.z])', old)
    page.locator('#object-list').select_option('')
    page.evaluate('scrollTo(0,0)')
    page.locator('#viewport canvas').scroll_into_view_if_needed()
    x,y=page.evaluate('o => qaProject(o.x,o.h/12,o.z)', old)
    (page.touchscreen.tap if touch else page.mouse.click)(x,y)
    assert page.locator('#object-list').input_value()==old['id']
    if touch:
        page.get_by_role('button', name='Move right').tap()
    else:
        page.keyboard.press('ArrowRight')
    delta=page.evaluate('qaDesign().directEdits.at(-1).delta')
    assert abs(math.hypot(*delta)-1)<1e-9, delta
    act('#rotate')
    assert page.evaluate('designView().objects.at(-1).turn')==1
    page.screenshot(path=OUT/f'design-tool-{"ipad" if touch else "desktop"}.png')
    act('#delete')
    assert not page.evaluate('designView().objects') and not errors
    assert page.evaluate('innerWidth === document.documentElement.scrollWidth')
    ctx.close()
    print(f'PASS D1 {"iPad 1180×820 touch" if touch else "desktop mouse"}', flush=True)


def editor_journey(browser, url):
    ctx,page,errors=open_editor(browser,url)
    stairs=page.evaluate('''() => {const o=qaScene.getObjectByName('Lower flight tread');return [o.material.color.getHex(),o.material.map?.uuid];}''')
    tell(page,'all floors in walnut','Applied Walnut')
    assert page.evaluate('qaDesign().finishes.floors.key')=='walnut'
    tell(page,'walls in the kitchen in terrazzo','Applied Terrazzo')
    assert page.evaluate("Object.entries(qaDesign().scoped).some(([k,v])=>k.startsWith('interior/room:')&&v.key==='terrazzo')")
    tell(page,'all floors except stairs in white oak','Applied White oak')
    assert page.evaluate('qaDesign().finishes.floors.key')=='white'
    tell(page,'Remove the desk in the primary bedroom','Removed Primary bedroom · desk')
    assert not page.evaluate("qaScene.getObjectByName('Desk top').visible")
    click(page,'#ace-undo')
    assert page.evaluate("qaScene.getObjectByName('Desk top').visible")
    assert not page.evaluate('qaDesign().directEdits')
    source=page.evaluate("qaAppliances().find(o=>o.kind==='range')")
    tell(page,f'entire flooring except the staircase in this material {PRODUCT}/tile.html','Applied')
    assert page.evaluate('designView().floorTexture')==[12,24]
    assert page.evaluate('''() => {const o=qaScene.getObjectByName('Lower flight tread');return [o.material.color.getHex(),o.material.map?.uuid];}''')==stairs
    click(page,'[data-tab=materials]');click(page,'#scale-check')
    assert '12 × 24 in' in page.locator('#scale-label').inner_text()
    click(page,'#measure-scale')
    assert page.locator('#measure-result').inner_text()=='2′ 0″'
    repeats=page.evaluate('''() => {const g=qaScene.getObjectByName('Floor slab').geometry;const p=g.attributes.position,uv=g.attributes.uv,n=g.attributes.normal;
      const j=Array.from({length:p.count},(_,i)=>i).find(i=>n.getY(i)>.9);const k=Array.from({length:p.count},(_,i)=>i).find(i=>n.getY(i)>.9&&Math.abs(p.getX(i)-p.getX(j))>1);
      return Math.abs((uv.getX(k)-uv.getX(j))/(p.getX(k)-p.getX(j)))*2;}''')
    assert abs(repeats-2)<1e-5
    print('PASS D3/D6 product page tile, measured 2 repeats per 2 ft, unchanged stair', flush=True)
    tell(page,'all my cabinets 24 in deep, navy','Updated')
    cabinets=page.evaluate('qaCabinets()')
    assert len(cabinets)>4
    assert all(abs(p['depth']-24)<.001 for c in cabinets for p in c['parts'] if p['role']=='body')
    assert all(v['color']=='#000080' for v in page.evaluate('Object.values(qaDesign().cabinets)'))
    assert 24 < next(p['depth'] for c in cabinets for p in c['parts'] if p['name']=='Back counter') < 29
    page.locator('#cabinet-run').select_option(cabinets[0]['id'])
    page.locator('#cabinet-depth').fill('21');page.locator('#cabinet-height').fill('45');page.locator('#cabinet-finish').select_option('oak')
    click(page,'#cabinet-form button')
    assert page.evaluate('id=>qaDesign().cabinets[id].h',cabinets[0]['id'])==45
    tell(page,f'new countertops in {PRODUCT}/tile.html','Applied')
    assert page.evaluate('qaDesign().finishes.counters.productUrl')==PRODUCT+'/tile.html'
    tell(page,f'I want this oven instead of the one I have {PRODUCT}/oven.html','Replaced')
    o=page.evaluate('designView().objects.at(-1)')
    assert [o[k] for k in ('w','d','h')]==[30,24,28]
    dimensions=page.evaluate('''id=>{const row=qaScene.getObjectByName('Design objects').children.find(m=>m.userData.objectId===id); const body=row.getObjectByName('Body'); return ['width','depth','height'].map(k=>body.geometry.parameters[k]*12);}''',o['id'])
    assert all(abs(actual-expected)<=.5 for actual,expected in zip(dimensions,(30,24,28))), dimensions
    assert math.hypot(o['x']-source['x'],o['z']-source['z'])<.001 and o['replaces']==source['id']
    assert not page.evaluate("qaAppliances().find(o=>o.kind==='range').visible")
    tell(page,f'floors on upper floor in {PRODUCT}/tile.html','Applied')
    tell(page,f'floors in kitchen in {PRODUCT}/tile.html','Applied')
    tell(page,f'walls in kitchen in {PRODUCT}/tile.html','Applied')
    scoped=page.evaluate('Object.keys(qaDesign().scoped)')
    assert 'floors/floor:1' in scoped and any(k.startswith('floors/room:0:') for k in scoped) and any(k.startswith('interior/room:0:') for k in scoped)
    assert page.evaluate('''() => {let n=0;qaScene.traverse(o=>n+=o.userData.finishFaces?.filter(f=>f.scope?.startsWith('room:0:')).length||0);return n;}''')>0
    print('PASS D2/D4/D5/D6 four commands, oven replacement, cabinet scopes, room walls and floors', flush=True)
    tell(page,f'new countertops in {PRODUCT}/no-size.html',None)
    page.locator('#product-missing').wait_for()
    page.locator('#product-dimensions [name=w]').fill('12');page.locator('#product-dimensions [name=l]').fill('24')
    click(page,'#product-missing button.primary');page.locator('#product-missing').wait_for(state='hidden')
    tell(page,f'new countertops in {PRODUCT}/no-size.html','Applied')
    tell(page,'Make the roof disappear into a cloud','Try naming one object')
    assert page.locator('#ace-request').input_value() and not page.evaluate('qaDesign().requests')
    click(page,'[data-tab=files]');_,backup=download(page,'#json');saved=json.loads(backup);saved.pop('history',None)
    page.reload();page.locator('[data-ready=true]').wait_for();assert page.evaluate('qaDesign()')==saved
    assert not errors, errors
    ctx.close()
    ctx2,page2,errors2=open_editor(browser,url)
    click(page2,'[data-tab=files]');page2.locator('#json-file').set_input_files({'name':'design.json','mimeType':'application/json','buffer':backup})
    page2.wait_for_function("document.querySelector('#status').textContent === 'Design loaded.'")
    assert page2.evaluate('qaDesign()')==saved
    _,glb=download(page2,'#glb');n=struct.unpack_from('<I',glb,12)[0];g=json.loads(glb[20:20+n]); nodes=g['nodes']
    assert any(n.get('scale')==[.3048]*3 for n in nodes)
    assert any(n.get('extras',{}).get('replaces')==source['id'] and n.get('extras',{}).get('productUrl')==PRODUCT+'/oven.html' for n in nodes)
    assert not any(n.get('name')=='Range' for n in nodes)
    assert any(m.get('extras',{}).get('productUrl')==PRODUCT+'/tile.html' for m in g['materials'])
    assert not errors and not errors2, (errors,errors2)
    print('PASS D12 local reload, unsupported request stays editable, clean-browser JSON import and GLB metadata', flush=True)
    ctx.close();ctx2.close()


def generated(browser,url):
    ctx,page,errors=open_editor(browser,url+'&gen=1')
    assert page.locator('h1').inner_text()!='900 W Live Oak'
    assert page.locator('#object-level option').count()==1
    tell(page,f'I want this oven {PRODUCT}/oven.html','Replaced')
    assert page.evaluate("qaAppliances().find(o=>o.kind==='range').visible") is False
    tell(page,f'floors in kitchen in {PRODUCT}/tile.html','Applied')
    assert page.evaluate("Object.keys(qaDesign().scoped).length") == 1
    assert page.evaluate("() => {let a=false;qaScene.traverse(m=>{if(m.userData.stair)a=!m.userData.designFinish});return a}")
    assert not errors
    ctx.close();print('PASS rule zero: separate single-floor pipeline fixture',flush=True)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=ROOT/'app')) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            url=f'http://127.0.0.1:{server.server_port}/index.html?qa'
            editor_journey(browser,url)
            for touch in (False,True):edit_placed(browser,url,touch)
            # A different house's generic data files are supplied only in this browser context.
            generated(browser,url)

if __name__=='__main__':main()
