import * as T from 'three';

const EPS=1e-7, FT_PER_IN=1/12;
const cross=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
function area(poly){
 if(poly.length<3)return 0;
 return Math.abs(poly.slice(2).reduce((sum,p,i)=>sum+cross(poly[0],poly[i+1],p),0))/2;
}
function clip(subject,tri){
 const sign=Math.sign(cross(...tri));
 for(let i=0;i<3&&subject.length;i++){
  const a=tri[i],b=tri[(i+1)%3],old=subject;
  subject=[];
  for(let j=0;j<old.length;j++){
   const p=old[j],q=old[(j+1)%old.length], dp=cross(a,b,p)*sign,dq=cross(a,b,q)*sign;
   if(dp>=-EPS)subject.push(p);
   if((dp>=-EPS)!==(dq>=-EPS))subject.push(p.map((v,k)=>v+(q[k]-v)*dp/(dp-dq)));
  }
 }
 return area(subject);
}
function triangles(mesh){
 const g=mesh.geometry,p=g.attributes.position,ix=g.index;
 const verts=Array.from({length:p.count},(_,i)=>new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(mesh.matrixWorld));
 const out=[];
 for(let i=0;i<(ix?.count??p.count);i+=3){
  const vs=[0,1,2].map(j=>verts[ix?ix.getX(i+j):i+j]);
  const n=vs[1].clone().sub(vs[0]).cross(vs[2].clone().sub(vs[0]));
  if(n.lengthSq()>EPS*EPS)out.push({vs,n:n.normalize(),box:new T.Box3().setFromPoints(vs)});
 }
 return out;
}

// Sweep AABBs, then intersect true projected triangles (including tilted faces).
// Opposed normals at a shared solid seam are contacts, not competing skins.
export function check(root,{planeIn=.5,minAreaIn2=1,limit=20,filter=()=>true,identify=label}={}){
 root.updateMatrixWorld(true);
 const tol=planeIn*FT_PER_IN, rows=[], hits=[];
 root.traverseVisible(m=>{
  if(m.isMesh&&m.geometry.attributes.position&&filter(m))rows.push({m,b:new T.Box3().setFromObject(m,true)});
 });
 rows.sort((a,b)=>a.b.min.x-b.b.min.x);
 for(let i=0;i<rows.length;i++){
  const a=rows[i];
  for(let j=i+1;j<rows.length&&rows[j].b.min.x<=a.b.max.x+tol;j++){
   const b=rows[j];
   if(!a.b.clone().expandByScalar(tol).intersectsBox(b.b))continue;
   a.ts??=triangles(a.m);b.ts??=triangles(b.m);
   let exact=0,near=0,opposed=0;
   for(const p of a.ts)for(const q of b.ts){
    const dot=p.n.dot(q.n);
    if(Math.abs(dot)<1-EPS||!p.box.clone().expandByScalar(tol).intersectsBox(q.box))continue;
    const delta=Math.max(...q.vs.map(v=>Math.abs(v.clone().sub(p.vs[0]).dot(p.n))));
    if(delta>tol||dot<0&&delta<EPS)continue;
    const u=p.vs[1].clone().sub(p.vs[0]).normalize(),v=p.n.clone().cross(u);
    const project=w=>[w.dot(u),w.dot(v)];
    const sqIn=clip(p.vs.map(project),q.vs.map(project))*144;
    if(dot<0)opposed+=sqIn;
    else if(delta<1/1024*FT_PER_IN)exact+=sqIn;
    else near+=sqIn;
   }
   if(Math.max(exact,near,opposed)>minAreaIn2)hits.push({a:identify(a.m),b:identify(b.m),exact:round(exact),near:round(near),opposed:round(opposed)});
  }
 }
 hits.sort((a,b)=>b.exact-a.exact||b.near+b.opposed-a.near-a.opposed);
 const conflicts=hits.filter(h=>h.exact>minAreaIn2);
 return {pass:!conflicts.length,meshes:rows.length,conflicts:conflicts.length,nearPairs:hits.length-conflicts.length,top:hits.slice(0,limit)};
}
const label=m=>[m.parent.parent?.name,m.parent.name,m.name].filter(Boolean).join(' / ');
const round=x=>Math.round(x*100)/100;
