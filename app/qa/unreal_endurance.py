"""12 real Studio → Unreal renders. Use only on a backed-up designated test mirror."""
import argparse
import base64
import hashlib
from io import BytesIO
import json
import secrets
import sys
import threading
import time
from pathlib import Path

from PIL import Image, ImageStat
from playwright.sync_api import expect, sync_playwright
from design_tool import ROOT, click, open_editor, tell
from design_tool_phase3 import open_tools, point, ids, scene

sys.path.insert(0, str(ROOT/'pipeline'))
from render_service import make_server
from ue_sync import ssh


def metrics():
    fields = ssh('''pid=$(/usr/bin/pgrep -f '^/[^[:cntrl:]]*/MacOS/UnrealEditor [^[:cntrl:]]*LiveOak[.]uproject') &&
      printf '%s ' "$pid" && /bin/ps -p "$pid" -o rss= &&
      du -sk "$HOME/AceUnreal/LiveOak/Content/DesignStudio/Mirror"''').decode().split()
    return dict(pid=int(fields[0]), rss_mb=round(int(fields[1])/1024,2), mirror_mb=round(int(fields[2])/1024,2))


def wall(page):
    open_tools(page)
    click(page,'#clear-surfaces')
    points = scene(page,"const p=[]; root.traverse(m=>{if(m.userData.editableWall&&m.userData.surfaceId?.startsWith('mesh:0:')){const b=new T.Box3().setFromObject(m,true),c=b.getCenter(new T.Vector3());if(c.x>26&&c.x<51)p.push([c.x,b.max.y,c.z]);}});return p")
    for xy in points:
        page.evaluate('p=>qaTop("ground",p[0],p[2],30)',xy)
        page.mouse.click(*point(page,xy))
        sid = ids(page)
        if len(sid)==1 and sid[0].endswith('/top') and sid[0].startswith('mesh:0:'):
            click(page,'#surface-delete')
            assert page.evaluate('qaDesign().surfaceOps.at(-1).kind')=='delete'
            return
        click(page,'#clear-surfaces')
    raise AssertionError('No partition selected')


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    password = secrets.token_urlsafe(24)
    with make_server(0,hashlib.sha256(password.encode()).digest(),serve_editor=True) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            context, page, errors = open_editor(browser,f'http://127.0.0.1:{server.server_port}/?qa=1&legacy-surfaces=1')
            for i in range(13):
                start = time.monotonic()
                expected_id = None
                if i in (1,5,9):
                    click(page,'[data-tab=add]')
                    page.locator('#object-type').select_option('island')
                    page.locator('#object-label').fill(f'Endurance island {i}')
                    click(page,'#object-form button')
                    expected_id = page.evaluate('qaDesign().objects.at(-1).id')
                    label = 'add'
                elif i in (2,6,10):
                    click(page,'[data-tab=add]')
                    expected_id = page.evaluate('qaDesign().objects.at(-1).id')
                    page.locator('#object-list').select_option(expected_id)
                    page.get_by_role('button', name='Move right').click()
                    assert page.evaluate('qaDesign().directEdits.at(-1).kind') == 'move'
                    label = 'move'
                elif i in (3,7):
                    click(page,'[data-tab=add]')
                    page.locator('#object-list').select_option(page.evaluate('qaDesign().objects.at(-1).id'))
                    click(page,'#delete')
                    assert not page.evaluate('qaDesign().objects.length')
                    label = 'delete'
                elif i in (4,8):
                    material = 'walnut' if i == 4 else 'terrazzo'
                    tell(page,f'all floors in {material}',f'Applied {material.title()}')
                    label = 'finish'
                elif i in (11,12):
                    wall(page)
                    label = 'shell'
                else:
                    label = 'warmup'
                page.evaluate('([e,t])=>qaEditView(e,t)',[[3,5.5,-4],[23,4,-6]])
                click(page,'[data-tab=files]')
                page.get_by_role('button',name='Render in Unreal',exact=True).click()
                if page.locator('#render-password').is_visible():
                    page.locator('#render-password').fill(password)
                    click(page,'#render-auth button')
                expect(page.locator('#render-status')).to_have_text('Unreal render ready.', timeout=289_000)
                image = page.locator('#render-image')
                src = image.get_attribute('src')
                data = page.evaluate('async u=>{const b=await(await fetch(u)).blob();return await new Promise(r=>{const x=new FileReader();x.onload=()=>r(x.result);x.readAsDataURL(b);});}', src)
                raw = base64.b64decode(data.split(',',1)[1])
                with Image.open(BytesIO(raw)) as im:
                    assert im.format=='JPEG' and im.width>=1200 and max(ImageStat.Stat(im).stddev)>12
                (out/f'{i:02d}-{label}.jpg').write_bytes(raw)
                report = server.job.report
                row = dict(n=i, edit=label, seconds=round(time.monotonic()-start,2), **metrics(), **report)
                with (out/'results.jsonl').open('a') as log:
                    log.write(json.dumps(row)+'\n')
                print(json.dumps({k:v for k,v in row.items() if k not in ('revision','camera','verified_ids')}), flush=True)
                assert not errors, errors
                if expected_id:
                    assert 'object:'+expected_id in report['verified_ids'], report
                if i:
                    assert report['mode']==('full' if label=='shell' else 'delta'), report
                    if label in ('move','delete'):
                        assert report['imported_meshes']==0, report
                    if label=='move':
                        assert report['moved']>0, report
            context.close()
        finally:
            server.shutdown()
    rows = [json.loads(line) for line in (out/'results.jsonl').read_text().splitlines()][1:]
    assert len(rows)==12
    assert len({r['pid'] for r in rows})==1, 'Editor restarted during endurance run'
    for key in ('rss_mb','mirror_mb'):
        growth = (rows[-1][key]/rows[0][key]-1)*100
        print(f'{key}: {rows[0][key]} → {rows[-1][key]}, {growth:+.1f}%', flush=True)
        assert growth<20, f'{key} grew {growth:.1f}%'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    run(parser.parse_args().out)
