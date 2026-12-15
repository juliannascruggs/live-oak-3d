"""Capture the studio bake upload and audit its returned GLB in Chromium."""
import argparse
import json
from math import dist
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'app/qa'))
from playwright.sync_api import sync_playwright
from design_tool_outdoor import serve


def run(args, browser, url):
    ctx = browser.new_context(viewport={'width': 1180, 'height': 820}, has_touch=True)
    assets = ROOT/'build/node_modules/three'
    ctx.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', lambda r: r.fulfill(
        path=assets/r.request.url.split('@0.169.0/',1)[1], content_type='text/javascript'))
    if not args.owner:
        ctx.route('**/data/build.js', lambda r: r.fulfill(path=ROOT/'pipeline/build.js', content_type='text/javascript'))
        for n in ('house', 'facades', 'site'):
            ctx.route(f'**/data/{n}.json', lambda r, request, n=n: r.fulfill(path=args.out/f'{n}.json', content_type='application/json'))
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url+('' if args.owner else '&gen=1'))
    page.wait_for_function('document.querySelector("[data-ready=true]")',timeout=20000)
    canvas = page.locator('#viewport canvas')
    if args.mode == 'export':
        from render_service import parse_snapshot
        def capture(route):
            req = route.request
            design, _, glb, _ = parse_snapshot(req.post_data_buffer, req.headers['content-type'])
            if args.site:
                lat, lon, bearing = args.site
                design['bakeSite'] = dict(lat=lat,lon=lon,bearing=bearing,datetime='2026-04-16T10:30:00-05:00')
            (args.out/'design.glb').write_bytes(glb)
            (args.out/'design.json').write_text(json.dumps(design))
            route.fulfill(status=503)
        page.route('**/house3d-api/render', capture)
        page.locator('[data-tab=files]').click()
        page.locator('#render-baked').click()
        # An intercepted local test form; no real credential or network request.
        page.locator('#render-password').fill('local-fixture-only')
        with page.expect_response(lambda r:r.url.endswith('/house3d-api/render'),timeout=90000):
            page.locator('#render-auth button').click()
        assert (args.out/'design.glb').stat().st_size
    elif args.mode == 'quick':
        from photo_views import VIEWS
        for i, (_, eye, target, fov) in enumerate(VIEWS, 1):
            page.evaluate('([e,t,f])=>qaExteriorView(e,t,f)',[eye,target,fov])
            canvas.screenshot(path=args.out/f'quick-{i}.png')
    else:
        if args.mode != 'walk-source':
            page.locator('#baked-file').set_input_files(args.out/'baked.glb')
            page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=30000)
        page.locator('#walk').click()
        walk = page.locator('#walk').get_attribute('aria-pressed')=='true'
        moved, clearance, start = 0.0, 0.0, None
        if walk:
            start = page.evaluate('qaWalk()')
            clearance = page.evaluate("qaClear('w')")
            page.keyboard.down('w')
            page.wait_for_timeout(1500)
            page.keyboard.up('w')
            moved = dist(start,page.evaluate('qaWalk()'))
            canvas.screenshot(path=args.out/'walk.png')
        if args.mode in ('walk', 'walk-source'):
            assert walk, page.locator('#status').text_content()
            page.locator('#walk').click()
            plan = None if args.owner else json.loads((args.out/'house.json').read_text())
            report = page.evaluate('''async plan=>{
                const {walkRoute}=await import('./qa/walk_route.js');
                const floors=plan?.floors??(await import('./legacy-rooms.js')).default.floors;
                const {FF2}=await import('./model.js');
                const rooms=floors.flatMap((f,level)=>f.rooms.map(r=>({...r,level,
                    y:plan?f.z+(r.floor_offset??0):level?FF2:0,
                    yMin:level?(plan?(floors[level-1].z+f.z)/2:FF2/2):0,
                    yMax:plan?floors[Math.min(floors.length-1,level+1)].z:FF2,
                    poly:plan?r.poly.map(([x,y])=>[x,-y]):r.poly})));
                const route=walkRoute(qaWalk,rooms);
                const reached=new Set(route.rooms.filter(r=>r.feet).map(r=>`${r.level}:${r.id}`));
                route.source_labels=(plan?.floors??[]).flatMap((floor,level)=>{
                    const onRing=(ring,[u,v])=>ring.reduce((inside,[x,y],i)=>{
                        const [a,b]=ring[(i+1)%ring.length];
                        return (y>v)!==(b>v)&&u<(a-x)*(v-y)/(b-y)+x?!inside:inside;
                    },false);
                    const labels=floor.labeled_spaces??(floor.labels??[]).map(label=>{
                        const matches=floor.rooms.filter(r=>r.labels?.includes(label.text)
                            && onRing(r.poly,label.at)&&!r.holes?.some(h=>onRing(h,label.at)));
                        return {...label,room_id:matches.length===1?matches[0].id:null};
                    });
                    return labels.map(label=>({...label,level,reached:!!label.room_id&&reached.has(`${level}:${label.room_id}`)}));
                });
                route.unreached_labels=route.source_labels.filter(label=>!label.reached);
                return route;
            }''',plan)
            report.update(first_w_ft=round(moved,2), clearance_ft=clearance, spawn=start)
            print(json.dumps({**{k:v for k,v in report.items() if k != 'rooms'},
                              'unreachable': [r['id'] for r in report['rooms'] if r['feet'] is None]}),flush=True)
            (args.out/'walk_route.json').write_text(json.dumps(report,indent=2))
            assert not errors, errors
            assert (moved >= 3 and report['total'] and report['reached'] == report['total']
                    and not report['unreached_labels']), 'Walk from spawn failed; see walk_route.json'
            ctx.close()
            return
        from room_artifacts import NORMALS, grab, probe_bands, ROOMS
        page.locator('#orbit').click()
        page.locator('#both').click()
        page.locator('#reset').click()
        page.wait_for_timeout(350)
        canvas.screenshot(path=args.out/'front.png')
        box=canvas.bounding_box()
        px,py=box['x']+box['width']*.5,box['y']+box['height']*.45
        start=page.evaluate('qaCamera().slice(0,3)')
        page.mouse.move(px,py); page.mouse.down(); page.mouse.move(px+85,py+10,steps=6);page.mouse.up()
        page.wait_for_timeout(450)
        orbit=dist(start,page.evaluate('qaCamera().slice(0,3)'))>.1
        page.locator('#cut').click()
        data = None if args.owner else json.loads((args.out/'house.json').read_text())
        expr = ROOMS if data is None else ROOMS.replace("const {default:data}=await import('./legacy-rooms.js');",'const data='+json.dumps(data)+';').replace('({rooms},level)=>rooms.map(({id,name,poly})=>{','({rooms,z:datum},level)=>rooms.map(({id,name,poly})=>{ poly=poly.map(([x,y])=>[x,-y]);').replace('5.3+(level?FF2:0)','5.3+datum')
        rooms = page.evaluate(expr)
        if args.mode == 'views':
            # Require an actual wall hit from a room camera. A parsed polygon
            # can cover a driveway, court, or a room missing from the mesh.
            poses = page.evaluate('''async rooms=>{const T=await import('three'), view=qaScene.getObjectByName('Baked_daylight');
                const meshes=[];view.traverseVisible(n=>{if(n.isMesh&&!n.isReflector)meshes.push(n)});
                view.updateMatrixWorld(true);
                const hits=(e, x,y,z, far=45)=>new T.Raycaster(e,new T.Vector3(x,y,z).normalize(),.08,far).intersectObjects(meshes);
                const out=[];
                for(const r of rooms){
                  if(!r.eye)continue;
                  const eye=new T.Vector3(...r.eye);
                  if(!hits(eye,0,-1,0,6.1).length)continue;
                  for(let i=0;i<12;i++){
                    const a=i*Math.PI/6, ds=[-.42,0,.42].map(k=>hits(eye,Math.cos(a+k),-.10,Math.sin(a+k))[0]?.distance);
                    if(ds.every(d=>d>2&&d<35))out.push({eye:r.eye,target:[eye.x+Math.cos(a),eye.y-.23,eye.z+Math.sin(a)],score:Math.min(...ds)+(/living|kitchen|bedroom/i.test(r.name)?2:0)});
                  }
                }
                return out.sort((a,b)=>b.score-a.score).slice(0,3);
            }''',rooms)
            for i,pose in enumerate(poses):
                page.evaluate('({eye,target})=>qaExteriorView(eye,target,55)',pose)
                canvas.screenshot(path=args.out/f'room-view-{i}.png')
            if poses:
                ctx.close()
                return
            raise RuntimeError('No usable room camera')
        report = dict(walk_pass=walk and moved>=3, first_w_ft=round(moved,2), orbit_pass=orbit,
                      glb_bytes=(args.out/'baked.glb').stat().st_size, rooms=[], camera_missing=[])
        for index, room in enumerate(rooms):
            eye = room['eye']
            if eye is None:
                report['camera_missing'].append(room['id']); continue
            views = []
            for angle,(dx,dz) in enumerate(((1,0),(0,1),(-1,0),(0,-1))):
                page.evaluate('([e,t])=>qaEditView(e,t)',[eye,[eye[0]+dx,eye[1]-.12,eye[2]+dz]])
                page.wait_for_timeout(65)
                color = grab(canvas)
                page.evaluate(NORMALS,True); page.wait_for_timeout(65)
                normals = grab(canvas);page.evaluate(NORMALS,False)
                bands = probe_bands(page,color,normals)
                if (index==0 or room['name'] in ('kitchen','living')) and angle==0:
                    color.save(args.out/f'interior-{index}.jpg',quality=92)
                views.append(dict(angle=angle,bands=bands))
            report['rooms'].append(dict(id=room['id'],level=room['level'],name=room['name'],views=views))
            (args.out/'walk_score.json').write_text(json.dumps(report,indent=2))
        report['complete'] = True
        (args.out/'walk_score.json').write_text(json.dumps(report,indent=2))
    assert not errors, errors
    ctx.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('export','inspect','quick','views','walk','walk-source'))
    p.add_argument('out',type=Path)
    p.add_argument('--app',type=Path,default=ROOT/'app')
    p.add_argument('--owner',action='store_true')
    p.add_argument('--site',type=float,nargs=3)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as playwright,serve(args.app) as url:
        with playwright.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader']) as browser:
            run(args,browser,url)


if __name__=='__main__':
    main()
