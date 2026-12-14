"""Exercise D18 through actual editor controls and the private mirror API."""
import argparse
import functools
import json
import os
import threading
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from design_tool import ROOT, Handler, open_editor, click, download, tell, PRODUCT
from design_tool_phase3 import open_tools, point, ids, command, scene


def edit(page, out):
    open_tools(page)
    page.evaluate('qaTop("ground",14,-8,37)')
    page.mouse.click(*point(page,[6,0,-5]))
    assert ids(page)==['floor:room:0:r0_1'], ids(page)
    command(page,'make this walnut','Applied Walnut')
    click(page,'#edit-surfaces summary')
    page.locator('#surface-add [name=w]').fill('60')
    click(page,'#surface-add button')
    command(page,'This is a kitchen island','Labeled: kitchen island')
    tell(page,f'I want this oven instead of the one I have {PRODUCT}/oven.html','Replaced')
    open_tools(page)
    click(page,'#clear-surfaces')
    for xy in scene(page,"const points=[];root.traverse(m=>{if(m.userData.editableWall&&m.userData.surfaceId?.startsWith('mesh:0:')){const b=new T.Box3().setFromObject(m,true),c=b.getCenter(new T.Vector3());if(c.x>26&&c.x<51)points.push([c.x,b.max.y,c.z]);}});return points"):
        page.evaluate('p=>qaTop("ground",p[0],p[2],30)',xy)
        page.mouse.click(*point(page,xy))
        sid=ids(page)
        if len(sid)==1 and sid[0].endswith('/top') and sid[0].startswith('mesh:0:'):
            break
        click(page,'#clear-surfaces')
    else: raise AssertionError('No selectable ground partition')
    click(page,'#surface-delete')
    assert page.evaluate('qaDesign().surfaceOps.at(-1).kind')=='delete'
    page.evaluate('qaTop("ground",9,-6,30)')
    click(page,'[data-tab=files]')
    _, design=download(page,'#json')
    (out/'d18.json').write_bytes(design)
    _, package=download(page,'#unreal')
    (out/'d18.zip').write_bytes(package)
    page.screenshot(path=out/'web.png')
    with zipfile.ZipFile(out/'d18.zip') as snapshot:
        saved = json.loads(design); saved.pop('history', None)
        assert json.loads(snapshot.read('design.json')) == saved
        glb = snapshot.read('design.glb')
        nodes = json.loads(glb[20:20+int.from_bytes(glb[12:16],'little')])['nodes']
        assert all(n.get('extras',{}).get('surfaceId') != sid[0].split('/')[0] for n in nodes)
        assert any(n.get('extras',{}).get('semanticLabel')=='kitchen island' for n in nodes)
    print('PASS D18 browser edits and snapshot')


def main():
    p=argparse.ArgumentParser();p.add_argument('--url');a=p.parse_args()
    out=ROOT/'build/unreal';out.mkdir(parents=True,exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=ROOT/'app')) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        _, page, errors=open_editor(browser,(a.url or f'http://127.0.0.1:{server.server_port}/')+'?qa=1&legacy-surfaces=1')
        edit(page,out)
        assert not errors, errors


if __name__=='__main__': main()
