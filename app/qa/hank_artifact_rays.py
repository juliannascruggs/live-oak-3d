"""Frozen saved-editor sightlines through previously exposed partition caps."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from photo_views import capture
from scene_selector import APP, routes, serve
import argparse


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output',type=Path)
    ap.add_argument('--snapshot',type=Path)
    ap.add_argument('--diagnostic',action='store_true')
    a=ap.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as api, serve(APP) as url:
        b=api.chromium.launch(channel='chrome',args=['--enable-unsafe-swiftshader'])
        c=b.new_context(viewport={'width':1100,'height':780}); routes(c)
        if a.snapshot:
            c.route('**/data/scenes/4513-hank-ave/*.json',lambda r:r.fulfill(path=a.snapshot/r.request.url.split('/')[-1],content_type='application/json'))
        p=c.new_page(); p.goto(url.split('?')[0]+'?scene=4513-hank-ave&qa')
        p.locator('[data-ready=true]').wait_for(timeout=120000); p.locator('#both').click()
        x,z,s=2.2315,-13.7244,72.8649; dx,dz=.48,-.88
        eye=[x+dx*s-dz*s*.47,s*.64,z+dz*s+dx*s*.47]; aim=[x,s*.17,z]
        for name,pos,target in [('hero',eye,aim),('rear',[x-99,20,z-39],[x,13,z],),('street',[42,18,-76],[2,12,-18])]:
            (a.output/f'{name}.png').write_bytes(capture(p,pos,target,46))
        # Check opaque surface ownership at the independently localized pixels,
        # not RGB alone (a tint or hidden partition alone would mask the defect).
        rays='''async ([eye,aim,pixels,mutation])=>{
          const T=await import('three'), c=new T.PerspectiveCamera(46,1100/780,.08,350);
          c.position.set(...eye); c.lookAt(...aim); c.updateMatrixWorld(true);
          const ms=[]; qaScene.traverseVisible(o=>{if(o.isMesh)ms.push(o)});
          return pixels.map(([x,y])=>{
            const r=new T.Raycaster();r.setFromCamera({x:(x+.5)/550-1,y:1-(y+.5)/390},c);
            const h=r.intersectObjects(ms).find(h=>h.object.name!==mutation &&
              !(Array.isArray(h.object.material)?h.object.material[h.face.materialIndex]:h.object.material).transparent);
            const o=h?.object, d=o?.userData; return {x,y,name:o?.name,kind:d?.kind,wall:d?.wall,exterior:!!d?.exterior};
          });
        }'''
        hero=[[777,420],[790,428],[800,434],[749,403],[741,410],[697,415],[701,418],[722,431],[717,433],[669,424]]
        entry=[[686,401],[694,405],[702,407],[708,407],[721,403],[725,404]]
        clean=lambda h:h['exterior'] or h['kind'] in ('roof','roof-wall')
        for pos,target,pixels,mutation in [(eye,aim,hero,'Wall below bay sills'),([x-99,20,z-39],[x,13,z],entry,'Front entry wall to roof')]:
            hits=p.evaluate(rays,[pos,target,pixels,None]); print(hits)
            if not a.diagnostic:
                assert all(map(clean,hits)), hits
                broken=p.evaluate(rays,[pos,target,pixels,mutation])
                assert any(not clean(h) for h in broken), (mutation,broken)


if __name__=='__main__':
    main()
