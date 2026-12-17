"""Cold check the standalone package or the real public HTTPS landing page."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import open_tab
from design_tool_outdoor import serve
from contextlib import nullcontext


def journey(browser,url,shots,phone=False,webkit=False,offline=False):
    with browser.new_context(viewport={'width':390,'height':844} if phone else {'width':1180,'height':820},has_touch=phone,accept_downloads=True) as ctx:
        page=ctx.new_page();page.set_default_timeout(30000)
        if url.startswith("http://127.0.0.1:"):
            ctx.route("**/house3d-api/requests", lambda r: r.fulfill(json={"receipt": 1}, headers={"Access-Control-Allow-Origin": "*"}))
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url,wait_until='domcontentloaded',timeout=120000)
        key='live-oak-design-v1'
        expect(page.locator('#scene-list a')).to_have_count(1,timeout=90000)
        assert page.locator('input[type=password],#password,#login').count()==0
        page.locator('#scene-list a',has_text='Live Oak').click()
        page.locator('[data-ready=true]').wait_for(timeout=90000)
        def click(s):
            loc=page.locator(s)
            (loc.tap if phone else loc.click)()
        def tab(s): open_tab(page, s, lambda loc: loc.tap() if phone else loc.click())
        def state(): return page.evaluate('k=>JSON.parse(localStorage.getItem(k))',key)
        tab('add')
        for label in ('Oak Test Cabinet','Second Test Cabinet'):
            page.locator('#object-type').select_option('cabinet')
            page.locator('#object-label').fill(label)
            click('#object-form button')
        obj,other=state()['objects']; oid=f'object:{obj["id"]}'
        x,z,y=obj['x'],obj['z'],obj['h']/12
        # Only fixture setup: seed a camera bookmark aimed at the object, not a selection or edit.
        page.evaluate('([k,v])=>localStorage.setItem(k,JSON.stringify([v]))',[key+':views',{'name':'QA framing','view':{'floor':'ground','eye':[x,8,z+.5],'target':[x,y,z]}}])
        page.reload(wait_until='domcontentloaded');page.locator('[data-ready=true]').wait_for(timeout=90000)
        tab('files');click('#files details summary');click('#view-bookmarks button:not([aria-label])')
        page.evaluate('scrollTo(0,0)')
        cv=page.locator('#viewport canvas');cv.scroll_into_view_if_needed()
        b=cv.bounding_box();cx=b['x']+b['width']/2;cy=b['y']+b['height']/2
        (page.touchscreen.tap if phone else page.mouse.click)(cx,cy)
        expect(page.locator('#selection-label')).to_have_text(obj['label'])
        tab('ace')
        expect(page.locator('#ace-selection')).to_have_text(f'Selected: {obj["label"]}')
        for text, kind in [('make this walnut','finish'),('paint it sage','finish'),('move it 2 feet left','move'),('make it 6 inches wider','resize'),('duplicate this','duplicate'),('delete this','delete'),('remove the cabinet','delete')]:
            before=state(); camera=page.evaluate('designView().camera'); page.locator('#ace-request').fill(text);click('#ace-submit')
            expect(page.locator('#ace-result')).to_contain_text(obj['label']);expect(page.locator('#ace-request')).to_have_value('')
            after=state();assert before['history']['cursor']+1==after['history']['cursor'],text
            assert next(o for o in after['objects'] if o['id']==other['id'])==other
            if kind in ('finish','move'):
                op=after['directEdits'][-1];assert op['target']==oid and op['kind']==kind,text
                if text=='make this walnut': assert op['finish']=='walnut'
                if text=='paint it sage': assert op['color']=='#9caf88'
                if kind=='move': assert abs(sum(n*n for n in op['delta'])**.5-24)<.01
            if kind=='resize': assert next(o for o in after['objects'] if o['id']==obj['id'])['w']==obj['w']+6
            if kind=='duplicate': assert len(after['objects'])==3
            if kind=='delete': assert all(o['id']!=obj['id'] for o in after['objects'])
            assert page.evaluate('designView().camera')==camera
            if shots and text=='make this walnut':
                page.locator('#ace-result').scroll_into_view_if_needed();page.screenshot(path=shots/f'tell-ace-selected{"-phone" if phone else ""}.png',full_page=phone,timeout=60000)
            click('#ace-undo');restored=state()
            assert (restored['objects'],restored['directEdits'],restored['history']['cursor'])==(before['objects'],before['directEdits'],before['history']['cursor'])
        assert page.locator('.object-arrows').count()==0
        page.evaluate('scrollTo(0,0)');cv.scroll_into_view_if_needed();b=cv.bounding_box();cx=b['x']+b['width']/2;cy=b['y']+b['height']/2
        import math
        dest=cx+b['height']/(math.tan(math.radians(21))*math.hypot(8-y,.5))
        camera=page.evaluate('designView().camera');before=state()
        if phone and not webkit:
            cdp=ctx.new_cdp_session(page)
            for event, pts in [('touchStart',[{'x':cx,'y':cy}]),('touchMove',[{'x':dest,'y':cy}]),('touchEnd',[])]:
                cdp.send('Input.dispatchTouchEvent',{'type':event,'touchPoints':pts})
        else:
            page.mouse.move(cx,cy);page.mouse.down();page.mouse.move(dest,cy,steps=6);page.mouse.up()
        after=state();op=after['directEdits'][-1];assert op['target']==oid and op['kind']=='move',op
        assert abs(op['delta'][0]-24)<=1 and op['delta'][1]==0 and abs(op['delta'][2])<=1,op
        assert after['history']['cursor']==before['history']['cursor']+1
        assert page.evaluate('designView().camera')==camera
        expect(page.locator('#status')).to_contain_text('Moved Oak Test Cabinet')
        if shots: page.screenshot(path=shots/f'drag-move{"-phone" if phone else ""}.png',timeout=60000)
        page.reload(wait_until='domcontentloaded');page.locator('[data-ready=true]').wait_for(timeout=90000)
        assert state()['directEdits'][-1]==op
        tab('history-panel');click('#history-list [aria-current=step] >> xpath=../preceding-sibling::li[1]/button')
        assert state()['directEdits']==before['directEdits']
        if offline:
            messages=iter(['Unreal rendering is offline right now','Unreal is busy — try again in a minute'])
            def no_unreal(route):
                assert route.request.method=='GET' and route.request.url.endswith('/health')
                route.fulfill(status=503,json={'message':next(messages)},headers={'access-control-allow-origin':'*'})
            ctx.route('**/house3d-api/**',no_unreal)
            tab('files')
            for message in ['Unreal rendering is offline right now','Unreal is busy — try again in a minute']:
                click('#render-unreal');expect(page.locator('#render-status')).to_have_text(message)
                assert page.locator('input[type=password]').count()==0
        assert not errors,errors
        print(f'PASS cold {url}: {"phone" if phone else "desktop"}, 7 Tell Ace edits, Undo, 24 in drag, unchanged camera, reload, History'+(', forced Unreal outage' if offline else ''),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--phone',action='store_true');p.add_argument('--webkit',action='store_true');p.add_argument('--offline',action='store_true');p.add_argument('--shots',type=Path);a=p.parse_args()
    with sync_playwright() as pw, (nullcontext('https://designease.org/') if a.live else serve(Path('build/public-site').resolve())) as url:
        url=url.replace('/index.html?qa','/')
        browser=pw.webkit.launch() if a.webkit else pw.chromium.launch(args=['--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader'])
        journey(browser,url,a.shots,a.phone,a.webkit,a.offline);browser.close()
