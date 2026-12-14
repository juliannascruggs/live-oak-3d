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


def run(out, quick=False):
    edits = ['shell', 'shell', 'shell', 'shell'] if quick else [
        'add', 'move', 'delete', 'finish', 'shell', 'add',
        'shell', 'finish', 'shell', 'move', 'delete', 'shell',
    ]
    out.mkdir(parents=True, exist_ok=False)
    password = secrets.token_urlsafe(24)
    with make_server(0,hashlib.sha256(password.encode()).digest(),serve_editor=True) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            context, page, errors = open_editor(browser,f'http://127.0.0.1:{server.server_port}/?qa=1&legacy-surfaces=1')
            for i, label in enumerate(['warmup', *edits]):
                start = time.monotonic()
                expected_id = removed = None
                if label == 'add':
                    click(page,'[data-tab=add]')
                    page.locator('#object-type').select_option('island')
                    page.locator('#object-label').fill(f'Endurance island {i}')
                    click(page,'#object-form button')
                    expected_id = page.evaluate('qaDesign().objects.at(-1).id')
                elif label == 'move':
                    click(page,'[data-tab=add]')
                    expected_id = page.evaluate('qaDesign().objects.at(-1).id')
                    page.locator('#object-list').select_option(expected_id)
                    page.get_by_role('button', name='Move right').click()
                    assert page.evaluate('qaDesign().directEdits.at(-1).kind') == 'move'
                elif label == 'delete':
                    click(page,'[data-tab=add]')
                    removed = page.evaluate('qaDesign().objects.at(-1).id')
                    page.locator('#object-list').select_option(removed)
                    click(page,'#delete')
                    assert not page.evaluate('qaDesign().objects.length')
                elif label == 'finish':
                    material = 'walnut' if i == 4 else 'terrazzo'
                    tell(page,f'all floors in {material}',f'Applied {material.title()}')
                elif label == 'shell':
                    wall(page)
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
                if removed is not None:
                    assert 'object:'+removed not in report['verified_ids'], report
                if i:
                    assert report['mode']=='delta', report
                    if label=='shell':
                        assert report['removed'] + report['imported_meshes'] > 0, report
                        assert report['imported_meshes'] < report['actors'] * .1, report
                    if label in ('move','delete'):
                        assert report['imported_meshes']==0, report
                    if label=='move':
                        assert report['moved']>0, report
            context.close()
        finally:
            server.shutdown()
    rows = [json.loads(line) for line in (out/'results.jsonl').read_text().splitlines()][1:]
    assert len(rows)==len(edits)
    assert len({r['pid'] for r in rows})==1, 'Editor restarted during endurance run'
    for key in ('rss_mb','mirror_mb'):
        peak = max(r[key] for r in rows)
        growth = (peak/rows[0][key]-1)*100
        print(f'{key}: {rows[0][key]} → {rows[-1][key]}, peak {peak} ({growth:+.1f}%)', flush=True)
        assert growth<20, f'{key} peaked {growth:.1f}% above render 1'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--quick', action='store_true', help='Four shell-only measured renders')
    args = parser.parse_args()
    run(args.out, args.quick)
