"""Cold public lift outcome; use Chromium touch injection for a trusted drag."""
import hashlib
import json
import math
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import open_tab

URL, dest = sys.argv[1:3]
OUT=Path(dest);OUT.mkdir(exist_ok=True,parents=True)
KEY='live-oak-design-v1'

def run(browser,device):
    touch=device!='desktop'
    ctx=browser.new_context(viewport={'width':1180 if touch else 1440,'height':820 if touch else 900},has_touch=touch,is_mobile=touch,service_workers='block')
    writes=[]
    def guard(r):
        if r.request.method in ('GET','HEAD','OPTIONS'):r.continue_()
        else:writes.append(r.request.url);r.abort()
    ctx.route('**/*',guard)
    p=ctx.new_page();p.set_default_timeout(10000); errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
    res=p.goto(URL,wait_until='domcontentloaded'); print(device,hashlib.sha256(res.body()).hexdigest(),flush=True)
    press=lambda loc:loc.tap() if touch else loc.click()
    click=lambda sel:press(p.locator(sel))
    tab=lambda s:open_tab(p,s,press)
    press(p.locator('#scene-list a',has_text='Live Oak'));p.locator('body[data-ready=true]').wait_for(timeout=45000)
    state=lambda:p.evaluate('k=>JSON.parse(localStorage.getItem(k))',KEY)
    tab('add'); p.locator('#object-type').select_option('cabinet');p.locator('#object-label').fill('Lift test cabinet');click('#object-form button')
    obj=state()['objects'][0];x,z,y=obj['x'],obj['z'],obj['h']/12
    eye=[x,7,z+5];target=[x,2,z];
    p.evaluate('([k,v])=>localStorage.setItem(k,JSON.stringify([v]))',[KEY+':views',{'name':'Lift view','view':{'floor':'ground','eye':eye,'target':target}}])
    p.reload(wait_until='domcontentloaded');p.locator('body[data-ready=true]').wait_for(timeout=45000)
    tab('files');click('#files details summary');click('#view-bookmarks button:not([aria-label])');click('#tool-close')
    expect(p.locator('#selection-label')).to_have_text('Lift test cabinet')
    handle=p.locator('#lift-handle');expect(handle).to_be_visible();expect(p.locator('#lift-hint')).to_have_text('Drag ↕ to raise or lower')
    cv=p.locator('#viewport canvas').bounding_box();a=handle.bounding_box(); assert a['width']>=44 and a['height']>=44
    px,py=a['x']+a['width']/2,a['y']+a['height']/2
    # Independent perspective projection for the saved camera, 42-degree vertical FOV.
    def screen_y(world_y):
        down=(eye[1]-target[1]);across=(eye[2]-target[2]);L=math.hypot(down,across)
        depth=((eye[1]-world_y)*down+(eye[2]-z)*across)/L
        up=((world_y-eye[1])*across+(eye[2]-z)*down)/L
        return cv['y']+cv['height']/2*(1-up/depth/math.tan(math.radians(21)))
    dy=screen_y(y+1.24)-screen_y(y+.24)
    initial=state();camera=p.evaluate('designView().camera');read=p.locator('#lift-readout')
    cdp=ctx.new_cdp_session(p) if device=='ipad-touch' else None
    def t(kind,xx,yy): cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if kind=='touchEnd' else [{'x':xx,'y':yy}]})
    if cdp:
        t('touchStart',px,py);t('touchMove',px,py+dy/2)
    else:
        p.mouse.move(px,py);p.mouse.down();p.mouse.move(px,py+dy/2,steps=3)
    expect(read).to_have_text('Lifted 6 in');assert state()['directEdits']==initial['directEdits']
    if cdp:t('touchMove',px,py+dy);t('touchEnd',px,py+dy)
    else:p.mouse.move(px,py+dy,steps=3);p.mouse.up()
    expect(read).to_have_text('Lifted 12 in');after=state();op=after['directEdits'][-1]
    assert after['history']['cursor']==initial['history']['cursor']+1
    assert op['target']=='object:'+obj['id'] and op['delta']==[0,12,0],op
    assert p.evaluate('designView().camera')==camera
    p.screenshot(path=OUT/f'lift-{device}.png',animations='disabled')
    click('#selected-ace'); inter=state()
    def ace(text):p.locator('#ace-request').fill(text);click('#ace-submit');expect(p.locator('#ace-result')).to_contain_text('Done:');return state()
    moved=ace('raise this 1 foot');assert moved['directEdits'][-1]['delta']==[0,12,0]
    assert moved['history']['cursor']==inter['history']['cursor']+1
    assert p.evaluate('designView().camera')==camera
    moved=ace('lower it 3 inches');assert moved['directEdits'][-1]['delta']==[0,-3,0]
    moved=ace('move it up 6 inches');assert moved['directEdits'][-1]['delta']==[0,6,0]
    moved=ace('set it 36 inches off the floor');total=sum(o['delta'][1] for o in moved['directEdits'] if o['kind']=='move');assert abs(total-36)<.5,total
    click('#ace-undo');assert sum(o['delta'][1] for o in state()['directEdits'] if o['kind']=='move')==27
    p.reload(wait_until='domcontentloaded');p.locator('body[data-ready=true]').wait_for(timeout=45000);expect(p.locator('#selection-label')).to_have_text('Lift test cabinet')
    assert sum(o['delta'][1] for o in state()['directEdits'] if o['kind']=='move')==27
    assert not writes,writes;assert not errors,errors
    print(device,'PASS 6 in live preview; 12 in drag and 12 in Tell Ace, stable camera, lower/up, floor height, Undo, reload',flush=True)
    ctx.close()
with sync_playwright() as pw:
    for device,engine in [('desktop',pw.chromium),('ipad-touch',pw.chromium),('ipad-webkit',pw.webkit)]:
        if len(sys.argv)>3 and sys.argv[3]!=device:continue
        browser=engine.launch(channel='chromium') if engine==pw.chromium else engine.launch()
        run(browser,device);browser.close()
