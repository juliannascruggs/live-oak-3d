"""Cold browser check for real terrain, draped lot boundary, and editable house."""
import argparse
from playwright.sync_api import expect, sync_playwright
from scene_selector import routes, OUT


def main():
    p=argparse.ArgumentParser();p.add_argument('--url',default='http://127.0.0.1:8877/');args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as browser_api:
        browser=browser_api.chromium.launch(channel='chromium',args=['--enable-unsafe-swiftshader'])
        context=browser.new_context(viewport={'width':1440,'height':900});routes(context)
        page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        for address in ('4513-hank-ave','4700-banister-ln','900-w-live-oak-st'):
            page.goto(f'{args.url}?scene={address}&qa');expect(page.locator('body')).to_have_attribute('data-ready','true',timeout=45000)
            meshes=page.evaluate('''async () => {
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
              return {terrain:ground.geometry.attributes.position.count,lot:p.count,drapeError:max,house:scene.getObjectByName('floor0').children.length};
            }''')
            if address.startswith('900-'):
                assert meshes is None, meshes
                continue
            expect(page.locator('.edition')).to_contain_text('GRADE UNVERIFIED')
            assert meshes and meshes['house']>20 and meshes['terrain']>3000 and meshes['lot']>500 and meshes['drapeError']<.001,meshes
            assert not errors,errors
            print(address,meshes,flush=True)
            page.screenshot(path=OUT/f'{address}-lot-editor.jpg',type='jpeg',quality=90,timeout=15000)
        print('Live Oak still uses its original site path')


if __name__=='__main__':
    main()
