"""Julianna's report: open Bloom, click a surface once -> nothing happened. Now: tab opens in draw mode; one click places a box (floor + wall)."""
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

def st(page): return page.evaluate('qaBloom()')

def find(page, test):
    return page.evaluate('''t=>{const c=document.querySelector('#viewport canvas').getBoundingClientRect();
      for(let fy=.3;fy<=.85;fy+=.03)for(let fx=.2;fx<=.8;fx+=.03){const x=c.x+c.width*fx,y=c.y+c.height*fy,h=qaHit(x,y);
        if(h&&(t==='floor'?(h.normal[1]>.9&&h.name==='Floor slab'):(Math.abs(h.normal[1])<.2)))return [x,y,h.name];}return null;}''', test)

if __name__ == '__main__':
    with serve(APP) as url, sync_playwright() as p:
        browser = p.chromium.launch(args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader'])
        ctx, page, errors = open_editor(browser, url)
        page.set_default_timeout(90000)
        page.evaluate('localStorage.removeItem("bloom-v1")')
        page.locator('#ground').click()
        open_bloom(page); page.wait_for_timeout(300)
        s = st(page); print('C0 tab opened, step =', s['step']); assert s['step'] == 'draw'
        page.evaluate('qaEditView([10,25,5],[18,0,-15])'); page.wait_for_timeout(300)
        f = find(page, 'floor'); assert f, 'no floor'
        page.mouse.click(f[0], f[1]); page.wait_for_timeout(400)
        s = st(page); print('C1 one click on floor ->', s['step'], s['box'] and (round(s['box']['W'], 1), round(s['box']['D'], 1), round(s['box']['H'], 1)))
        assert s['step'] == 'ready' and s['box']['floorDrawn']
        assert page.locator('#bl-go').is_visible()
        page.screenshot(path=OUT / 'bloom-click-floor.png')
        # Start again on a wall with one click.
        page.locator('#bl-draw').click(); page.wait_for_timeout(200)
        page.evaluate('qaEditView([14,5.5,-6],[30,5,-6])'); page.wait_for_timeout(400)
        w = find(page, 'wall'); assert w, 'no wall'
        page.mouse.click(w[0], w[1]); page.wait_for_timeout(400)
        s = st(page); print('C2 one click on wall', w[2], '->', s['step'], s['box'] and (round(s['box']['W'], 1), round(s['box']['H'], 1), round(s['box']['D'], 1)), s['box'] and s['box']['touch'])
        assert s['step'] == 'ready' and not s['box']['floorDrawn']
        page.locator('#bl-go').click()
        page.wait_for_function('qaBloom().ideas.some(x=>x.state==="done")', timeout=240000)
        print('C3 first idea grew on the clicked wall')
        errs = [e for e in errors if 'ERR_CONNECTION_REFUSED' not in e]; assert not errs, errs
        print('BLOOM CLICK OK')
