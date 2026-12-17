"""Bloom B7 on touch (iPad 1180x820): real touch drags via CDP Input.dispatchTouchEvent.
Draw box with a finger, Bloom it, then paint-select with Select / Add / Remove / Move view tray.
uv run --with playwright --with pillow python app/qa/bloom_touch.py"""
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP

OUT = APP.parent / 'build/quick'


def open_bloom(page, tap=False):
    """Bloom now lives in Tools > Bloom; open the menu and group first when they are closed."""
    act = (lambda l: l.tap()) if tap else (lambda l: l.click())
    if not page.locator('[data-tab=bloom]').is_visible():
        if page.locator('#tool-toggle').is_visible() and page.locator('#tool-toggle').get_attribute('aria-expanded') != 'true': act(page.locator('#tool-toggle'))
        g = page.locator('[data-tools=bloom]')
        if g.count() and g.get_attribute('aria-expanded') != 'true': act(g)
    act(page.locator('[data-tab=bloom]'))

def touch_drag(cdp, a, b, steps=12):
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': a[0], 'y': a[1]}]})
    for i in range(1, steps + 1):
        t = i / steps
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': a[0] + (b[0] - a[0]) * t, 'y': a[1] + (b[1] - a[1]) * t}]})
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

def st(page): return page.evaluate('qaBloom()')

def flower_xy(page, i):
    return page.evaluate('''async i=>{const T=await import('three');const s=qaBloom(),p=qaBloomPiece(),b=p.userData.bloom.plan.blooms[i],m=new T.Matrix4().fromArray(s.frameMatrix);
      const w=b.p.clone().applyMatrix4(m);return qaProject(w.x,w.y,w.z);}''', i)

def visible_flowers(page):
    return page.evaluate('''async()=>{const T=await import('three');const s=qaBloom(),p=qaBloomPiece(),m=new T.Matrix4().fromArray(s.frameMatrix),c=document.querySelector('#viewport canvas').getBoundingClientRect(),out=[];
      p.userData.bloom.plan.blooms.forEach((b,i)=>{const w=b.p.clone().applyMatrix4(m),[x,y]=qaProject(w.x,w.y,w.z);if(x>c.x+30&&x<c.right-30&&y>c.y+30&&y<c.bottom-90)out.push([i,x,y]);});return out;}''')

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with serve(APP) as url, sync_playwright() as p:
        browser = p.chromium.launch(args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader'])
        ctx, page, errors = open_editor(browser, url, True)
        page.set_default_timeout(90000)
        page.evaluate('localStorage.removeItem("bloom-v1")')
        cdp = ctx.new_cdp_session(page)
        page.locator('#ground').tap()
        open_bloom(page, tap=True)
        page.evaluate('qaEditView([10,25,5],[18,0,-15])'); page.wait_for_timeout(300)
        page.locator('#bl-draw').tap()
        f = page.evaluate('''()=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
          for(let fy=.45;fy<=.8;fy+=.03)for(let fx=.3;fx<=.6;fx+=.03){const x=c.x+c.width*fx,y=c.y+c.height*fy,ok=(X,Y)=>{const h=qaHit(X,Y);return h&&h.normal[1]>.9&&h.name==='Floor slab'};
            if(ok(x,y)&&ok(x+c.width*.14,y+c.height*.08))return [x,y,x+c.width*.14,y+c.height*.08];}return null;}''')
        assert f, 'no floor in view'
        touch_drag(cdp, f[:2], f[2:]); page.wait_for_timeout(400)
        s = st(page); print('T1 finger-drawn box', s['step'], round(s['box']['W'], 2), round(s['box']['D'], 2)); assert s['step'] == 'ready'
        page.locator('#bl-go').tap()
        page.wait_for_function('qaBloom().ideas.filter(x=>x.state==="done").length>=1', timeout=240000); page.wait_for_timeout(300)
        tray = page.locator('#bl-tray'); assert tray.is_visible(), 'touch tray hidden'
        print('T2 tray buttons', page.eval_on_selector_all('[data-bl-paint]', 'b=>b.map(x=>x.textContent)'))
        fl = visible_flowers(page); print('T2 flowers on screen', len(fl)); assert len(fl) >= 3, fl
        fl.sort(key=lambda r: r[1])
        a, b, c = fl[0], fl[len(fl) // 2], fl[-1]
        # Select mode: one finger stroke over the left flowers selects them (replaces any selection).
        page.locator('[data-bl-paint=new]').tap()
        touch_drag(cdp, (a[1], a[2]), (a[1] + 4, a[2] + 4), 4); page.wait_for_timeout(200)
        s1 = set(st(page)['sel']); print('T3 Select stroke ->', sorted(s1)); assert a[0] in s1
        # Add mode: second stroke elsewhere keeps the first.
        page.locator('[data-bl-paint=add]').tap()
        touch_drag(cdp, (c[1], c[2]), (c[1] + 4, c[2] + 4), 4); page.wait_for_timeout(200)
        s2 = set(st(page)['sel']); print('T4 Add stroke ->', sorted(s2)); assert s1 <= s2 and c[0] in s2
        assert page.locator('#bl-scope-clear').is_visible(), 'scope chip should offer Select whole bloom'
        page.screenshot(path=OUT / 'bloom-touch-1-select.png')
        # Remove mode: stroke over the first flower removes it only.
        page.locator('[data-bl-paint=remove]').tap()
        touch_drag(cdp, (a[1], a[2]), (a[1] + 4, a[2] + 4), 4); page.wait_for_timeout(200)
        s3 = set(st(page)['sel']); print('T5 Remove stroke ->', sorted(s3)); assert a[0] not in s3 and c[0] in s3
        # Per-selection edit: colour only the selected flowers.
        page.evaluate("()=>{const e=document.querySelector('#bl-flower-color');e.value='#ff2266';e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))}"); page.wait_for_timeout(200)
        fls = st(page)['ideas'][st(page)['cur']]['s']['flowers']
        colored = {int(k) for k, v in fls.items() if v.get('color') == '#ff2266'}; print('T6 coloured flowers', sorted(colored)); assert colored == s3, (colored, s3)
        # Move view: a finger drag orbits instead of painting.
        page.locator('[data-bl-paint=orbit]').tap()
        cam0 = page.evaluate('qaBloom().sel.length'); campos = page.evaluate('()=>qaProject(0,0,0)')
        touch_drag(cdp, (b[1], b[2]), (b[1] + 160, b[2]), 14); page.wait_for_timeout(400)
        moved = page.evaluate('()=>qaProject(0,0,0)'); print('T7 Move view: selection kept', st(page)['sel'] == sorted(s3) or set(st(page)['sel']) == s3, 'view moved', abs(moved[0] - campos[0]) > 5)
        assert set(st(page)['sel']) == s3 and abs(moved[0] - campos[0]) > 5
        # Whole bloom chip (the touch equivalent of Esc).
        page.locator('#bl-scope-clear').tap(); page.wait_for_timeout(200)
        print('T8 Select whole bloom ->', st(page)['sel']); assert st(page)['sel'] == []
        page.screenshot(path=OUT / 'bloom-touch-2-done.png')
        errs = [e for e in errors if 'ERR_CONNECTION_REFUSED' not in e]
        assert not errs, errs
        print('BLOOM TOUCH OK')
