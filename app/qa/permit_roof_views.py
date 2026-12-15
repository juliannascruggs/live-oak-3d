"""Capture local permit roof previews from the same generated editor used by saved scenes."""
from io import BytesIO
from pathlib import Path
import argparse
import json
import subprocess
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright, expect
from photo_views import capture
from scene_selector import ROOT, routes, serve, APP


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshots',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=ROOT/'build/quick')
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    # Temporary ratchets for saved permit scenes; a passing ratchet does not
    # mean the strict (zero-leak) enclosure check passed.
    budgets={'4513-hank-ave':136,'4700-banister-ln':31640}
    failed=[]
    with sync_playwright() as api, serve(APP) as url:
        browser=api.chromium.launch(channel='chromium',args=['--enable-unsafe-swiftshader'])
        for scene, name, front in [('4513-hank-ave','hank',[.48,-.88]),('4700-banister-ln','banister',[.44,.90])]:
            context=browser.new_context(viewport={'width':1100,'height':780}); routes(context)
            context.route(f'**/data/scenes/{scene}/*.json', lambda req: req.fulfill(
                path=args.snapshots/scene/req.request.url.split('/')[-1],content_type='application/json'))
            page=context.new_page(); errors=[]; page.on('pageerror',lambda err:errors.append(str(err)))
            page.goto(f"{url.split('?')[0]}?scene={scene}&qa")
            expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=120000)
            page.locator('#both').click()
            info=page.evaluate('''async () => { const T=await import('three'),s=qaScene,
                floor=new T.Box3().setFromObject(s.getObjectByName('floor0')),
                roof=s.getObjectByName('roof'); return {center:floor.getCenter(new T.Vector3()).toArray(),
                span:Math.max(floor.max.x-floor.min.x,floor.max.z-floor.min.z),
                roofs:roof.children.filter(o=>o.userData.kind==='roof').length,
                closures:roof.children.filter(o=>o.userData.kind==='roof-wall').length}; }''')
            x,_,z=info['center']; span=info['span']; dx,dz=front
            (args.output/f'lot-{name}.png').write_bytes(capture(page,[x+dx*span-dz*span*.47,span*.64,z+dz*span+dx*span*.47],[x,span*.17,z],46))
            elevation=Image.open(BytesIO(capture(page,[x+dx*320,15,z+dz*320],[x,15,z],max(11,span/6.3)))).convert('RGB')
            # The internal comparison is diagnostic only: the screenshot is a
            # long-lens view, not a scale-calibrated elevation overlay.
            sheetpath=ROOT/'build/roof-source'/('hank-5.png' if name=='hank' else 'banister-10.png')
            if sheetpath.exists():
                sheet=Image.open(sheetpath).convert('RGB'); sheet=sheet.crop((int(sheet.width*(.44 if name=='hank' else .34)),0,int(sheet.width*.92),int(sheet.height*.46)))
                sheet.thumbnail((550,390)); elevation.thumbnail((550,390))
                board=Image.new('RGB',(1100,428),'white'); board.paste(sheet,(0,26)); board.paste(elevation,(550,26)); dr=ImageDraw.Draw(board)
                dr.text((8,5),'Permit elevation crop',fill='black'); dr.text((558,5),'Editor preview (not calibrated)',fill='black')
                board.save(args.output/f'roof-check-{name}.jpg',quality=92)
            assert not errors, errors
            print(name,info,flush=True)
            context.close()
    for scene, budget in budgets.items():
        scan=subprocess.run(['node',str(ROOT/'pipeline/check_shell.mjs'),str(args.snapshots/scene),
                             '--max-leaks',str(budget)],capture_output=True,text=True,timeout=180)
        (args.output/f'shell-{scene}.json').write_text(scan.stdout)
        if scan.returncode:
            failed.append(scene)
        if scan.stdout:
            report=json.loads(scan.stdout)
            print(f"{scene}: {report['leaks']} sampled sightlines (baseline {budget}; strict {report['status']})",flush=True)
        if scan.stderr:
            print(scan.stderr,flush=True)
    if failed:
        raise SystemExit(f'Exterior sightline check regressed or unscored: {failed}')


if __name__ == '__main__':
    main()
