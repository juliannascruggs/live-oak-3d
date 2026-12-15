"""Fast geometry probes on the default editor, before legacy release checks."""
import json
from pathlib import Path


def check(page, exercise=False):
    schedule = json.loads((Path(__file__).resolve().parents[2] / 'pipeline/opening_heights.json').read_text())
    return page.evaluate('''async ({schedule,exercise}) => {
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
        const {FF2,CEILING2,assignSurfaceOwnership}=await import('./model.js');
        const floors=['Ground floor','Upper floor'].map((name,i)=>{
           const group=root.getObjectByName(name);
           return {group,ff:new T.Box3().setFromObject(group.getObjectByName('Floor slab'),true).max.y,
                   ceilingIn:i?(CEILING2-FF2)*12:120};
        });
        const height=()=>modules[0].check(root,schedule,floors);
        const overlap=()=>modules[1].check(root);
        const path=root.getObjectByName('Entry approach');
        const route=()=>modules[2].check(root,{...approach,entry,axis,normal,path,
                  arrival:root.getObjectByName('Carport slab'),terrain:root.getObjectByName('Orange decomposed granite')});
        const glazing=()=>{
          root.updateMatrixWorld(true);
          const errors=[];let checked=0;
          root.traverseVisible(o=>{
            if(!o.name.startsWith('entry · ')||!o.userData.openingId)return;
            checked++;
            const pane=o.getObjectByName('Glazing');
            if(!pane){errors.push(`${o.name}: no glazing`);return;}
            const {width,height}=pane.geometry.parameters;
            for(const tx of [-.3,0,.3])for(const ty of [-.3,0,.3])for(const side of [-1,1]){
              const from=pane.localToWorld(new T.Vector3(width*tx,height*ty,side*.26));
              const dir=new T.Vector3(0,0,-side).transformDirection(pane.matrixWorld);
              const hits=new T.Raycaster(from,dir,0,.85).intersectObject(root,true).filter(h=>{
                for(let o=h.object;o;o=o.parent)if(!o.visible)return false;
                return true;
              });
              const pass=hits.some(h=>h.object===pane) && hits.every(h=>{
                const m=Array.isArray(h.object.material)?h.object.material[h.face.materialIndex]:h.object.material;
                return h.object===pane&&m.transparent&&!m.depthWrite&&m.opacity<=.22;
              });
              if(!pass)errors.push(`${o.name}: blocked or too opaque at ${tx},${ty} from side ${side}`);
            }
          });
          return {pass:checked>0&&!errors.length,checked,errors};
        };
        const seating=root.getObjectByName('Island seating face');
        const waterfall=root.getObjectByName('Island waterfall end');
        const worktop=root.getObjectByName('Island counter');
        const islandFinish={pass:!!seating&&seating.material.color.getHex()===0x252b36&&
            !!waterfall&&waterfall.material===worktop?.material,
            seatingColor:seating?.material.color.getHexString()};
        const fireplace=()=>{
          const facade=root.getObjectByProperty('name','Ground floor').children.find(o=>o.userData.feature==='fireplace-mass');
          if(!facade)return {pass:false,reason:'missing projection'};
          const span=plan.floors[0].outline[3][0]-plan.floors[0].outline[2][0];
          const hits=[.15,.4,.65,.9].map(s=>{
            const from=facade.localToWorld(new T.Vector3(s*span,5,2));
            const normal=new T.Vector3(0,0,-1).transformDirection(facade.matrixWorld);
            return new T.Raycaster(from,normal,0,2.1).intersectObject(facade,true)[0]?.object.material.name;
          });
          return {pass:hits.every(name=>name==='white stucco'),hits};
        };
        const cornerYucca=()=>{
          root.updateMatrixWorld(true);
          const plant=root.getObjectByName('Mailbox-corner yucca');
          const fence=root.getObjectByName('Masonry mailbox return');
          if(!plant||!fence)return {pass:false,reason:'missing corner-plant or masonry anchor'};
          const b=new T.Box3().setFromObject(plant,true), f=new T.Box3().setFromObject(fence,true);
          const h=f.max.y-f.min.y, height=(b.max.y-b.min.y)/h, width=(b.max.x-b.min.x)/h;
          const offset=plant.position.x-f.max.x;
          return {pass:height>=1.9&&height<=2.6&&width>=1.8&&width<=2.8&&offset>=0&&offset<=h&&
            plant.position.z>f.max.z&&/P01/.test(plant.userData.src??'')&&/P29/.test(plant.userData.src??''),height,width,offset};
        };
        const {checkContainment,measuredPart}=await import('./data/containment.js');
        const containment=()=>checkContainment(T,root,floors.map(({group},level)=>({
          group,level,ring:plan.floors[level].outline,axes:[0,2],
        })),measuredPart);
        const results={containment:containment(),glazing:glazing(),heights:height(), overlap:overlap(), approach:route(),islandFinish,fireplace:fireplace(),cornerYucca:cornerYucca()};
        if(exercise){
         const stairLanding=root.getObjectByName('Two-flight stair').getObjectByName('Landing');
         const depth=stairLanding.geometry.parameters.depth, originalZ=stairLanding.position.z;
         const rejectsExtension=extension=>{
           stairLanding.scale.z=(depth+extension)/depth;
           stairLanding.position.z=originalZ-extension/2;
           try{return containment().issues.some(i=>i.kind==='landing'&&i.excessSqFt>0);}
           finally{stairLanding.scale.z=1;stairLanding.position.z=originalZ;}
         };
         // 7 in of wall plus 6 in outdoors; reintroduce the original 24 in error too.
         const catchesLanding=rejectsExtension(13/12), catchesHistoricLanding=rejectsExtension(2);
         const upper=floors[1].group, sash=upper.getObjectByName('Glazing');
         sash.position.y+=.5;
         const shifted=height();
         const paneMats=[...new Set([entry.material].flat())], opacity=paneMats.map(m=>m.opacity);
         for(const m of paneMats)m.opacity=1;
         const opaque=glazing();
         paneMats.forEach((m,i)=>m.opacity=opacity[i]);
         sash.position.y-=.5;
         const landing=path.children.find(m=>m.userData.approachRole==='landing');
         landing.position.x+=1;
         const separated=route();
         landing.position.x-=1;
         const sample=new T.Group();
         const a=new T.Mesh(new T.BoxGeometry(2,2,2)), b=a.clone();
         sample.add(a,b);
         const duplicate=modules[1].check(sample);
         // A partial duplicate must be cut out, not hidden with a depth bias.
         // Retain the strip on either side and use one real surface in the middle.
         const join=new T.Group();
         const red=new T.MeshBasicMaterial({color:'red'}), blue=new T.MeshBasicMaterial({color:'blue'});
         const left=new T.Mesh(new T.BoxGeometry(3,2,1),red),right=new T.Mesh(new T.BoxGeometry(3,2,1),blue);
         left.position.x=-1;right.position.x=1;join.add(left,right);
         const before=modules[1].check(join);
         assignSurfaceOwnership?.(join);
         const after=modules[1].check(join);
         const mapped=[-2,0,2].map(x=>new T.Raycaster(new T.Vector3(x,.17,4),new T.Vector3(0,0,-1)).intersectObject(join,true));
         const owned=!before.pass&&after.pass&&mapped.every(h=>h.length===1)&&
          mapped[0][0].object===left&&mapped[2][0].object===right&&
          mapped.every(h=>h[0].uv?.toArray().every(Number.isFinite));
         b.position.x=2;
         const touching=modules[1].check(sample);
         const layered=new T.Group();
         const clear=new T.Mesh(new T.BoxGeometry(2,2,1),new T.MeshBasicMaterial({transparent:true,opacity:.2}));
         const solid=new T.Mesh(new T.BoxGeometry(1,2,1),blue);
         layered.add(clear,solid);
         assignSurfaceOwnership?.(layered);
         const layeredHits=new T.Raycaster(new T.Vector3(.17,.23,4),new T.Vector3(0,0,-1)).intersectObject(layered,true);
         const opaqueOwns=layeredHits.length===1&&layeredHits[0].object===solid;
         const plant=root.getObjectByName('Mailbox-corner yucca');
         const originalScale=plant?.scale.clone();
         if(plant)plant.scale.multiplyScalar(.5);
         const undersizedPlant=cornerYucca();
         if(plant&&originalScale)plant.scale.copy(originalScale);
         results.exercise={pass:catchesHistoricLanding&&catchesLanding&&opaqueOwns&&owned&&!opaque.pass&&!undersizedPlant.pass&&shifted.errors.some(s=>s.startsWith('Permit height mismatch'))&&
            separated.errors.includes('Gap or overlap between segments')&&duplicate.conflicts===1&&touching.pass,
            catchesLanding,catchesHistoricLanding,shifted:shifted.errors, separated:separated.errors,duplicate:duplicate.conflicts,touching:touching.conflicts,surfaceOwnership:owned,opaqueOwns};
        }
        return results;
    }''', {'schedule': schedule, 'exercise': exercise})


if __name__ == '__main__':
    import functools
    import os
    import sys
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
            report = check(page, exercise='--exercise' in sys.argv)
            print(json.dumps(report, indent=2))
            raise SystemExit(not all(result['pass'] for result in report.values()))
