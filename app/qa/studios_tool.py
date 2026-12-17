"""Cabinet studio (C1-C8) + Wall finishes studio (W1-W5) real-input journey.
uv run --with playwright --with pillow python app/qa/studios_tool.py"""
import zipfile, io
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP

OUT = APP.parent / 'build/quick'

def cs(page): return page.evaluate('qaCabStudio()')

def drag(page, a, b, steps=12):
    page.mouse.move(*a); page.mouse.down(); page.mouse.move((a[0]+b[0])/2, (a[1]+b[1])/2, steps=steps); page.mouse.move(*b, steps=steps); page.mouse.up()

def floor_pair(page, span=.22):
    return page.evaluate('''span=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      for(let fy=.5;fy<=.85;fy+=.03)for(let fx=.25;fx<=.6;fx+=.03){const x=c.x+c.width*fx,y=c.y+c.height*fy,ok=(X,Y)=>{const h=qaHit(X,Y);return h&&h.normal[1]>.9&&h.name==='Floor slab'};
        if(ok(x,y)&&ok(x+c.width*span,y))return [x,y,x+c.width*span,y];}return null;}''', span)

def cabinets(page, shots=True):
    page.locator('#ground').click()
    page.locator('[data-tab=cabinets]').click()
    page.wait_for_function('window.qaCabStudio && document.querySelector("#cs-line option")', timeout=30000)
    page.evaluate('qaEditView([10,25,5],[18,0,-15])'); page.wait_for_timeout(300)
    # C1: draw a section with a real drag on the floor.
    page.locator('#cs-draw').click()
    f = floor_pair(page); assert f, 'no floor in view'
    drag(page, (f[0], f[1]), (f[2], f[3])); page.wait_for_timeout(400)
    s = cs(page); assert len(s['sections']) == 1, s; sec = s['sections'][0]
    print('C1 section length in', sec['len'], 'ceiling in', sec['ceil'], 'rows', list(sec['rowsOut']))
    assert sec['len'] >= 30
    # C2: every box/front is a real catalog row, and the row fits the length.
    for k, r in sec['rowsOut'].items():
        print(f'C2 {k}: widths {r["widths"]} cfgs {r["cfgs"]} accs {r["accs"]} filler {r["filler"]}')
        assert not r['none'] and r['widths'], (k, r)
        assert 0 <= r['filler'] < 3.01, (k, r['filler'])
    b = sec['bom']; print('C2 bom total', b['total'], 'unpriced', b['unpriced'], 'warn', b['warn'])
    assert all(sku and usd for sku, usd in b['boxes']), b['boxes']
    assert all(usd for _, usd in b['fronts']), b['fronts']
    assert not b['warn'], b['warn']
    # C3: valet trash defaults on and is a real Rev-A-Shelf SKU.
    assert 'trash' in sec['rowsOut']['base']['accs']
    if shots: page.screenshot(path=OUT / 'cabinets-1-filled.png')
    # C4: natural language changes the design.
    page.fill('#cs-text', 'make it floor to ceiling pantry slab cabinets'); page.locator('#cs-ask button').click(); page.wait_for_timeout(400)
    sec = cs(page)['sections'][0]; print('C4 after words:', sec['height'], sec['line'], list(sec['rowsOut']))
    assert sec['height'] == 'ceiling' and 'slab' in sec['line'] or 'veddinge' in sec['line'], sec['line']
    assert 'tall' in sec['rowsOut'] and 'ttop' in sec['rowsOut'], sec['rowsOut'].keys()
    page.fill('#cs-text', '2 rows of shaker with drawers, counter height, extra deep, valet trash'); page.locator('#cs-ask button').click(); page.wait_for_timeout(400)
    sec = cs(page)['sections'][0]; print('C4 after words 2:', sec['height'], sec['depth'], sec['rows'], sec['line'], sec['rowsOut']['base']['cfgs'])
    assert sec['height'] == 'counter' and sec['depth'] == 'deep' and sec['rows'] == 2 and 'enkoping' in sec['line']
    assert any(c.startswith('d') for c in sec['rowsOut']['base']['cfgs'])
    # C5: tap a box with the mouse, change its width/front; tweak persists.
    xy = page.evaluate('p=>qaProject(...p)', page.evaluate('qaCabBox(0,"base",1)'))
    page.mouse.click(*xy); page.wait_for_timeout(300)
    p = cs(page)['picked']; print('C5 picked', p); assert p and p['row'] == 'base', p
    opts = page.eval_on_selector_all('#cs-mod-cfg option:not([disabled])', 'o=>o.map(x=>x.value)'); print('C5 front choices', opts)
    page.select_option('#cs-mod-cfg', 'd4' if 'd4' in opts else opts[-1]); page.wait_for_timeout(200)
    sec = cs(page)['sections'][0]; assert sec['rowsOut']['base']['cfgs'][p['mi']] in ('d4', opts[-1])
    page.reload(); page.wait_for_function('window.qaCabStudio && window.qaCabStudio().sections.length', timeout=120000)
    sec2 = cs(page)['sections'][0]; print('C5 after reload cfgs', sec2['rowsOut']['base']['cfgs']); assert sec2['rowsOut']['base']['cfgs'] == sec['rowsOut']['base']['cfgs']
    page.locator('[data-tab=cabinets]').click(); page.wait_for_timeout(300)
    page.locator('#cs-list button').first.click(); page.wait_for_timeout(400)
    # C6: premium + custom-colour lines.
    page.select_option('#cs-line', 'semihandmade-white-supermatte-shaker'); page.wait_for_timeout(300)
    b = cs(page)['sections'][0]['bom']; print('C6 semihandmade total', b['total'], 'warn', b['warn']); assert b['total'] > 0 and not b['warn']
    page.fill('#cs-text', 'navy shaker'); page.locator('#cs-ask button').click(); page.wait_for_timeout(300)
    sec = cs(page)['sections'][0]; print('C6 navy ->', sec['line']); assert sec['line'] == 'custom-shaker'
    page.select_option('#cs-line', 'ikea-enkoping-white-wood-effect'); page.wait_for_timeout(300)
    if shots: page.screenshot(path=OUT / 'cabinets-2-edited.png')
    # C7: make the plan.
    with page.expect_download() as d: page.locator('#cs-plan').click()
    z = zipfile.ZipFile(io.BytesIO(open(d.value.path(), 'rb').read())); names = z.namelist(); print('C7 plan files', names)
    html = z.read('cabinet-plan.html').decode(); csv = z.read('cabinet-shopping-list.csv').decode()
    assert 'ikea.com' in html and 'Rev-A-Shelf' in html and csv.count('\n') > 10, csv[:400]
    print('C7 plan', cs(page)['lastPlan'])

def wall(page, shots=True):
    page.locator('[data-tab=materials]').click(); page.wait_for_timeout(200)
    page.wait_for_function('window.qaWall', timeout=30000)
    page.evaluate('qaEditView([14,5.5,-6],[30,5,-6])'); page.wait_for_timeout(400)
    pt = page.evaluate('''()=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      for(let fy=.3;fy<=.8;fy+=.02)for(let fx=.25;fx<=.75;fx+=.02){const x=c.x+c.width*fx,y=c.y+c.height*fy,h=qaHit(x,y);
        if(h&&Math.abs(h.normal[1])<.1&&h.name==='Partition 4C'){const k=qaHit(x+6,y+6);if(k&&k.name===h.name)return [x,y,h.name];}}return null;}''')
    assert pt, 'no wall in view'; print('W1 wall', pt[2])
    page.mouse.dblclick(pt[0], pt[1]); page.locator('#wall-finishes-open').click(); page.wait_for_timeout(400)
    assert page.locator('#wf-chat').is_visible(), 'chat did not open'
    q = page.evaluate('qaWall()'); print('W1 selected', q['faces']); assert q['faces'] and q['faces'][0]['area'] > 5
    page.fill('#wf-text', 'venetian plaster in warm white under $3000'); page.locator('#wf-form button[type=submit]').click(); page.wait_for_timeout(500)
    q = page.evaluate('qaWall()'); print('W2 options', [(o['id'], o['fit'], o['qty'], o['low'], o['high']) for o in q['options']])
    assert q['options'] and q['options'][0]['cat'] == 'specialty_plaster' and q['preview'] > 0
    page.locator('#wf-frame').click(); page.wait_for_timeout(500)
    page.evaluate("document.querySelector('#wf-chat').style.visibility='hidden'"); page.screenshot(path=OUT / 'walls-0-plaster-view.png'); page.evaluate("document.querySelector('#wf-chat').style.visibility=''")
    if shots: page.screenshot(path=OUT / 'walls-1-plaster.png')
    page.fill('#wf-text', 'I want this wall to be a line of steel rods'); page.locator('#wf-form button[type=submit]').click(); page.wait_for_timeout(500)
    q = page.evaluate('qaWall()'); print('W3 rods', [(o['id'], o['fit'], o['qty']) for o in q['options']][:3]); assert q['options'][0]['cat'] == 'metal' and 'round-bar' in q['options'][0]['id']
    if shots: page.evaluate("document.querySelector('#wf-chat').style.visibility='hidden'"); page.screenshot(path=OUT / 'walls-2-rods.png'); page.evaluate("document.querySelector('#wf-chat').style.visibility=''")
    page.fill('#wf-text', 'blue botanical wallpaper, I will do it myself, $400'); page.locator('#wf-form button[type=submit]').click(); page.wait_for_timeout(500)
    q = page.evaluate('qaWall()'); print('W4 paper', [(o['id'], o['fit'], o['qty'], o['material']) for o in q['options']][:3]); assert q['options'][0]['cat'] == 'wallpaper'
    page.locator('.wf-opt').nth(1).click(); page.wait_for_timeout(200); assert page.evaluate('qaWall().cur') == 1
    if shots: page.evaluate("document.querySelector('#wf-chat').style.visibility='hidden'"); page.screenshot(path=OUT / 'walls-3-paper.png'); page.evaluate("document.querySelector('#wf-chat').style.visibility=''")
    page.keyboard.press('Escape'); page.wait_for_timeout(200); assert not page.locator('#wf-chat').is_visible()
    print('W5 closes on Escape')

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with serve(APP) as url, sync_playwright() as p:
        browser = p.chromium.launch(args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader'])
        ctx, page, errors = open_editor(browser, url)
        page.set_default_timeout(90000)
        page.evaluate('localStorage.removeItem("cabinet-studio-v1")')
        cabinets(page)
        wall(page)
        assert not errors, errors
        print('STUDIOS OK')
