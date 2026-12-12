"""Fast geometry probes on the default editor, before legacy release checks."""
import json
from pathlib import Path


def check(page):
    schedule = json.loads((Path(__file__).resolve().parents[2] / 'pipeline/opening_heights.json').read_text())
    return page.evaluate('''async schedule => {
        const root=qaScene.children.find(o=>o.userData.sourceUnits==='feet');
        const T=await import('three');
        const modules=await Promise.all(['height_check','overlap_check','approach_check'].map(m=>import('./qa/'+m+'.js')));
        const {siteLayout}=await import('./site-data.js');
        const plan=(await import('./plan-data.js')).default;
        const approach=siteLayout.approach;
        const outline=plan.floors[approach.floor].outline;
        const a=outline[approach.wall], b=outline[(approach.wall+1)%outline.length];
        const span=Math.hypot(b[0]-a[0],b[1]-a[1]);
        const axis=[(b[0]-a[0])/span,(b[1]-a[1])/span], normal=[-axis[1],axis[0]];
        let entry;
        root.traverse(o=>{if(o.userData.openingId===approach.entryId)entry=o.getObjectByName('Glazing');});
        const {FF2,CEILING2}=await import('./model.js');
        const floors=['Ground floor','Upper floor'].map((name,i)=>{
           const group=root.getObjectByName(name);
           return {group,ff:new T.Box3().setFromObject(group.getObjectByName('Floor slab'),true).max.y,
                   ceilingIn:i?(CEILING2-FF2)*12:120};
        });
        return {heights:modules[0].check(root,schedule,floors), overlap:modules[1].check(root),
                approach:modules[2].check(root,{...approach,entry,axis,normal,path:root.getObjectByName('Entry approach'),
                  arrival:root.getObjectByName('Carport slab'),terrain:root.getObjectByName('Orange decomposed granite')})};
    }''', schedule)


if __name__ == '__main__':
    import functools
    import os
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from playwright.sync_api import sync_playwright

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

    with ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=Path(__file__).resolve().parents[1])) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page = browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
            page.locator('[data-ready=true]').wait_for()
            report = check(page)
            print(json.dumps(report, indent=2))
            raise SystemExit(not all(result['pass'] for result in report.values()))
