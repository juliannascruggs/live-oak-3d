"""D14–D17 browser acceptance on the default house and unrelated pipeline fixture."""
import functools
import io
import json
import os
import struct
import threading
import zipfile
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from design_tool import ROOT, OUT, Handler, open_editor, click, download

TAB = '[data-tab=edit-surfaces]'
ROWS = '#selected-surfaces li'


def ids(page):
    return page.locator(ROWS).evaluate_all('(rows)=>rows.map(r=>r.dataset.surfaceId)')


def point(page, p):
    return page.evaluate('p=>qaProject(...p)', p)


def command(page, text, outcome):
    page.locator('#surface-text').fill(text)
    click(page, '#surface-command button')
    expect(page.locator('#surface-result')).to_contain_text(outcome)


def scene(page, script, value=None):
    return page.evaluate('''async ([script,value])=>{
      const T=await import('three');const root=qaScene.children.find(n=>n.userData.sourceUnits==='feet');
      return Function('T','root','value',script)(T,root,value);
    }''', [script, value])


def open_tools(page):
    click(page, TAB)
    page.locator('canvas').scroll_into_view_if_needed()


def desktop(browser, url):
    ctx, page, errors = open_editor(browser, url)
    assert page.locator(TAB).count() == 1, 'D14: no surface edit mode'
    open_tools(page)
    page.evaluate('qaTop("ground",50,-6,40)')
    # Drag across three real room-floor polygons; walls under the cursor may also be picked.
    a,b,c = [point(page, p) for p in [[48,0,-7],[56,0,-7],[56,0,-3]]]
    page.mouse.move(*a); page.mouse.down(); page.mouse.move(*b, steps=15); page.mouse.move(*c, steps=12); page.mouse.up()
    selected = ids(page)
    assert {i for i in selected if i.startswith('floor:')} == {'floor:room:0:r0_3','floor:room:0:r0_4','floor:room:0:r0_5'}, selected
    expect(page.locator('#surface-delete')).to_be_enabled()
    page.screenshot(path=OUT/'phase3-desktop-selection.png')
    assert not errors, errors
    ctx.close()
    print('PASS D14 mouse drag across exactly three room-floor IDs; screenshot saved', flush=True)


def touch(browser, url):
    ctx, page, errors = open_editor(browser, url+'&gen=1', touch=True)
    page.evaluate('''() => { window.webkitSpeechRecognition=class {
      constructor(){window.testSpeech=this;}
      start(){} stop(){this.onend?.();} abort(){this.onend?.();}
    }; window.SpeechRecognition=window.webkitSpeechRecognition; }''')
    open_tools(page)
    page.evaluate('qaTop("ground",14,-8,37)')
    canvas = page.locator('canvas')
    a,b,c = [point(page,p) for p in [[6,0,-5],[19,0,-5],[20,0,-13]]]
    page.touchscreen.tap(*a); page.touchscreen.tap(*b); page.touchscreen.tap(*c)
    assert set(ids(page)) == {'floor:room:0:r1','floor:room:0:r2','floor:room:0:r3'}, ids(page)
    page.screenshot(path=OUT/'phase3-ipad-selection.png')
    click(page,'#clear-surfaces'); click(page,'#select-area')
    session=ctx.new_cdp_session(page)
    for kind, pos in [('touchStart',a),('touchMove',c),('touchEnd',None)]:
        session.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if pos is None else [{'x':pos[0],'y':pos[1]}]})
    assert {i for i in ids(page) if i.startswith('floor:')} == {'floor:room:0:r1','floor:room:0:r2','floor:room:0:r3'}, ids(page)
    click(page,'#select-area'); click(page,'#clear-surfaces'); canvas.scroll_into_view_if_needed()
    page.touchscreen.tap(*point(page,[6,0,-5]))
    click(page,'#surface-mic'); expect(page.locator('#surface-mic')).to_have_text('Stop listening')
    page.evaluate('''()=>{testSpeech.onresult({resultIndex:0,results:[[{transcript:'make this walnut'}]]});testSpeech.onend();}''')
    expect(page.locator('#surface-text')).to_have_value('make this walnut')
    expect(page.locator('#surface-mic')).to_have_text('Speak command')
    click(page,'#surface-command button')
    expect(page.locator('#surface-result')).to_contain_text('Applied Walnut')
    walnut = scene(page,"return root.getObjectByName('Surface design edits').children.filter(n=>n.children[0].material.name==='Walnut').map(n=>n.userData.surfaceId)")
    assert walnut == ['floor:room:0:r1'], walnut
    click(page,'#surface-mic'); page.evaluate("()=>testSpeech.onerror({error:'not-allowed'})")
    expect(page.locator('#surface-result')).to_contain_text('permission was denied')
    command(page, 'match the original photo', 'Try naming one object')
    expect(page.locator('#surface-text')).to_have_value('match the original photo')
    assert not page.evaluate('qaDesign().requests')
    page.evaluate('window.SpeechRecognition = window.webkitSpeechRecognition = undefined')
    ctx.grant_permissions(['microphone'])
    click(page, '#surface-mic')
    expect(page.locator('#surface-mic')).to_have_text('Stop recording')
    # Wait for the browser's fake microphone to deliver at least one audio packet.
    page.wait_for_timeout(500)
    click(page, '#surface-mic')
    expect(page.locator('#surface-result')).to_contain_text('Nothing was sent')
    filename, recording = download(page, '#surface-audio')
    assert recording.startswith(b'\x1a\x45\xdf\xa3') and len(recording) > 256
    assert filename in page.evaluate('qaDesign().requests.at(-1).text')
    assert 'floor:room:0:r1' in page.evaluate('qaDesign().requests.at(-1).reason')
    assert not errors, errors
    ctx.close()
    print('PASS D14 iPad taps + area drag; D17 recognition callback, scoped finish and denial', flush=True)


def edit(browser,url):
    ctx,page,errors=open_editor(browser,url+'&gen=1')
    open_tools(page)
    page.evaluate('qaTop("ground",14,-8,37)')
    # Select the existing straight partition in the fixture via its top edge.
    coords=scene(page,"let p;root.traverse(m=>{if(m.userData.wall==='w6'&&m.userData.editableWall){const b=new T.Box3().setFromObject(m,true);const c=b.getCenter(new T.Vector3());p=[c.x,b.max.y,c.z];}});return p")
    page.mouse.click(*point(page,coords)); selected=ids(page)
    assert len(selected)==1 and selected[0].endswith('/top'), selected
    target=selected[0].split('/')[0]
    ray="const r=new T.Raycaster(new T.Vector3(value[0],value[1],value[2]+1),new T.Vector3(0,0,-1),0,2); return r.intersectObject(root,true).filter(h=>{let n=h.object;while(n){if(!n.visible)return false;if(n.userData.surfaceId===value[3])return true;n=n.parent;}return false;}).length"
    assert scene(page,ray,[coords[0],4,coords[2],target])>0
    click(page,'#surface-delete'); assert scene(page,ray,[coords[0],4,coords[2],target])==0
    click(page,'#surface-undo'); assert scene(page,ray,[coords[0],4,coords[2],target])>0
    click(page,'[data-tab=ace]')
    page.locator('#ace-request').fill('add a door here 36 inches'); click(page,'#ace-submit')
    expect(page.locator('#ace-result')).to_contain_text('Cut a 36 × 80 in opening')
    assert scene(page,ray,[coords[0],4,coords[2],target])==0
    assert scene(page,ray,[coords[0]+1.6,4,coords[2],target])>0
    assert scene(page,ray,[coords[0],7.5,coords[2],target])>0
    open_tools(page); click(page,'#surface-undo'); assert scene(page,ray,[coords[0],4,coords[2],target])>0
    click(page,'#surface-redo'); assert scene(page,ray,[coords[0],4,coords[2],target])==0
    click(page,'#clear-surfaces');page.locator('canvas').scroll_into_view_if_needed();page.mouse.click(*point(page,[6,0,-5]))
    click(page,'#edit-surfaces summary')
    page.locator('#surface-add [name=w]').fill('60')
    click(page,'#surface-add button');expect(page.locator('#surface-result')).to_contain_text('Added box · 60 × 24 × 36')
    assert len(ids(page))==1 and ids(page)[0].startswith('added:')
    box_id=ids(page)[0]
    command(page,'This is a kitchen island','Labeled: kitchen island')
    expect(page.locator(ROWS)).to_contain_text('kitchen island')
    measurements=scene(page,"const m=root.getObjectByName('Stone island top');return [m.geometry.parameters.width,m.geometry.parameters.depth,m.material.name]")
    assert abs(measurements[0]*12-62)<.01 and abs(measurements[1]*12-26)<.01 and measurements[2]=='Marble',measurements
    command(page,'move this 12 inches east','Moved the selection')
    _, lines=download(page,'#surface-labels');assert json.loads(lines)['surfaceId']==box_id
    page.screenshot(path=OUT/'phase3-desktop-label.png')
    click(page,'[data-tab=files]'); _,raw=download(page,'#json')
    assert [o['kind'] for o in json.loads(raw)['surfaceOps']]==['opening','add','label','move']
    _,package=download(page,'#unreal')
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        glb=z.read('design.glb'); model=json.loads(glb[20:20+struct.unpack_from('<I',glb,12)[0]])
        assert any(n.get('extras',{}).get('semanticLabel')=='kitchen island' for n in model['nodes'])
        assert [n for n in model['nodes'] if n.get('extras',{}).get('surfaceId')==target][0]['name']=='Interior wall'
        assert not any(n.get('extras',{}).get('wall')=='w6' and n.get('extras',{}).get('surfaceId')==target for n in model['nodes'])
        assert json.loads(z.read('design.json'))['surfaceOps']==json.loads(raw)['surfaceOps']
        assert json.loads(z.read('app/data/labels.jsonl'))['surfaceId']==box_id
    clean,restored,errs=open_editor(browser,url+'&gen=1');click(restored,'[data-tab=files]')
    restored.locator('#json-file').set_input_files({'name':'phase3.json','mimeType':'application/json','buffer':raw})
    expect(restored.locator('#status')).to_contain_text('Design loaded')
    assert scene(restored,ray,[coords[0],4,coords[2],target])==0
    assert scene(restored,"const m=root.getObjectByName('Stone island top');return m.parent.parent.userData.surfaceId")==box_id
    assert not errors and not errs,(errors,errs)
    clean.close();ctx.close()
    print('PASS D15 geometry rays/undo/redo and D16 island mesh + training download; clean import and Unreal export',flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=ROOT/'app')) as srv:
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        url=f'http://127.0.0.1:{srv.server_port}/?qa=1&legacy-surfaces=1'
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',
                   '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
            desktop(browser,url)
            touch(browser,url)
            edit(browser,url)
            browser.close()


if __name__=='__main__':
    main()
