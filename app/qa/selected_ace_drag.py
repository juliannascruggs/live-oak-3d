"""Point → Tell Ace → Apply, then drag the selected furniture (Chromium or iPad WebKit)."""
import argparse
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import open_editor, open_tab, tell
from design_tool_outdoor import APP, serve


def journey(page, touch, shots=None):
    page.route("**/house3d-api/requests", lambda r: r.fulfill(json={"receipt": 1}, headers={"Access-Control-Allow-Origin": "*"}))
    def tab(name): open_tab(page, name)
    tab('add')
    for label in ('Oak Test Cabinet', 'Second Test Cabinet'):
        page.locator('#object-type').select_option('cabinet')
        page.locator('#object-label').fill(label)
        page.locator('#object-form button[type=submit], #object-form button:not([type])').first.click()
    added = page.evaluate('qaDesign().objects.slice(-2)')
    obj, other = added
    assert len(added)==2 and obj['id']!=other['id']
    tab('add')
    page.locator('#ground').click()
    page.evaluate('o=>qaEditView([o.x,6,o.z+.5],[o.x,o.h/12-.05,o.z])',obj)
    tab('objects')
    page.locator('#object-list').select_option('')
    page.evaluate('scrollTo(0,0)')
    page.locator('#viewport canvas').scroll_into_view_if_needed()
    def point(o): return page.evaluate('o=>qaProject(o.x,o.h/12,o.z)',o)
    def tap(x,y):
        (page.touchscreen.tap if touch else page.mouse.click)(x,y)
    def choose():
        point0=point(obj)
        tap(*point0)
        expect(page.locator('#selection-label')).to_have_text(obj['label'])
        return point0
    # Put the control in a different spot through the existing named command.
    choose()
    print('PASS selected cabinet by clicking model',flush=True)
    current=lambda:page.evaluate('qaDesign()')
    selected=lambda:current()['objects'][-2]
    camera=page.evaluate('qaCamera()')
    for text, receipt, check in [
        ('make this walnut','Oak Test Cabinet',lambda d: bool(d['directEdits'][-1].get('finish'))),
        ('paint it sage','Oak Test Cabinet',lambda d: d['directEdits'][-1].get('color')=='#9caf88'),
        ('move it 2 feet left','Oak Test Cabinet',lambda d: abs(sum(x*x for x in d['directEdits'][-1]['delta'])**.5-24)<.01),
        ('make it 6 inches wider','Oak Test Cabinet',lambda d: selected()['w']==obj['w']+6),
        ('duplicate this','Oak Test Cabinet',lambda d: len(d['objects'])==len(added)+1),
        ('delete this','Oak Test Cabinet',lambda d: not any(o['id']==obj['id'] for o in d['objects'])),
        ('remove the cabinet','Oak Test Cabinet',lambda d: not any(o['id']==obj['id'] for o in d['objects'])),
    ]:
        before=current()
        tell(page,text,receipt)
        expect(page.locator('#ace-request')).to_have_value('')
        assert check(current()),(text,current()['directEdits'])
        assert page.evaluate('qaCamera()')==camera
        if shots and text=='make this walnut': page.screenshot(path=shots/'tell-ace-selected.png')
        page.locator('#ace-undo').click()
        assert current()==before, text
    assert page.locator('.object-arrows').count()==0
    tab('add')
    x,y=point(obj)
    end=page.evaluate('([x,y])=>{const [a,b,c]=qaHit(x,y).point;return qaProject(a+2,b,c)}',[x,y])
    if touch:
        # Playwright WebKit supports tap, but not touch-move. Exercise its app
        # pointer handling separately; Chromium touch uses the native CDP path.
        page.locator('#viewport canvas').evaluate('''(c,[x,y,a,b])=>{
          for(const [type,clientX,clientY] of [['pointerdown',x,y],['pointermove',a,b],['pointerup',a,b]])
            c.dispatchEvent(new PointerEvent(type,{pointerId:13,isPrimary:true,pointerType:'touch',clientX,clientY,bubbles:true}));
        }''',[x,y,*end])
    else:
        page.mouse.move(x,y);page.mouse.down();page.mouse.move(*end,steps=8);page.mouse.up()
    delta=current()['directEdits'][-1]['delta']
    assert abs(delta[0]-24)<=1 and abs(delta[2])<=1 and delta[1]==0, delta
    assert page.evaluate('qaCamera()')==camera
    if shots: page.screenshot(path=shots/'drag-move.png')
    tab('history-panel')
    expect(page.locator('#history-list [aria-current=step]')).to_contain_text('Moved Oak Test Cabinet')
    page.locator('#history-list [aria-current=step]').locator('xpath=../preceding-sibling::li[1]/button').click()
    assert not any(d['target']==f'object:{obj["id"]}' for d in current()['directEdits'])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--webkit',action='store_true');p.add_argument('--shots',type=Path);args=p.parse_args()
    if args.shots: args.shots.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw, serve(APP) as url:
        browser=pw.webkit.launch() if args.webkit else pw.chromium.launch(channel='chromium',executable_path=os.getenv('QA_CHROMIUM'),args=['--enable-unsafe-swiftshader'])
        context,page,errors=open_editor(browser,url+'&scene=900-w-live-oak-st',touch=args.webkit)
        journey(page,args.webkit,args.shots)
        assert not errors,errors
        print('PASS selected Tell Ace, original target isolation, Undo, drag, camera, History')
