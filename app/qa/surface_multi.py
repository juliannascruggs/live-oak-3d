"""Run with uv run --with playwright==1.66.0 --with pillow python app/qa/surface_multi.py URL OUT [desktop|ipad]."""
import hashlib
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import open_tab

url, directory = sys.argv[1:3]
out = Path(directory); out.mkdir(parents=True, exist_ok=True)
KEY = 'live-oak-design-v1'
VIEW = {'name':'Kitchen test view','view':{'floor':'ground','eye':[9,5.5,-16],'target':[18,1.4,-9]}}

def journey(browser, touch):
    device = 'ipad' if touch else 'desktop'
    ctx = browser.new_context(viewport={'width':1180 if touch else 1440,'height':820 if touch else 900}, has_touch=touch, is_mobile=touch, service_workers='block')
    writes=[]
    def guard(route):
        if route.request.method not in ('GET','HEAD','OPTIONS'):
            writes.append(route.request.url); route.abort()
        else: route.continue_()
    ctx.route('**/*',guard)
    page=ctx.new_page();page.set_default_timeout(6500)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    response=page.goto(url,wait_until='domcontentloaded',timeout=45000)
    print(device, 'HTML SHA256',hashlib.sha256(response.body()).hexdigest(),flush=True)
    expect(page.locator('input[type=password]')).to_have_count(0)
    page.evaluate('([k,v])=>localStorage.setItem(k,JSON.stringify([v]))',[KEY+':views',VIEW])
    press=lambda loc: loc.tap() if touch else loc.click()
    click=lambda s: press(page.locator(s))
    link=page.locator('#scene-list a',has_text='Live Oak')
    if sys.argv[-1]=='probe': link.evaluate("e=>e.href += '&qa'")
    press(link)
    page.locator('body[data-ready=true]').wait_for(timeout=45000)
    open_tab(page,'files',press);click('#files details summary');click('#view-bookmarks button:not([aria-label])');click('#tool-close')
    cv=page.locator('#viewport canvas'); label=page.locator('#selection-label'); names=page.locator('#selection-names')
    b=cv.bounding_box(); camera=page.evaluate('designView().camera')
    state=lambda: page.evaluate('k=>JSON.parse(localStorage.getItem(k))',KEY)
    def pick(xy, count=1, add=False):
        x,y=xy
        if touch:
            for _ in range(count): page.touchscreen.tap(x,y)
        else:
            if add: page.keyboard.down('Shift')
            try: (page.mouse.dblclick if count==2 else page.mouse.click)(x,y)
            finally:
                if add: page.keyboard.up('Shift')
    def coords(fractions): return [(round(b['x']+x*b['width']),round(b['y']+y*b['height'])) for x,y in fractions]
    if sys.argv[-1]=='probe':
        print(json.dumps(page.evaluate('b=>Array.from({length:15},(_,j)=>Array.from({length:19},(_,i)=>{let x=(i+1)/20,y=(j+1)/16;return [x,y,qaHit(b.x+x*b.width,b.y+y*b.height)]})).flat()',b)))
        return
    targets=coords([(0.21,0.18),(0.35,0.18),(0.78,0.31)])
    if touch: click('#pt-add')
    for xy in targets:
        pick(xy,2,True)
        print(device,xy,label.text_content(),flush=True)
    expect(label).to_have_text('3 surfaces')
    assert names.locator('button').count()==3
    expect(page.locator('.selection-touch' if touch else '.selection-mouse')).to_be_visible()
    before=state(); selection=before['history']['entries'][before['history']['cursor']]['state']['selection']
    assert all(s.get('face') for s in [selection,*selection['extra']]),selection
    print(device,'selected',names.inner_text(),flush=True)
    page.screenshot(path=out/f'{device}-selected.png',animations='disabled')
    if touch: click('#pt-add')
    click('#selected-ace');page.locator('#ace-request').fill('paint these sage');click('#ace-submit')
    expect(page.locator('#ace-result')).to_contain_text('3 surfaces')
    painted=state(); ops=painted['directEdits'][len(before['directEdits']):]
    assert len(ops)==3 and all(op['kind']=='finish' and op['color']=='#9caf88' and op.get('face') for op in ops),ops
    assert painted['history']['cursor']==before['history']['cursor']+1
    assert camera==page.evaluate('designView().camera')
    # Clear highlights (not finishes) via Hide selection? Instead compare unselected views
    # after reading selected pixels at matched camera in a subsequent undo step.
    page.screenshot(path=out/f'{device}-sage.png',animations='disabled')
    click('#ace-undo')
    assert state()['directEdits']==before['directEdits']
    expect(label).to_have_text('3 surfaces')
    assert camera==page.evaluate('designView().camera')
    names.locator('button').first.tap() if touch else names.locator('button').first.click()
    expect(label).to_have_text('2 surfaces')
    if touch: click('#pt-add')
    for xy in coords([(0.2,0.50),(0.23,0.66)]): pick(xy,1,True)
    expect(label).to_contain_text('2 surfaces,')
    expect(page.locator('#rotate')).to_be_disabled()
    assert not errors, errors
    assert not writes, writes
    ctx.close()
    print(device,'PASS: surface multi-select, sage batch, one History step, Undo, remove, fixed camera, no network writes',flush=True)

with sync_playwright() as pw:
    only=sys.argv[3] if len(sys.argv)>3 else None
    for device,engine in [('desktop',pw.chromium),('ipad',pw.webkit)]:
        if only not in (None,device,'probe'): continue
        browser=engine.launch(channel='chromium') if device=='desktop' else engine.launch()
        journey(browser,device=='ipad')
        browser.close()
