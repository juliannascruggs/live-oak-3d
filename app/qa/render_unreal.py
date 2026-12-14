"""Cold browser → loopback render API → MacBook Unreal → decoded image and download.
Run with uv run --with playwright --with pillow python3 app/qa/render_unreal.py.
Uses an ephemeral synthetic credential and checks no public listener is needed.
"""
import base64
import hashlib
from io import BytesIO
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PIL import Image, ImageStat
from playwright.sync_api import expect, sync_playwright
from design_tool import ROOT, open_editor, tell

sys.path.insert(0, str(ROOT / 'pipeline'))


def main():
    out = ROOT / 'build/unreal'
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        if '--red' in sys.argv:
            html = (ROOT/'app/index.html').read_text()
            page = browser.new_page()
            page.set_content(html.replace('<script type="module">', '<script type="application/json">'))
            assert page.get_by_role('button',name='Render in Unreal',exact=True,include_hidden=True).count() == 1, 'The editor has no Render in Unreal button'
            print('PASS button is wired into the editor markup')
            return
        from render_service import make_server
        password = secrets.token_urlsafe(24)
        from unreal_endurance import metrics
        maintenance = '--maintenance' in sys.argv
        with make_server(0, hashlib.sha256(password.encode()).digest(), serve_editor=True,
                         maintenance=maintenance) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f'http://127.0.0.1:{server.server_port}'
            try:
                urlopen(Request(url+'/house3d-api/render',data=b'{}',headers={'Content-Type':'application/json'}))
            except HTTPError as exc:
                assert exc.code == 401, exc.code
            else:
                raise AssertionError('Unauthenticated request accepted')
            ctx,page,errors = open_editor(browser,url+'/?qa=1')
            try:
                tell(page,'all floors in walnut','Applied Walnut')
                assert page.evaluate('qaDesign().finishes.floors.key') == 'walnut'
                assert page.evaluate('qaDesign().directEdits.length') == 0
                print('PASS Tell Ace walnut finish in render editor', flush=True)
                page.locator('[data-tab=add]').click()
                page.locator('#object-type').select_option('island')
                page.locator('#object-label').fill('QA Render Island')
                page.locator('#object-form button').click()
                object_id = page.evaluate('qaDesign().objects.at(-1).id')
                checksums = set()
                for label,eye,target in [('kitchen',[3,5.5,-4],[23,4,-6]),('street',[68,19,43],[27,10,-11])]:
                    page.evaluate('([e,t])=>qaEditView(e,t)',[eye,target])
                    page.locator('#viewport').screenshot(path=out/f'render-{label}-web.png')
                    page.locator('[data-tab=files]').click()
                    page.get_by_role('button',name='Render in Unreal',exact=True).click()
                    if page.locator('#render-password').is_visible():
                        page.locator('#render-password').fill(password)
                        page.locator('#render-auth button').click()
                    expect(page.locator('#render-status')).to_have_text('Unreal render ready.',timeout=290_000)
                    img = page.locator('#render-image')
                    expect(img).to_be_visible()
                    data = page.evaluate('async url => {const blob=await (await fetch(url)).blob(); return await new Promise(r=>{const fr=new FileReader();fr.onload=()=>r(fr.result);fr.readAsDataURL(blob)})}',img.get_attribute('src'))
                    raw = base64.b64decode(data.split(',')[1]); checksums.add(hashlib.sha256(raw).hexdigest())
                    im = Image.open(BytesIO(raw)); assert im.format == 'JPEG' and im.width >= 1200 and im.height >= 650
                    assert max(ImageStat.Stat(im).stddev) > 12, 'Blank or nearly flat render'
                    (out/f'render-{label}.jpg').write_bytes(raw)
                    with page.expect_download() as dl: page.locator('#render-download').click()
                    assert Path(dl.value.path()).read_bytes() == raw
                    report = server.job.report
                    assert report['stable_ids'] > 0 and f'object:{object_id}' in report['verified_ids'], report
                    assert all(abs(a-b)<1e-6 for a,b in zip(report['camera']['eye'],eye)), report
                    print(f'PASS {label}: {im.size}, {len(raw):,} bytes, {report["actors"]} actors, island ID verified, download exact',flush=True)
                assert len(checksums)==2 and not errors, errors
                if maintenance:
                    before = metrics()
                    deadline = time.monotonic() + 240
                    while time.monotonic() < deadline:
                        time.sleep(5)
                        try:
                            after = metrics()
                        except (ValueError, subprocess.SubprocessError):
                            continue  # editor is between the clean quit and relaunch
                        if after['pid'] != before['pid'] and after['mirror_mb'] < before['mirror_mb']:
                            break
                    else:
                        raise AssertionError('Idle cleanup did not reclaim project storage and reopen Unreal')
                    page.get_by_role('button',name='Render in Unreal',exact=True).click()
                    expect(page.locator('#render-status')).to_have_text('Unreal render ready.',timeout=290_000)
                    assert server.job.report['mode'] == 'noop', server.job.report
                    assert f'object:{object_id}' in server.job.report['verified_ids']
                    print(f'PASS automatic idle cleanup: {before} → {after}; saved scene rendered without reimport',flush=True)
            finally:
                ctx.close(); server.shutdown()


if __name__ == '__main__': main()
