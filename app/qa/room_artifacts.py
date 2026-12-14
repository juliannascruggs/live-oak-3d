"""Compare sharp vertical dark bands against render normals in every plan room.

uv run --with numpy --with pillow --with playwright python app/qa/room_artifacts.py OLD.glb NEW.glb OUTPUT
"""
import argparse
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from design_tool import open_editor
from design_tool_outdoor import APP, serve


ROOMS = '''async () => {
 const {default:data}=await import('./legacy-rooms.js');
 const {polygonContains}=await import('./fixture-placement.js');
 const {FF2}=await import('./model.js');
 return data.floors.flatMap(({rooms},level)=>rooms.map(({id,name,poly})=>{
   const xs=poly.map(p=>p[0]),zs=poly.map(p=>p[1]);
   const x0=Math.min(...xs),x1=Math.max(...xs),z0=Math.min(...zs),z1=Math.max(...zs);
   let best=null, score=-1;
   for(let i=1;i<20;i++)for(let j=1;j<20;j++){
     const x=x0+(x1-x0)*i/20,z=z0+(z1-z0)*j/20;
     if(!polygonContains(poly,x,z))continue;
     let d=Infinity;
     for(let k=0;k<poly.length;k++){
       const [a,b]=poly[k],[c,e]=poly[(k+1)%poly.length],len=(c-a)**2+(e-b)**2;
       const t=len?Math.min(1,Math.max(0,((x-a)*(c-a)+(z-b)*(e-b))/len)):0;
       d=Math.min(d,(x-a-t*(c-a))**2+(z-b-t*(e-b))**2);
     }
     if(d>score){score=d;best=[x,5.3+(level?FF2:0),z];}
   }
   return {id,name,level,eye:best,clearance:Math.sqrt(score)};
 }));
}'''

# Shade the *actual* baked geometry by view-space normal. Preserve the
# materials' original sides; diagnostic passes must not reveal backfaces.
NORMALS = '''async active => {
 const T=await import('three'), root=qaScene.getObjectByName('Baked_daylight');
 const saved=window.artifactPass??=new Map();
 if(!active){for(const [n,state] of saved){n.material?.dispose();Object.assign(n,state)}saved.clear();return;}
 root.traverse(n=>{
   if(!n.isMesh)return;
   if(n.isReflector){saved.set(n,{material:n.material,onBeforeRender:n.onBeforeRender});
     n.material=new T.MeshBasicMaterial({colorWrite:false,depthWrite:false});n.onBeforeRender=()=>{};return;}
   if(!n.material || Array.isArray(n.material) || n.material.transparent)return;
   saved.set(n,{material:n.material});
   n.material=new T.MeshNormalMaterial({side:n.material.side,toneMapped:false});
 });
}'''


# Trace the same baked hierarchy as the normal pass, including its visibility
# and material sides, but through transparent glazing and past reflectors.
DEPTH_PROBE = '''async ({size:[w,h],tracks})=>{
 const T=await import('three'), pose=qaCamera();
 const cam=new T.PerspectiveCamera(42,w/h,.08,350);
 cam.position.fromArray(pose);cam.lookAt(new T.Vector3().fromArray(pose,3));cam.updateMatrixWorld();
 const root=qaScene.getObjectByName('Baked_daylight'), meshes=[];
 root.traverseVisible(n=>{if(n.isMesh&&!n.isReflector&&
   [].concat(n.material).some(m=>m.visible&&m.colorWrite&&!m.transparent))meshes.push(n);});
 const ray=new T.Raycaster(), v=new T.Vector2();
 return tracks.map(track=>track.map(([x,y])=>[-3,-2,-1,0,1,2,3].map(dx=>{
   ray.setFromCamera(v.set((x+dx+.5)*2/w-1,1-(y+.5)*2/h),cam);
   const hit=ray.intersectObjects(meshes,false).find(hit=>{
     const m=[].concat(hit.object.material)[hit.face.materialIndex];
     return m?.visible&&m.colorWrite&&!m.transparent&&!m.alphaTest&&hit.distance>=cam.near;
   });
   return hit?1/hit.point.clone().applyMatrix4(cam.matrixWorldInverse).z:null;
 })));
}'''


def depth_edge_rows(samples):
    # On a plane, reciprocal view depth is affine across screen x. Require an
    # abrupt jump against the neighboring slopes, not merely a steep plane.
    d = np.asarray(samples, dtype=float)
    steps = np.abs(np.diff(d, axis=-1))
    # Only boundaries within 1.5 pixels of the actual dark trough.
    return np.any((steps[..., 1:-1] > 5 * np.maximum(steps[..., :-2], steps[..., 2:]))
                  & (steps[..., 1:-1] > .012 * np.abs(d[..., 1:-2])), axis=-1)


def classify_depth(band, samples):
    share = float(np.mean(depth_edge_rows(samples)))
    band['depth_edge_share'] = round(share, 3)
    if share >= .5:
        band['class'] = 'geometry_edge'


def bands(color, normals, paths=None):
    """Narrow trough >20/255 lasting ≥30 px; allow 1px/row drift.

    Classify separately if the same station has a detected normal edge.
    This is a sampling detector, not a proof of absence behind occlusions.
    """
    g = np.asarray(color.convert('L'), dtype=np.int16)
    n = np.asarray(normals.convert('RGB'), dtype=np.int16)
    left = np.minimum(g[:, :-8], g[:, 1:-7]); right = np.minimum(g[:, 7:-1], g[:, 8:])
    strength = np.minimum(left, right)-g[:, 4:-4]
    strengths = strength > 20
    n0 = n[:, 4:-4]
    geom = np.maximum.reduce([np.abs(n0-n[:, 4+i:n.shape[1]-4+i]).max(axis=2) for i in (-2, -1, 1, 2)]) > 18
    tracks, done = [], []
    h, w = strengths.shape
    for y in range(8, h-8):
        xs = set(np.flatnonzero(strengths[y, 8:w-8])+8)
        keep = []
        for tr in tracks:
            x = tr[-1][1]
            options = xs.intersection(range(x-1,x+2))
            if options:
                k = max(options, key=lambda k:strength[y,k]); xs.remove(k)
                tr.append((y,k,int(strength[y,k]),bool(geom[y,k])));keep.append(tr)
            elif len(tr) >= 30:
                done.append(tr)
        tracks = keep + [[(y,x,int(strength[y,x]),bool(geom[y,x]))] for x in sorted(xs)]
    done += [tr for tr in tracks if len(tr) >= 30]
    found = []
    for tr in sorted(done,key=len,reverse=True):
        a,x,_,_=tr[0]; b,z,_,_=tr[-1]; x+=4;z+=4
        if any(abs(x-r['from'][0])<=3 and abs(a-r['from'][1])<=12 and abs(b-r['to'][1])<=12 for r in found):
            continue
        share=sum(q[3] for q in tr)/len(tr)
        found.append({'from':[int(x),a],'to':[int(z),b],'median_dip':float(np.median([q[2] for q in tr])),
                      'normal_edge_share':round(share,3),'class':'geometry_edge' if share>=.5 else 'unexplained'})
        if paths is not None:
            paths.append([(int(q[1])+4, q[0]) for q in tr])
    return found


def probe_bands(page, color, normals):
    paths = []
    found = bands(color, normals, paths)
    pending = [(b, path) for b, path in zip(found, paths) if b['class'] == 'unexplained']
    if pending:
        samples = page.evaluate(DEPTH_PROBE, {'size':color.size, 'tracks':[
            [path[i] for i in np.linspace(0, len(path)-1, 9, dtype=int)] for _, path in pending]})
        for (band, _), rows in zip(pending, samples):
            classify_depth(band, rows)
    return found


def grab(canvas):
    return Image.open(BytesIO(canvas.screenshot())).convert('RGB')


def scan(p, url, glb, folder, engine='webkit'):
    folder.mkdir(parents=True,exist_ok=True)
    options = {'args': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']} if engine == 'chromium' else {}
    with getattr(p, engine).launch(**options) as browser:
        _, page, errors = open_editor(browser, url, touch=True)
        page.locator('#baked-file').set_input_files(glb)
        page.locator('#baked-view[aria-pressed=true]').wait_for(timeout=30000)
        rooms = page.evaluate(ROOMS)
        assert rooms and all(r['eye'] is not None for r in rooms), 'Missing plan room camera'
        views = [(r['id'], r['eye'], [r['eye'][0]+dx,r['eye'][1]-.12,r['eye'][2]+dz], angle)
                 for r in rooms for angle,(dx,dz) in enumerate(((1,0),(0,1),(-1,0),(0,-1)))]
        views += [('fixed-kitchen',[4,5.5,-4],[25,4,-8],0),('fixed-hall',[4.3,5.5,.25],[11.1,4.9,.25],0)]
        canvas = page.locator('#viewport canvas')
        scores = []
        for name,eye,target,angle in views:
            page.evaluate('([e,t])=>qaEditView(e,t)',[eye,target]);page.wait_for_timeout(65)
            c = grab(canvas)
            page.evaluate(NORMALS,True);page.wait_for_timeout(65)
            n = grab(canvas)
            page.evaluate(NORMALS,False)
            stem = f'{name}-{angle}'
            c.save(folder/f'{stem}.jpg',quality=93)
            n.save(folder/f'{stem}-normals.png')
            scores.append({'id':name,'angle':angle,'bands':probe_bands(page,c,n)})
            (folder/'report.json').write_text(json.dumps({'rooms':rooms,'views':scores},indent=2))
        assert not errors, errors
    return scores


def selftest():
    image = Image.new('RGB',(140,100),(140,140,140)); normal=image.copy()
    ImageDraw.Draw(image).line((60,10,60,85),fill=(0,0,0))
    assert [v['class'] for v in bands(image,normal)] == ['unexplained']
    ImageDraw.Draw(normal).rectangle((60,0,115,99),fill=(0,0,0))
    assert [v['class'] for v in bands(image,normal)] == ['geometry_edge']
    assert not bands(normal,normal), 'A normal step is not a dark stripe'
    flat = Image.new('RGB', image.size, (140, 140, 140))
    # Equal-normal surfaces at different depths, e.g. a jamb against a far wall.
    depth = np.full((100, 140), 4.0)
    depth[:, :61] = 15.0
    def result():
        paths = []
        band, = bands(image, flat, paths)
        classify_depth(band, [[1/depth[y, x+i] for i in range(-3, 4)] for x,y in paths[0]])
        return band['class']
    assert result() == 'geometry_edge'
    # A stray line on a continuous surface next to an unrelated edge still fails.
    depth[:, :61] = 4.0
    depth[:, :53] = 15.0
    assert result() == 'unexplained'
    depth[:] = 1/np.linspace(.08, .35, 140)  # steep but continuous depth gradient
    assert result() == 'unexplained'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('before','after','output'):parser.add_argument(name,type=Path)
    parser.add_argument('--engine', choices=('webkit','chromium'), default='webkit')
    args=parser.parse_args();selftest()
    with sync_playwright() as p, serve(APP) as url:
        for label in ('before','after'):
            scores=scan(p,url,getattr(args,label),args.output/label,args.engine)
            print(label,len({v['id'] for v in scores if v['id'].startswith('r')}),'rooms',len(scores),'views',
                  {k:sum(b['class']==k for v in scores for b in v['bands']) for k in ('geometry_edge','unexplained')},flush=True)
