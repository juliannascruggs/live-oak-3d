"""R65 browser journey. Run with uv run --with playwright --with pillow python app/qa/walk_mode.py."""
from math import dist
from os import getenv
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP


def journey(page, generated=False):
    page.locator('#cut').click()
    page.locator('#walk').click()
    eye = lambda: page.evaluate('designView().camera')
    start = eye()
    assert abs(start[1]-5.5)<.01, ('Walk started upstairs after viewing cutaway', start)
    # R65: the first W press from the spawn must walk into the house, not into a wall.
    page.keyboard.down('w'); page.wait_for_timeout(1500); page.keyboard.up('w')
    first = dist(start, eye()); print('first W from spawn', round(first,2), flush=True)
    assert first >= 3, ('spawn faces a wall', first)
    for key in 'wasd':
        page.locator('#reset').click()
        start = eye()
        page.keyboard.down(key)
        page.wait_for_timeout(1500)
        page.keyboard.up(key)
        moved = dist(start, eye())
        print(('generated' if generated else 'Live Oak'), key, round(moved, 2), flush=True)
        assert moved > .55 and moved < 7, (key, moved)
        if moved < 3:
            page.locator('#reset').click()
            room = page.evaluate(f"qaClear('{key}')")
            assert room < moved + .6, (key, moved, 'stopped short of open floor', room)
    if not generated:
        page.locator('#reset').click()
        page.screenshot(path=APP.parent/'build/quick/walk-start.png')
        route = page.evaluate("""()=>{let p=[41.2,0,-3];const r=[];
         for(const [d,n] of [[[0,-.093],125],[[-.093,0],39],[[0,.093],85]]){
          for(let i=0;i<n;i++)p=qaWalk(p,d);r.push(p);
         }return r;}""")
        print('Live Oak stair route:', route, flush=True)
        assert route[-1][1]>11.8, route


def touch_journey(context, page):
    page.locator('#walk').tap()
    start = page.evaluate('designView().camera')
    assert abs(start[1]-5.5)<.01, start
    pad = page.locator('#joystick').bounding_box()
    point = {'x':pad['x']+pad['width']/2, 'y':pad['y']+pad['height']*.18}
    cdp = context.new_cdp_session(page)
    cdp.send('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[point]})
    page.wait_for_timeout(1500)
    cdp.send('Input.dispatchTouchEvent', {'type':'touchEnd','touchPoints':[]})
    moved = dist(start, page.evaluate('designView().camera'))
    assert 3 < moved < 7, moved
    print('Touch joystick:', round(moved, 2), flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw, serve(APP) as url:
        browser = pw.chromium.launch(channel='chromium', executable_path=getenv('QA_CHROMIUM'), args=['--enable-unsafe-swiftshader'])
        for suffix in ('', '&gen=1'):
            context, page, errors = open_editor(browser, url+suffix)
            journey(page, bool(suffix))
            assert not errors, errors
            context.close()
        context, page, errors = open_editor(browser, url, touch=True)
        touch_journey(context, page)
        assert not errors, errors
        context.close()
