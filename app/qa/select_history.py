"""Real browser input for selection, face edits and History (R64)."""
import argparse
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import open_editor, click, download
from design_tool_outdoor import serve, APP


def fixture(page):
    click(page, '#ground')
    page.evaluate('qaEditView([19.2,8,-7],[19.2,2.5,-14])')
    return project(page, [18.7, 3.045, -13.4])


def project(page, p):
    return page.evaluate('p=>qaProject(...p)', p)


def mesh(page, name='Island counter'):
    return page.evaluate('''async name=>{
      const T=await import('three'), m=qaScene.getObjectByName(name);
      m.updateWorldMatrix(true,false);
      const b=new T.Box3().setFromObject(m,true);
      return {visible:m.visible, min:b.min.toArray(), max:b.max.toArray()};
    }''', name)


def step(page, text):
    expect(page.locator('#history-list [aria-current=step]')).to_have_text(text)


def desktop(page, demo=False):
    def pause(ms=1850):
        if demo:
            page.wait_for_timeout(ms)
    click(page, '[data-tab=history-panel]')
    xy = fixture(page)
    assert page.evaluate('xy=>[document.elementFromPoint(...xy)?.tagName,qaHit(...xy)?.name]',xy)==['CANVAS','Island counter'], xy
    rows = page.locator('#history-list button')
    original = mesh(page)
    page.mouse.move(*xy); pause(1300)
    page.mouse.click(*xy)
    expect(page.locator('#selection-label')).to_have_text('Kitchen island')
    step(page, 'Selected Kitchen island'); pause()
    page.keyboard.press('ArrowRight')
    assert abs(mesh(page)['min'][0]-original['min'][0]-1/12)<1e-6
    step(page, 'Moved Kitchen island 1 in right'); pause()
    page.keyboard.press('Shift+ArrowLeft')
    assert abs(mesh(page)['min'][0]-original['min'][0]+11/12)<1e-6
    step(page, 'Moved Kitchen island 12 in left'); pause()
    page.keyboard.press('Delete')
    assert not mesh(page)['visible'] and not mesh(page,'Island sink')['visible']
    step(page, 'Deleted Kitchen island'); pause()
    rows.nth(1).click()
    assert mesh(page)==original
    expect(page.locator('#selection-label')).to_have_text('Kitchen island')
    expect(rows.last).to_have_attribute('data-future','true'); pause()
    rows.last.click(); assert not mesh(page)['visible']; pause(900)
    # Frame a real wall. The camera hook only frames the scene; input still
    # enters through the browser, and mesh bounds prove the edit.
    page.evaluate('qaEditView([7.6,5,8],[7.6,5,0])')
    wall = 'Dark fireplace wall'
    w = mesh(page, wall)
    center=[(a+b)/2 for a,b in zip(w['min'],w['max'])]
    page.evaluate('p=>qaEditView([p[0],p[1]+1,p[2]-6],p)', center)
    xy = page.evaluate('''([p,w])=>{
      for(const dy of [2,1,0,-1,3,-2,-3])for(const dx of [1.5,3,-3,0,3.75,-3.75]){
        const xy=qaProject(p[0]+dx,p[1]+dy,w.min[2]);
        if(document.elementFromPoint(...xy)?.tagName==='CANVAS'&&qaHit(...xy)?.name==='Dark fireplace wall')return xy;
      }
      return null;
    }''',[center,w])
    assert xy, (center,w)
    page.mouse.move(*xy); pause(900)
    page.mouse.dblclick(*xy)
    expect(page.locator('#selection-tools')).to_have_attribute('data-face','true')
    face = page.locator('#selection-label').inner_text()
    assert 'wall' in face.lower(),face
    step(page, f'Selected {face}'); pause()
    page.keyboard.press('ArrowUp')
    assert abs(mesh(page,wall)['min'][2]-w['min'][2]+1/12)<1e-6,(face,w,mesh(page,wall))
    assert mesh(page,wall)['max']==w['max']
    step(page, f'Pushed {face} 1 in'); pause()
    before = rows.all_text_contents()
    eye = page.evaluate('designView().camera')
    page.mouse.move(*xy); page.mouse.down();page.mouse.move(xy[0]+55,xy[1]+15,steps=8);page.mouse.up()
    page.wait_for_function('eye=>JSON.stringify(eye)!==JSON.stringify(designView().camera)', arg=eye)
    assert rows.all_text_contents()==before
    if not demo:
        page.keyboard.press('ArrowDown')
        step(page, f'Pulled {face} 1 in')
        pulled = mesh(page,wall)
        assert pulled['max']==w['max'] and all(abs(a-b)<1e-6 for a,b in zip(pulled['min'],w['min'])), (pulled,w)
        page.keyboard.press('Control+z')
        step(page, f'Pushed {face} 1 in')
    page.keyboard.press('Escape')
    expect(page.locator('#selection-tools')).to_have_attribute('data-face','false')
    page.keyboard.press('Escape');step(page,'Cleared selection')
    rows.get_by_text(f'Pushed {face} 1 in',exact=True).click(); pause()
    assert abs(mesh(page,wall)['min'][2]-w['min'][2]+1/12)<1e-6
    page.keyboard.press('Control+z'); assert mesh(page,wall)==w
    page.keyboard.press('Control+Shift+z'); step(page,f'Pushed {face} 1 in'); pause()
    rows.nth(1).click(); pause()
    assert mesh(page)==original and mesh(page,wall)==w
    assert rows.last.get_attribute('data-future')=='true'
    if demo:
        return
    count=rows.count();click(page,'[data-tab=files]');click(page,'#save');download(page,'#json');click(page,'#load')
    expect(page.locator('#status')).to_have_text('Design loaded.')
    click(page,'[data-tab=history-panel]');assert rows.count()==count;step(page,'Selected Kitchen island')
    page.reload();page.locator('[data-ready=true]').wait_for();click(page,'[data-tab=history-panel]');assert rows.count()==count
    step(page,'Selected Kitchen island')
    click(page, '[data-tab=ace]');page.locator('#ace-request').fill('text');page.keyboard.press('Backspace');assert mesh(page)['visible']
    page.keyboard.press('Tab')
    fixture(page)
    page.evaluate('qaEditView([19,8,-7],[19,22,-14])')
    xy=page.evaluate('''()=>{for(let y=200;y<410;y+=20)for(let x=100;x<900;x+=25)if(document.elementFromPoint(x,y)?.tagName==='CANVAS'&&!qaHit(x,y))return [x,y]}''')
    assert xy
    page.mouse.click(*xy);click(page,'[data-tab=history-panel]');step(page,'Cleared selection')
    assert rows.count()==3,rows.all_text_contents()
    print('PASS desktop: select, 1/12 in moves, delete, wall face, orbit isolation, Escape, History branching, undo/redo, save/load/reload',flush=True)


def ipad(page, output):
    xy=fixture(page)
    original=mesh(page)
    page.touchscreen.tap(*xy)
    tools=page.locator('#selection-tools');expect(tools).to_be_visible()
    tools.get_by_role('button',name='Move right').tap()
    assert abs(mesh(page)['min'][0]-original['min'][0]-1/12)<1e-6
    page.wait_for_timeout(460)
    page.touchscreen.tap(*xy);page.touchscreen.tap(*xy)
    expect(tools).to_have_attribute('data-face','true')
    tools.get_by_role('button',name='Push out').tap()
    assert abs(mesh(page)['max'][1]-original['max'][1]-1/12)<1e-6
    page.locator('[data-tab=history-panel]').tap()
    page.screenshot(path=output)
    tools.get_by_role('button',name='Delete').tap();assert not mesh(page)['visible']
    page.locator('#history-list button').nth(1).tap();assert mesh(page)==original
    print('PASS iPad emulation: tap, arrows, double-tap, push, delete and History tap',flush=True)


def main():
    args=argparse.ArgumentParser();args.add_argument('--record',type=Path);a=args.parse_args()
    output=APP.parent/'build/quick';output.mkdir(parents=True,exist_ok=True)
    with serve(APP) as url,sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chromium',executable_path=os.getenv('QA_CHROMIUM'),args=['--enable-unsafe-swiftshader'])
        ctx,page,errors=open_editor(browser,url, height=900, record=a.record)
        video=page.video
        desktop(page, bool(a.record));assert not errors,errors
        ctx.close()
        if video:
            print(f'DEMO {video.path()}',flush=True)
        else:
            ctx,page,errors=open_editor(browser,url,touch=True)
            ipad(page, output/'select-history-ipad.png');assert not errors,errors
            ctx.close()


if __name__=='__main__': main()
