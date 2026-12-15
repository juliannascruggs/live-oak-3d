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
    parser.add_argument('--snapshots',type=Path,help='Override saved scene data for a local comparison')
    parser.add_argument('--output',type=Path,default=ROOT/'build/quick')
    parser.add_argument('--scenes',nargs='+', choices=['hank','banister','herndon'], default=['hank','banister'])
    parser.add_argument('--render-only',action='store_true',help='Capture previews without claiming shell acceptance')
    args=parser.parse_args()
    snapshots=args.snapshots.resolve() if args.snapshots else APP/'data/scenes'
    args.output.mkdir(parents=True,exist_ok=True)
    # Temporary ratchets for saved permit scenes; a passing ratchet does not
    # mean the strict (zero-leak) enclosure check passed.
    budgets={'4513-hank-ave':29,'4700-banister-ln':31640}
    failed=[]
    with sync_playwright() as api, serve(APP) as url:
        browser=api.chromium.launch(channel='chromium',args=['--enable-unsafe-swiftshader'])
        scenes={'hank':('4513-hank-ave',[.48,-.88]),'banister':('4700-banister-ln',[.44,.90]),
                'herndon':('803-herndon-ln',None)}
        for name in args.scenes:
            scene,front=scenes[name]
            if front is None:
                x,y=json.loads((snapshots/scene/'house.json').read_text())['orientation']['frontVector']
                front=[x,-y]
            context=browser.new_context(viewport={'width':1100,'height':780}); routes(context)
            if args.snapshots:
                for asset in ('house','site','facades'):
                    path=snapshots/scene/f'{asset}.json'
                    context.route(f'**/data/{asset}.json',lambda req,*,path=path: req.fulfill(
                        path=path,content_type='application/json'))
            page=context.new_page(); errors=[]; page.on('pageerror',lambda err:errors.append(str(err)))
            query='gen=1' if args.snapshots else f'scene={scene}'
            page.goto(f"{url.split('?')[0]}?{query}&qa")
            expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=120000)
            page.locator('#both').click()
            info=page.evaluate('''async () => { const T=await import('three'),s=qaScene,
                floor=new T.Box3().setFromObject(s.getObjectByName('floor0')),
                roof=s.getObjectByName('roof'), terrain=s.getObjectByName('LiDAR terrain');
                return {center:floor.getCenter(new T.Vector3()).toArray(),terrain:terrain?.userData.src ?? null,
                terrainVisible:terrain?.visible===true&&terrain.geometry.index.count>0,
                span:Math.max(floor.max.x-floor.min.x,floor.max.z-floor.min.z),
                roofs:roof.children.filter(o=>o.userData.kind==='roof').length,
                closures:roof.children.filter(o=>o.userData.kind==='roof-wall').length}; }''')
            assert info['terrainVisible'] and info['terrain'], f'{scene}: real terrain missing from editor scene'
            x,_,z=info['center']; span=info['span']; dx,dz=front
            if not args.snapshots:
                expect(page.locator('.edition')).to_contain_text('GRADE ESTIMATED FROM TERRAIN')
                guide=page.locator('#parcel-guide')
                expect(guide).to_have_attribute('aria-pressed','false')
                guide.click()
                expect(guide).to_have_attribute('aria-pressed','true')
                guide.click()
                expect(guide).to_have_attribute('aria-pressed','false')
            for side, (a,b) in {'lot':(dx,dz), 'rear':(-dx,-dz)}.items():
                (args.output/f'{side}-{name}.png').write_bytes(capture(page,[x+a*span*1.3-b*span*.47,span*.62,z+b*span*1.3+a*span*.47],[x,span*.12,z],46))
            elevation=Image.open(BytesIO(capture(page,[x+dx*320,15,z+dz*320],[x,15,z],max(11,span/6.3)))).convert('RGB')
            # The internal comparison is diagnostic only: the screenshot is a
            # long-lens view, not a scale-calibrated elevation overlay.
            sheetpath=ROOT/'build/roof-source'/('hank-5.png' if name=='hank' else 'banister-10.png')
            if name!='herndon' and sheetpath.exists():
                sheet=Image.open(sheetpath).convert('RGB'); sheet=sheet.crop((int(sheet.width*(.44 if name=='hank' else .34)),0,int(sheet.width*.92),int(sheet.height*.46)))
                sheet.thumbnail((550,390)); elevation.thumbnail((550,390))
                board=Image.new('RGB',(1100,428),'white'); board.paste(sheet,(0,26)); board.paste(elevation,(550,26)); dr=ImageDraw.Draw(board)
                dr.text((8,5),'Permit elevation crop',fill='black'); dr.text((558,5),'Editor preview (not calibrated)',fill='black')
                board.save(args.output/f'roof-check-{name}.jpg',quality=92)
            assert not errors, errors
            print(name,info,flush=True)
            context.close()
    if args.render_only:
        return
    for name in args.scenes:
        scene,_=scenes[name]
        budget=budgets.get(scene,0)
        scan=subprocess.run(['node',str(ROOT/'pipeline/check_shell.mjs'),str(snapshots/scene),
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
