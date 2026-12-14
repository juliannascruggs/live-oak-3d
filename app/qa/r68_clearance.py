"""R68 regression: actual desk bounds, plus a deliberate reintroduction."""
import os
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import serve, APP
from fixture_scene import check
from plan_overlay import CAPTURE, footprint
from shapely.geometry import box

def capture(page):
    page.evaluate('qaFloor("cut")')
    return page.evaluate(CAPTURE, {'bounds': [-8,-18,14,6], 'width': 480, 'height': 480})['rows']


def board(page, name):
    out=APP.parent/'build/quick';out.mkdir(exist_ok=True,parents=True)
    shots=[]
    for eye,target in [([-17,17,-10],[-2,15,-9]),([3,17,-14],[1,13,-7])]:
        page.evaluate('([e,t])=>{qaFloor("cut");qaEditView(e,t)}',[eye,target])
        page.wait_for_timeout(300)
        im=Image.open(BytesIO(page.locator('canvas').first.screenshot())).convert('RGB');im.thumbnail((720,600));shots.append(im)
    combined=Image.new('RGB',(sum(i.width for i in shots),max(i.height for i in shots)))
    combined.paste(shots[0]);combined.paste(shots[1],(shots[0].width,0));combined.save(out/name)


if __name__ == '__main__':
    with sync_playwright() as pw, serve(APP) as url:
        browser=pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--enable-unsafe-swiftshader'])
        context,page,_=open_editor(browser,url)
        rows=capture(page)
        desk=[r for r in rows[1] if r['name'] in {'Desk top','Desk base'}]
        assert len(desk)==2 and all(box(-2.25,-14.83,8.58,3.24).covers(footprint(r)) for r in desk), 'Desk assembly protrudes from bedroom'
        assert any(r['name']=='Blocky built-in' for r in rows[1]), 'Requested built-in missing'
        board(page,'r68-after.png')
        clearance=check(rows)
        assert clearance['pass'], clearance
        # Translate rendered desk vertices to the exact old world center without altering the gate.
        dx=-1.183333333-footprint(desk[0]).centroid.x
        for r in desk:
            r['pts']=[(x+dx,y,z) for x,y,z in r['pts']]
        broken=check(rows)
        assert not broken['pass'] and {e[1] for e in broken['errors']} >= {'Desk top','Desk base'}, broken
        print('PASS desk entirely inside; built-in visible; clearance',clearance,'; old desk rejected:',broken['errors'],flush=True)
        context.close()
