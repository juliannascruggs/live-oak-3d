import * as T from 'three';
import {checkContainment} from '../data/containment.js';
import {check as overlap} from './overlap_check.js';
import {buriedApproachPoints} from './critic_approach.js';

const bounds=o=>new T.Box3().setFromObject(o,true);
const down=new T.Vector3(0,-1,0);
const eps=1/12;
const ray=new T.Raycaster();
const cast=(meshes,p,d,far=Infinity)=>{
 ray.set(p,d);ray.far=far;
 return ray.intersectObjects(meshes,false)[0];
};
const vec=(x,y,z)=>new T.Vector3(x,y,z);
const union=items=>items.reduce((b,m)=>b.union(bounds(m)),new T.Box3());
const meshesIn=o=>{const ms=[];o?.traverseVisible(m=>{if(m.isMesh)ms.push(m);});return ms;};
const footprint=(b,step)=>{
 const points=[];
 const nx=Math.max(1,Math.ceil((b.max.x-b.min.x)/step)),nz=Math.max(1,Math.ceil((b.max.z-b.min.z)/step));
 for(let i=0;i<nx;i++)for(let j=0;j<nz;j++)points.push([b.min.x+(b.max.x-b.min.x)*(i+.5)/nx,b.min.z+(b.max.z-b.min.z)*(j+.5)/nz]);
 return points;
};

// Compare the actual bottom/top skin to the actual support surface at the same XZ.
// AABB overlap alone is not support; diagonals and cut-outs are ray tested.
export function contact(parts,support,{step=.5}={}){
 let samples=0,missing=0,belowUnderside=0,min=Infinity,max=-Infinity;
 for(const part of parts){const b=bounds(part);
  for(const [x,z] of footprint(b,step)){
   const bottom=cast([part],vec(x,b.min.y-1,z),down.clone().negate());
   if(!bottom)continue;
   const origin=vec(x,100,z), grade=cast(support,origin,down);
   if(!grade){missing++;continue;}
   const underside=cast(support,vec(x,-100,z),down.clone().negate());
   const delta=bottom.point.y-grade.point.y;
   min=Math.min(min,delta);max=Math.max(max,delta);samples++;
   if(underside&&bottom.point.y<underside.point.y-eps)belowUnderside++;
  }
 }
 return {samples,missing,belowUnderside,minIn:samples?12*min:null,maxIn:samples?12*max:null};
}

export function run(root,plan,{overlaps=false}={}){
 root.updateWorldMatrix(true);
 const ground=root.getObjectByName('Ground floor'),upper=root.getObjectByName('Upper floor');
 const terrain=root.getObjectByName('Orange decomposed granite');
 const ms=meshesIn(root), roof=ms.filter(m=>m.userData.roofSurface||m.name==='Lower setback roof');
 const grade=meshesIn(terrain), structure=root.getObjectByName('Floor structure')??ground?.getObjectByName('Floor slab');
 const landing=ms.filter(m=>m.userData.stairLanding||m.name==='Landing'&&m.parent.name==='Two-flight stair');
 const desk=ms.filter(m=>/Primary bedroom.*desk/i.test(m.parent.name));
 const chain=ms.filter(m=>m.parent.name==='Chain-link mesh');
 const fence=ms.filter(m=>/^(Front fence board|Black horizontal fence frame|Black fence frame|Front fence masonry plinth|Fence post|Horizontal slat)$/.test(m.name)&&m.parent.name==='Courtyard patio and fences');
 const path=meshesIn(root.getObjectByName('Entry approach'));
 const fascia=roof.filter(m=>/Continuous white roof fascia|Miter cap|Flush stucco parapet/.test(m.name));
 const slabs=meshesIn(upper).filter(m=>['Floor structure','Floor slab'].includes(m.name));
 const hood=root.getObjectByName('Range hood chimney');
 const results=[];
 const add=(element,status,items,detail)=>{
  const b=union(items);results.push({element,status,...(!b.isEmpty()?{bounds:[b.min.toArray(),b.max.toArray()]}:{}),detail});
 };
 for(const [element,group,i,items] of [['stair landing',ground,0,landing],['desk',upper,1,desk],['roof parapet',root,1,fascia]]){
  const selected=new Set(items);
  const check=group&&items.length&&checkContainment(T,root,[{group,level:i,ring:plan?.floors?.[i]?.outline,axes:[0,2]}],m=>selected.has(m)?{kind:element}:null);
  const status=!check||!check.checked[element]?'unscored':check.issues.length?'fail':'pass';
  add(element,status,items,check||null);
 }
 if(grade.length&&structure){
  // Treat datum errors separately from an actual visible air gap. Only probe the actual perimeter.
  const ring=plan.floors[0].outline, rows=[];
  for(let i=0;i<ring.length;i++){
   const [x,z]=ring[i],[X,Z]=ring[(i+1)%ring.length],l=Math.hypot(X-x,Z-z);
   const n=Math.ceil(l);
   for(let j=0;j<n;j++){
    const t=(j+.5)/n, xx=x+(X-x)*t+(Z-z)/l/120,zz=z+(Z-z)*t-(X-x)/l/120;
    const soil=cast(grade,vec(xx,100,zz),down),bottom=cast([structure],vec(xx,-100,zz),down.clone().negate());
    if(soil&&bottom)rows.push([12*(bottom.point.y-soil.point.y),xx,zz]);
   }
  }
  const maxGapIn=rows.length?Math.max(...rows.map(r=>r[0])):null;
  add('foundation',maxGapIn===null?'unscored':maxGapIn>1?'fail':'pass',[structure],{samples:rows.length,maxGapIn});
 }
 if(slabs.length){
  const floor=slabs.find(m=>m.name==='Floor slab'), shell=slabs.find(m=>m.name==='Floor structure');
  // In the historic model the floor finish material was on a full-depth extrusion.
  // In the fixed model the same visual finish is a skin, with facade material below.
  const depthIn=floor?bounds(floor).getSize(vec(0,0,0)).y*12:null;
  add('upper slab edge',!floor?'unscored':depthIn>1?'fail':shell?'pass':'unscored',slabs,{depthIn,finish:floor?.userData.surface});
 }
 add('chain-link fence',chain.length?'fail':grade.length?'pass':'unscored',chain,{parts:chain.length,source:'No chain-link, owner correction R36'});
 if(path.length&&ground){
  const car=root.getObjectByName('Carport slab'), b=union(path);
  let door;ground.traverse(o=>{if(o.name.startsWith('entry ·'))door=o.getObjectByName('Glazing')??door;});
  if(car&&door){
   const d=bounds(door),c=bounds(car),x0=(d.min.x+d.max.x)/2,x1=c.min.x+.015;
   const z=(b.min.z+b.max.z)/2, walk=[...path,car];
   const points=[];const count=Math.ceil((x1-x0)*24);
   for(let i=0;i<=count;i++){
    const x=x0+(x1-x0)*i/count;
    points.push({x,z,hit:cast(walk,vec(x,100,z),down)});
   }
   const heights=points.map(({hit})=>hit?.point.y);
   const missing=heights.filter(y=>y==null).length;
   const doorGapIn=heights[0]==null?null:12*(d.min.y-heights[0]);
   const maxRiseIn=12*Math.max(0,...heights.slice(1).map((y,i)=>y==null||heights[i]==null?0:Math.abs(y-heights[i])));
   const buriedPoints=buriedApproachPoints(points,new Set(path),(x,z)=>cast(grade,vec(x,100,z),down),eps);
   const buried=buriedPoints.length;
   const enough=count>10&&Number.isFinite(doorGapIn);
   add('entry approach',!enough?'unscored':missing||maxRiseIn>6.1||doorGapIn>2.4||buried?'fail':'pass',path,{count,missing,maxRiseIn,doorGapIn,buried,buriedPoints});
  }
 }
 if(fence.length&&grade.length){
  const detail=contact(fence,grade);
  add('front fence',detail.missing||!detail.samples?'unscored':detail.minIn < -1?'fail':'pass',fence,detail);
 }
 if(hood&&roof.length){
  // Aim above/along the actual hood from the room, and sample ceiling coverage
  // separately from exterior wall contact. QA cutaways intentionally hide roof parts.
  const b=bounds(hood), weather=roof.concat(slabs), center=b.getCenter(vec(0,0,0)), above=[];
  for(const x of [b.min.x-.5,center.x,b.max.x+.5])for(const z of [b.min.z+.05,b.max.z+.05,b.max.z+1,b.max.z+3]){
   const p=vec(x,b.max.y-.5,z);
   const hit=cast(weather,p,vec(0,1,0),4);
   above.push({point:[x,z],surface:hit?.object.name??null,y:hit?.point.y??null});
  }
  const wall=ms.find(m=>m.userData.wallSolid&&m.parent.parent===ground&&m.name.startsWith('Facade')&&bounds(m).min.x<=center.x&&bounds(m).max.x>=center.x&&bounds(m).min.z<b.min.z&&bounds(m).max.z>=b.min.z-.1&&bounds(m).max.y>=9.9);
  const wallTop=wall?bounds(wall).max.y:null, missing=above.filter(r=>r.y===null).length;
  const maxGapIn=wallTop===null?null:Math.max(0,...above.filter(r=>r.y!==null).map(r=>(r.y-wallTop)*12));
  add('hood ceiling',wallTop===null?'unscored':missing||maxGapIn>1?'fail':'pass',[hood],{above,wall:wall?.name,wallTop,missing,maxGapIn});
 }
 // Ray the lower wall head where the measured upper opening crosses it.
 const hole=plan?.stair?.hole;
 if(ground&&slabs.length&&hole?.length){
  const inRing=(ring,x,z)=>ring.reduce((inside,[a,b],i)=>{
   const [c,d]=ring[(i+1)%ring.length];
   return (b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a?!inside:inside;
  },false);
  const shells=ms.filter(m=>m.userData.wallSolid&&m.parent.parent===ground||m.name==='Wall head at stair void');
  const ring=plan.floors[0].outline, points=[], leaks=[];
  const top=bounds(slabs.find(m=>m.name==='Floor slab')??slabs[0]).max.y;
  for(let i=0;i<ring.length;i++){
   const [x,z]=ring[i],[X,Z]=ring[(i+1)%ring.length],n=Math.ceil(Math.hypot(X-x,Z-z)*4);
   const outward=vec(z-Z,0,X-x).normalize();
   for(let j=0;j<n;j++){
    const t=(j+.5)/n, px=x+(X-x)*t,pz=z+(Z-z)*t;
    if(!inRing(hole,px,pz))continue;
    for(const t of [.1,.5,.9]){
     const p=vec(px,10+(top-10)*t,pz);points.push(p);
     if(!cast(shells,p.clone().addScaledVector(outward,.25),outward.clone().negate(),.75))leaks.push(p.toArray());
    }
   }
  }
  if(points.length){
   const b=new T.Box3().setFromPoints(points);
   results.push({element:'stair wall head',status:leaks.length?'fail':'pass',bounds:[b.min.toArray(),b.max.toArray()],
     detail:{samples:points.length,leaks:leaks.length,example:leaks[0]??null}});
  }
 }
 if(overlaps)results.push({element:'coplanar overlap',...overlap(root),status:'diagnostic'});
 return results;
}
