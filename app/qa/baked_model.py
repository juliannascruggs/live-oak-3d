"""Cold iPad-size editor journey for an engine-returned GLB."""
import argparse
from math import dist
from pathlib import Path
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP
from walk_mode import touch_journey


def run(glb, engine, output):
    with sync_playwright() as p, serve(APP) as url:
        browser = (p.chromium.launch(args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
                   if engine == 'chromium' else p.webkit.launch())
        context, page, errors = open_editor(browser, url, touch=True)
        page.locator('#baked-file').set_input_files(glb, timeout=30000)
        try:
            page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=30000)
        except Exception as exc:
            raise AssertionError((page.locator('#status').text_content(), errors)) from exc
        start = page.evaluate('designView().camera')
        box = page.locator('#viewport canvas').bounding_box()
        x,y = box['x']+box['width']*.52,box['y']+box['height']*.55
        page.mouse.move(x,y); page.mouse.down(); page.mouse.move(x+100,y+5,steps=8); page.mouse.up()
        assert dist(start,page.evaluate('designView().camera')) > 4
        assert page.locator('#baked-view').get_attribute('aria-pressed') == 'true'
        page.screenshot(path=output/f'{engine}-orbit.png')
        if engine == 'chromium':
            touch_journey(context,page)
        else:
            page.locator('#walk').tap()
            assert page.evaluate('designView().eyeHeight') == 5.5
        assert page.locator('#baked-view').get_attribute('aria-pressed') == 'true'
        page.screenshot(path=output/f'{engine}-walk.png')
        stats = page.evaluate('''async () => {const ms=[];let t=await new Promise(requestAnimationFrame);
          for(let i=0;i<75;i++){const n=await new Promise(requestAnimationFrame);ms.push(n-t);t=n;}
          ms.sort((a,b)=>a-b);return [ms[37],ms[71]];}''')
        page.locator('#baked-view').tap()
        assert page.locator('#baked-view').get_attribute('aria-pressed') == 'false'
        assert not errors, errors
        if engine == 'webkit':
            page.locator('#baked-view').tap()
            for room, eye, target in [('front',[48,15,74],[42,8,-6]),('kitchen',[4,5.5,-4],[25,4,-8]),('primary',[5,17.6,-10],[0,16,0]),('living',[5,5.5,-16],[9,4,-1]),('bath',[12.4,17.1,-11.2],[10.4,14,-13.1]),('hall',[4.3,5.5,.25],[11.1,4.9,.25]),('street',[45,3.3,37],[40,-1,14.4])]:
                page.evaluate('([e,t])=>qaEditView(e,t)',[eye,target])
                canvas = page.locator('#viewport canvas')
                canvas.screenshot(path=output/f'{room}-baked.png')
                if room in ('kitchen','primary','living') and page.evaluate("qaScene.getObjectsByProperty('name','Baked floor sheen').length"):
                    active = page.evaluate("qaScene.getObjectsByProperty('name','Baked floor sheen').filter(x=>x.visible).length")
                    assert active == 1, (room, active)
                    page.evaluate("qaScene.getObjectsByProperty('name','Baked floor sheen').forEach(x=>{x.material.colorWrite=false})")
                    canvas.screenshot(path=output/f'{room}-no-sheen.png')
                    page.evaluate("qaScene.getObjectsByProperty('name','Baked floor sheen').forEach(x=>{x.material.colorWrite=true})")
                page.locator('#baked-view').tap()
                page.locator('#viewport canvas').screenshot(path=output/f'{room}-editor.png')
                page.locator('#baked-view').tap()
        assert not errors, errors
        print(f'{engine}: median / p95 frame interval = {stats}; orbit and walk PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path)
    parser.add_argument('--engine', choices=['chromium','webkit'], default='chromium')
    parser.add_argument('--output',type=Path,default=APP.parent/'build/baked')
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.glb,args.engine,args.output)
