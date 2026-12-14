"""Render street views and verify the exterior evidence is present in the studio scene."""
import argparse
import json
from pathlib import Path
from walkable_browser import ROOT, serve, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--app', default=ROOT/'app', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    data = json.loads((out/'house.json').read_text())
    fl = data['floors'][0]
    x,y = zip(*fl['outline'])
    cx,cy=(max(x)+min(x))/2,(max(y)+min(y))/2
    span=max(max(x)-min(x),max(y)-min(y))
    fx,fy = data['orientation']['frontVector']
    with sync_playwright() as playwright, serve(args.app) as url:
        with playwright.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader']) as browser:
            page = browser.new_page(viewport={'width':1220,'height':880})
            page.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**',lambda route:route.fulfill(path=ROOT/'build/node_modules/three'/route.request.url.split('@0.169.0/',1)[1],content_type='text/javascript'))
            page.route('**/data/build.js',lambda route:route.fulfill(path=ROOT/'pipeline/build.js',content_type='text/javascript'))
            for name in ('house','site','facades'):
                page.route(f'**/data/{name}.json',lambda route,request,name=name:route.fulfill(path=out/f'{name}.json',content_type='application/json'))
            page.goto(url+'&gen=1')
            page.wait_for_function('document.querySelector("[data-ready=true]")',timeout=30000)
            metrics = page.evaluate('''()=>{const counts={};qaScene.traverse(m=>{if(!m.isMesh||!m.userData.src)return;const k=m.userData.zone?'sourcedWallFinish':m.userData.kind;if(k)counts[k]=(counts[k]||0)+1});return counts}''')
            assert all(metrics.get(k) for k in ('sourcedWallFinish','lot','driveway')),metrics
            (out/'exterior-scene.json').write_text(json.dumps(metrics,indent=2)+'\n')
            for label,sign in [('street',1),('yard',-1)]:
                for side in [-1,1]:
                    d=span*.85; off=side*.39*span
                    eye=[cx+sign*fx*d-fy*off,20,-(cy+sign*fy*d+fx*off)]
                    target=[cx+sign*fx*span*.12,8,-(cy+sign*fy*span*.12)]
                    page.evaluate('([eye,target])=>qaExteriorView(eye,target,51)',[eye,target])
                    page.locator('#viewport canvas').screenshot(path=out/f'{label}-{side}.png')
            print(json.dumps(metrics))


if __name__=='__main__':
    main()
