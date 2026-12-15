import C from './vendor/clipper.js';

// Integer polygon difference avoids nearly coincident edges from Float32
// meshes. Use actual triangles, not bounding boxes or vertices alone: a
// face whose corners are inside can still bridge an exterior notch.
const units = 100000;
const tolerance = Math.floor(units * .5 / 12);
const intPoint = ([x,y]) => ({X:Math.round(x*units),Y:Math.round(y*units)});
const valid = ring => ring?.length>=3 && ring.every(p=>p.length===2&&p.every(Number.isFinite));
const signedArea = C.Clipper.Area;
const winding = path => signedArea(path)<0 ? path.reverse() : path;

function boolean(subject, mask, method) {
  const engine = new C.Clipper();
  engine.AddPaths(subject,C.PolyType.ptSubject,true);
  if(mask)engine.AddPaths(mask,C.PolyType.ptClip,true);
  const result = new C.Paths();
  engine.Execute(method,result,C.PolyFillType.pftNonZero,C.PolyFillType.pftNonZero);
  return result;
}

// Parser room faces and their outline were simplified independently at .05 ft.
// Repair only that legacy drafting fringe, before extrusion; the mesh judge
// still uses the original half-inch budget and sees all larger crossings.
export function repairDerivedFace(poly, holes, ring) {
  const perimeter=winding(ring.map(intPoint));
  const subject=[winding(poly.map(intPoint)),...(holes??[]).map(h=>winding(h.map(intPoint)).reverse())];
  const excess=boolean(subject,[perimeter],C.ClipType.ctDifference);
  if(!excess.length || boolean(excess,wallAllowance(perimeter,5000),C.ClipType.ctDifference).length) return {poly,holes};
  const clipped=boolean(subject,[perimeter],C.ClipType.ctIntersection);
  const outer=clipped.filter(path=>signedArea(path)>0);
  if(outer.length!==1)return {poly,holes};
  const toFeet=path=>path.map(({X,Y})=>[X/units,Y/units]);
  return {poly:toFeet(outer[0]),holes:clipped.filter(path=>signedArea(path)<0).map(toFeet)};
}

function wallAllowance(path, distance=tolerance) {
  const offset=new C.ClipperOffset(2, 2);
  offset.AddPath(path,C.JoinType.jtRound,C.EndType.etClosedPolygon);
  const result=new C.Paths();
  offset.Execute(result,distance);
  return result;
}

export function checkContainment(T, frame, stories, classify) {
  frame.updateWorldMatrix(true,true);
  const toFrame = frame.matrixWorld.clone().invert();
  const checked = {}, issues = [], scoped = new Map();
  function scope(ring) {
    if(!scoped.has(ring)){
      const path=valid(ring)?winding(ring.map(intPoint)):[];
      scoped.set(ring,signedArea(path)>0 ? {path,allowed:null} : null);
    }
    return scoped.get(ring);
  }
  const point=new T.Vector3(), matrix=new T.Matrix4();
  for(const {group, level, ring, axes} of stories){
    const inside=scope(ring);
    if(!inside){issues.push({level,kind:'envelope',reason:'Missing or invalid wall perimeter'});continue;}
    group.traverseVisible(mesh=>{
      if(!mesh.isMesh)return;
      const part=classify(mesh);
      if(!part)return;
      const {kind, allowed=ring}=part;
      const id={level,kind,name:mesh.name||mesh.userData.room||mesh.userData.fixture||kind,source:mesh.userData.src??null};
      checked[kind]=(checked[kind]??0)+1;
      const shape=scope(allowed), g=mesh.geometry, p=g.getAttribute('position');
      if(!shape||!p?.count){issues.push({...id,reason:'Missing mesh or containment perimeter'});return;}
      matrix.multiplyMatrices(toFrame,mesh.matrixWorld);
      const points=Array.from({length:p.count},(_,i)=>{
        point.fromBufferAttribute(p,i).applyMatrix4(matrix);
        return intPoint([point.getComponent(axes[0]),point.getComponent(axes[1])]);
      });
      if(points.some(p=>!Number.isFinite(p.X)||!Number.isFinite(p.Y))){issues.push({...id,reason:'Non-finite mesh'});return;}
      const index=g.index, count=index?.count??p.count, triangles=[];
      for(let i=0;i+2<count;i+=3){
        const tri=[0,1,2].map(k=>points[index?index.getX(i+k):i+k]);
        if(Math.abs(signedArea(tri))>0)triangles.push(winding(tri));
      }
      if(!triangles.length)return;
      const raw=boolean(triangles,[shape.path],C.ClipType.ctDifference);
      if(!raw.length)return;
      shape.allowed??=wallAllowance(shape.path);
      const region=boolean(raw,shape.allowed,C.ClipType.ctDifference);
      const ft2=region.reduce((s,path)=>s+signedArea(path),0)/units**2;
      if(ft2>1e-8){
        const b=region.flat().reduce(([a,b,c,d],{X,Y})=>[Math.min(a,X),Math.min(b,Y),Math.max(c,X),Math.max(d,Y)],
          [Infinity,Infinity,-Infinity,-Infinity]);
        issues.push({...id,excessSqFt:+ft2.toFixed(8),boundsFt:b.map(n=>n/units)});
      }
    });
  }
  const n=Object.values(checked).reduce((a,b)=>a+b,0);
  return {pass:stories.length>0&&n>0&&!issues.length,checked,issues};
}

export function generatedPart(mesh) {
  const d=mesh.userData;
  if(d.kind==='story-band'&&d.rimEnvelope)return {kind:'floor',allowed:d.rimEnvelope.poly};
  if(d.kind==='stair'&&d.exteriorSupport?.kind==='exterior-step')return {kind:'exteriorStep',allowed:d.exteriorSupport.poly};
  if(d.exteriorFloorBoundary)return {kind:'exteriorFloor',allowed:d.exteriorFloorBoundary};
  if(d.kind==='stair')return {kind:d.stairLanding?'landing':'tread'};
  if(d.kind==='floor'||d.kind==='slab-edge'||d.kind==='story-band'&&!d.exterior)return {kind:'floor'};
  if(d.kind==='fixture')return {kind:'fixture'};
  return null; // Facade trim, roofs, site paving, decks and landscape aren't indoor structure.
}

export function measuredPart(mesh) {
  const d=mesh.userData;
  if(d.stairLanding)return {kind:'landing'};
  if(d.stairTread)return {kind:'tread'};
  if(d.containmentFixture)return {kind:'fixture'};
  if(mesh.name==='Floor slab'||mesh.name==='Floor structure')return {kind:'floor'};
  return null;
}
