"""S9 browser input acceptance. uv run --with playwright==1.66.0 --with pillow python app/qa/unreal_navigation.py."""
from math import dist
from os import getenv
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP


def pose(page):
    return page.evaluate('qaWalkPose()')


def desktop(page):
    page.locator('#walk').click()
    start = page.evaluate('designView().camera')
    box = page.locator('canvas').bounding_box()
    x,y = box['x']+box['width']*.52,box['y']+box['height']*.55
    page.mouse.move(x,y); page.mouse.wheel(60,30)
    page.wait_for_timeout(200)
    assert page.evaluate('typeof qaWalkPose') == 'function', 'No walk gesture controller'
    assert abs(pose(page)[0])>0 and dist(start,page.evaluate('designView().camera'))<.05
    page.locator('#reset').click()
    start = pose(page)
    page.mouse.move(x,y); page.keyboard.down('Control'); page.mouse.wheel(0,-110); page.keyboard.up('Control')
    page.wait_for_timeout(400)
    assert dist(start[2:],pose(page)[2:])>.5
    page.locator('#reset').click(); start=pose(page)
    page.mouse.move(x,y);page.mouse.wheel(0,110);page.wait_for_timeout(250)
    xy = page.evaluate('qaWalkClickPoint()')
    assert xy, 'Could not see an open floor point from the walk spawn'
    page.mouse.click(*xy[:2]);page.wait_for_timeout(3000)
    assert dist(pose(page)[2:],xy[2:])<.35 and dist(start[2:],pose(page)[2:])>1
    assert page.locator('#history-list li').count()==1


def touch(context,page):
    page.locator('#walk').tap(); start=pose(page)
    cdp=context.new_cdp_session(page)
    def send(kind,*pts):
        cdp.send('Input.dispatchTouchEvent', {'type':'touch'+kind,'touchPoints':[{'x':a,'y':b,'id':i} for i,(a,b) in enumerate(pts)]})
    def center(selector):
        b=page.locator(selector).bounding_box(); assert b, selector
        return b['x']+b['width']/2,b['y']+b['height']/2
    assert page.locator('#walk-look').is_visible(), 'Missing right look pad'
    x,y=center('#walk-look');send('Start',(x,y));send('Move',(x,y+110));send('End')
    looked=pose(page);assert abs(looked[1]-start[1])>.2 and dist(looked[2:],start[2:])<.05
    xy=page.evaluate('qaWalkClickPoint()');assert xy
    page.touchscreen.tap(*xy[:2]);page.wait_for_timeout(400)
    assert dist(looked,pose(page))<.05, 'Floor tap moved the camera'
    assert page.locator('#history-list li').count()==2, 'Floor tap did not select'
    send('Start',tuple(xy[:2]));send('Move',(xy[0]+45,xy[1]));send('End')
    assert dist(looked,pose(page))<.05, 'Canvas drag moved the camera'
    page.locator('#reset').tap(); start=pose(page)
    x,y=center('#joystick');send('Start',(x,y-28));page.wait_for_timeout(1250);send('End')
    moved=pose(page);assert dist(moved[2:],start[2:])>3 and moved[:2]==start[:2]
    page.locator('#orbit').tap()
    assert not page.locator('#walk-look').is_visible()
    x,y=center('canvas'); start=page.evaluate('designView().camera')
    send('Start',(x,y));send('Move',(x+62,y));send('End');page.wait_for_timeout(200)
    assert dist(start,page.evaluate('designView().camera'))>1, 'Touch orbit regressed'


if __name__=='__main__':
    with sync_playwright() as p, serve(APP) as url:
        browser=p.chromium.launch(channel='chromium',executable_path=getenv('QA_CHROMIUM'),args=['--enable-unsafe-swiftshader'])
        c,page,errors=open_editor(browser,url);desktop(page);assert not errors,errors;c.close()
        print('Desktop scroll look, pinch move, click-to-move, no camera history')
        for w,h in [(1024,768),(390,844)]:
            c,page,errors=open_editor(browser,url,touch=True);page.set_viewport_size({'width':w,'height':h});touch(c,page);assert not errors,errors;c.close()
            print(f'{w}×{h} touch: tap selects without moving; look pad, joystick, and orbit')
