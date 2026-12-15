"""Cold browser check for real terrain, draped lot boundary, and editable house."""
import argparse
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from scene_selector import routes, OUT


def main():
    p=argparse.ArgumentParser();p.add_argument('--url',default='http://127.0.0.1:8877/');p.add_argument('--snapshots',type=Path);args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as browser_api:
        browser=browser_api.chromium.launch(channel='chromium',args=['--enable-unsafe-swiftshader'])
        context=browser.new_context(viewport={'width':1440,'height':900});routes(context)
        page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        for address in ('4513-hank-ave','4700-banister-ln','900-w-live-oak-st'):
            if args.snapshots and not address.startswith('900-'):
                page.route(f'**/data/scenes/{address}/*.json',lambda r: r.fulfill(
                    path=args.snapshots/address/r.request.url.rsplit('/',1)[1],content_type='application/json'))
            page.goto(f'{args.url}?scene={address}&qa');expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=45000)
            grade_probe='''async () => {
              const scene=window.qaScene;
              const ground=scene.getObjectByName('LiDAR terrain'),line=scene.getObjectByName('Mapped property line');
              if(!ground||!line)return null;
              const T=await import('three'),p=line.geometry.attributes.position;
              const ray=new T.Raycaster(),down=new T.Vector3(0,-1,0);
              let max=0;
              for(let i=0;i<p.count;i+=12){
                const at=line.localToWorld(new T.Vector3().fromBufferAttribute(p,i));
                ray.set(new T.Vector3(at.x,50,at.z),down);
                const hit=ray.intersectObject(ground)[0];if(!hit)throw Error('Lot line misses the terrain');
                max=Math.max(max,Math.abs(at.y-hit.point.y-.10));
              }
              const base=scene.getObjectByName('Terrain-contact foundation preview');
              let gap=0,burial=0;
              if(base){
                const pos=base.geometry.attributes.position;
                for(let i=0;i<pos.count;i+=2){
                  const a=base.localToWorld(new T.Vector3().fromBufferAttribute(pos,i));
                  const b=base.localToWorld(new T.Vector3().fromBufferAttribute(pos,(i+2)%pos.count));
                  for(const f of [0,.25,.5,.75]){
                    const v=a.clone().lerp(b,f);ray.set(new T.Vector3(v.x,v.y+100,v.z),down);
                    const hit=ray.intersectObject(ground)[0];if(!hit)throw Error('Foundation misses the terrain');
                    const e=v.y-hit.point.y;gap=Math.max(gap,e);burial=Math.max(burial,-e);
                  }
                }
              }
              return {terrain:ground.geometry.attributes.position.count,lot:p.count,drapeError:max,house:scene.getObjectByName('floor0').children.length,
                      foundation:!!base,gapIn:12*gap,burialIn:12*burial};
            }'''
            meshes=page.evaluate(grade_probe)
            guide=page.locator('#parcel-guide')
            if address.startswith('900-'):
                assert meshes is None, meshes
                expect(guide).to_be_hidden()
                continue
            expect(guide).to_have_attribute('aria-pressed','false')
            visible="qaScene.getObjectByName('Mapped property line').visible"
            assert not page.evaluate(visible), 'Lot line leaks into the default view'
            guide.click()
            expect(guide).to_have_attribute('aria-pressed','true')
            assert page.evaluate(visible), 'Lot line must still be available for inspection'
            guide.click()
            assert not page.evaluate(visible), 'Lot line did not turn off'
            expect(page.locator('.edition')).to_contain_text('GRADE ESTIMATED FROM TERRAIN' if args.snapshots else 'GRADE UNVERIFIED')
            if args.snapshots:
                assert meshes['foundation'] and max(meshes['gapIn'],meshes['burialIn'])<=1,meshes
                page.evaluate("window.qaScene.getObjectByName('Terrain-contact foundation preview').position.z += .5")
                # A deliberately lifted foundation must be caught by the same rendered-mesh test.
                assert page.evaluate(grade_probe)['gapIn']>1
                page.evaluate("window.qaScene.getObjectByName('Terrain-contact foundation preview').position.z -= .5")
            assert meshes and meshes['house']>20 and meshes['terrain']>3000 and meshes['lot']>500 and meshes['drapeError']<.001,meshes
            assert not errors,errors
            print(address,meshes,flush=True)
            page.screenshot(path=OUT/f'{address}-lot-editor.jpg',type='jpeg',quality=90,timeout=15000)
        print('Live Oak still uses its original site path')


if __name__=='__main__':
    main()
