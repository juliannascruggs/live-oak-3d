import * as T from 'three';
import plan from './plan-data.js';
import openingFacts from './opening-data.js';
import {resolveOpenings, openingKind, glazingSpec, entryRun, railStations} from './opening-layout.js';
import {buildInterior} from './interior.js';
import rooms from './legacy-rooms.js';
import {finishMap, mottle, floorAtlas, paint} from './liveoak-finishes.js';
import {liningJoins} from './wall-lining.js';
import {buildDeck, buildExteriorStairs} from './deck.js';
import {siteLayout as layout} from './site-data.js';

import {carportFF, gradeStations, parapet, terrainY} from './permit-grade.js';

export const FF2=11+10/12, CEILING2=FF2+9+4/12, ROOF=22.15, GRADE=carportFF;
export const palette={oak:['Oak plank',7,48,'#a97343'], white:['White oak',7,48,'#c6a477'], walnut:['Walnut',7,48,'#674736'], concrete:['Concrete',24,24,'#a8a49b'], terrazzo:['Terrazzo',12,24,'#e2d6c4'], marble:['Marble',24,36,'#f0e8db'], steel:['Black steel',24,48,'#343a39'], plaster:['Warm plaster',24,24,'#e9e4d8'], custom:['Product image',12,24,'#ffffff']};
const fixed=(color,props={})=>new T.MeshStandardMaterial({color,roughness:.79,...props});
const glass=fixed('#a9c1bb',{transparent:true,opacity:.43,depthWrite:false,roughness:.23,metalness:.12});
const privacyGlass=fixed('#b7c8c5',{roughness:.62});
const frame=fixed('#25292a'), stone=fixed('#a89c87'), asphalt=fixed('#676b6b'), walkway=fixed('#c5bba9'), water=fixed('#598a8a',{roughness:.19});
const chalk=fixed('#eee9dc'), grayBlock=fixed('#858582'), cedar=fixed('#765340'), charcoal=fixed('#292b29');
const darkGlass=fixed('#242c30',{roughness:.28,metalness:.16}); // neighboring house only
// Neutral smoked glass: keep the pane transmissive and let the reflected sky supply the contrast.
const entryGlass=finishMap('Clear entry leaf',128,256,c=>{
 const gradient=c.createLinearGradient(0,0,128,256);
 gradient.addColorStop(0,'#69777c');gradient.addColorStop(.52,'#273136');gradient.addColorStop(1,'#182023');
 c.fillStyle=gradient;c.fillRect(0,0,128,256);
},{...glazingSpec('clear-leaf'),color:'#ffffff',opacity:.22,roughness:.13,metalness:.20});
const entryFrame=paint('Black entry frame','#151819',{roughness:.49});
const smokedSash=fixed('#606b70',{transparent:true,opacity:.60,depthWrite:false,roughness:.18,metalness:.09});
const exteriorGlass=fixed('#b9d2c8',{transparent:true,opacity:.66,depthWrite:false,roughness:.19,metalness:.20,emissive:'#8aa89d',emissiveIntensity:.15});
const timber=fixed('#332e2b'), black=fixed('#151818'), paleGravel=fixed('#b5a990');
function wallPattern(kind){
 const c=document.createElement('canvas');c.width=256;c.height=128;const ctx=c.getContext('2d');
 ctx.fillStyle={block:'#858582',panel:'#859b95',cladding:'#302f2b',head:'#32312e'}[kind];ctx.fillRect(0,0,256,128);
 if(kind==='block'||kind==='panel'||kind==='head'){
  const colors={block:['#858582'],panel:['#859b95','#8ca09a','#81978f'],head:['#34332f','#41413d','#2b2b29']}[kind];
  const seam={block:'#646460',panel:'#576963',head:'#282523'}[kind];
  for(let row=0;row<2;row++){
   const length=kind==='head'?256:128;
   for(let col=-1;col<2;col++){
    const x=col*length+row*length/2,y=row*64;
    ctx.fillStyle=colors[(col+row+colors.length+1)%colors.length];ctx.fillRect(x,y,length,64);
    ctx.fillStyle=seam;ctx.fillRect(x,y,2,64);
   }
   ctx.fillStyle=seam;ctx.fillRect(0,row*64,256,2);
  }
 }else{
  const boards=['#292826','#3d3935','#2c2a28','#363330'];
  boards.forEach((color,i)=>{const y=i*32;ctx.fillStyle=color;ctx.fillRect(0,y,256,32);ctx.fillStyle='#211f1d';ctx.fillRect(0,y,256,3);ctx.fillStyle='#4b4740';ctx.fillRect(0,y+3,256,2);
   const rand=rng(45+i);for(let k=0;k<94;k++){const x=rand()*256, yy=y+5+rand()*27, w=15+rand()*165;
    ctx.fillStyle=rand()>.47?'#b7a79226':'#100f0e55';for(const u of [x,x-256])ctx.fillRect(u,yy,w,.5+rand()*.8);}
  });
 }
 const mat=fixed('#ffffff',{map:texture(c)});mat.name={block:'gray block',panel:'muted blue-green exterior panel',cladding:'black wood',head:'black wood'}[kind];
 return mat;
}
chalk.name='white stucco';grayBlock.name='gray block';
function gravel(){
 const c=document.createElement('canvas');c.width=c.height=256;
 const ctx=c.getContext('2d'),r=rng(92);
 ctx.fillStyle='#bb8756';ctx.fillRect(0,0,256,256);
 const colors=['#ad764c','#cc9a63','#d3a172','#93633e','#dfb889'];
 for(let i=0;i<15500;i++){ctx.fillStyle=colors[i%colors.length];ctx.fillRect(r()*256,r()*256,.4+r()*2,.5+r()*1.1);}
 return fixed('#ffffff',{map:texture(c)});
}
const soil=gravel();
const blockwork=wallPattern('block'), cladding=wallPattern('cladding'), entryPanel=wallPattern('panel'), sliderHead=wallPattern('head');
const exteriorUV=new Map([[cladding,[32,24]],[blockwork,[32,16]],[entryPanel,[84,36]],[sliderHead,[32,8]]]);
const bedroomGreen=paint('Muted bedroom green','#92a291');
const pavingAggregate=finishMap('Dark joint aggregate',64,64,c=>mottle(c,64,64,[84,73,61]));
// P06/P32/P37/P41: the dark fine-aggregate joints are painted into the
// existing slab finish at the control-joint stations, not cut into the slab.
const paving=finishMap('Mottled courtyard concrete',768,768,c=>{
 mottle(c,768,768,[149,139,123]);
 for(const x of [-17,-11,-5])c.drawImage(pavingAggregate.map.image,(x+19.8)/17.6*768-4,0,8,768);
 for(const z of [-16.5,-10.75,-5])c.drawImage(pavingAggregate.map.image,0,(-2.1-z)/17.4*768-4,768,8);
});
const pavingJoint=paint('Dark courtyard joints','#534a3e');
// P01/P03/P04: dark coated top edge on the existing cream fascia.
const coatedEdge=finishMap('Cream fascia with charcoal top',8,128,c=>{
 c.fillStyle='#eee9dc';c.fillRect(0,0,8,128);
 c.fillStyle='#393a37';c.fillRect(0,0,8,12);
});
const bark=fixed('#6a513a'), leaves=['#59734d','#688457','#74895b','#849965'].map(c=>fixed(c));
const texCache=new Map(), meshes=new Map(), originalExterior=new WeakMap(), originalFinish=new WeakMap();
export const finishDefaults=Object.fromEntries(Object.entries({floors:'white',counters:'marble',cabinets:'white',exterior:'plaster',interior:'plaster',deck:'oak'}).map(([group,key])=>[group,{key,w:palette[key][1],l:palette[key][2]}]));
function rng(seed){return ()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);}
export function swatch(key){
 if(texCache.has(key))return texCache.get(key);
 const c=document.createElement('canvas');c.width=128;c.height=256;
 const ctx=c.getContext('2d'), r=rng(9321);
 ctx.fillStyle=palette[key][3];ctx.fillRect(0,0,128,256);
 if(['white','oak','walnut'].includes(key)){
  for(let i=0;i<90;i++){let x=r()*128;const wiggle=1+r()*3;ctx.strokeStyle=r()<.5?'#40231224':'#fff1ce32';ctx.lineWidth=.35+r()*1.4;ctx.beginPath();ctx.moveTo(x,0);for(let y=4;y<=256;y+=4)ctx.lineTo(x+Math.sin(y*.02454)*wiggle,y);ctx.stroke();}
  ctx.fillStyle='#4a30254d';ctx.fillRect(0,0,2,256);ctx.fillRect(0,0,128,2);ctx.fillStyle='#ffffff30';ctx.fillRect(2,0,1,256);
 }else if(key==='marble'){
  for(let i=0;i<13;i++){let x=r()*128;ctx.beginPath();ctx.moveTo(x,0);for(let y=2;y<=256;y+=2)ctx.lineTo(x+Math.sin(y*.02454+i)*39+Math.sin(y*.07363)*4,y);ctx.lineWidth=.3+r()*2;ctx.strokeStyle=i%2?'#97867458':'#bdad9d45';ctx.stroke();}
 }else{
  for(let i=0;i<(key==='terrazzo'?245:2300);i++){let x=r()*128,y=r()*256,s=key==='terrazzo'?1+r()*4:r()*1.5;ctx.fillStyle=(key==='terrazzo'?['#9d765f','#f5f3e6','#615e57','#b5a08b']:['#ffffff28','#0000001c'])[Math.floor(r()*(key==='terrazzo'?4:2))];for(const dx of [-128,0,128])for(const dy of [-256,0,256])ctx.fillRect(x+dx,y+dy,s,s*.68);}
  if(key==='terrazzo'){ctx.fillStyle='#8d796558';ctx.fillRect(0,0,1,256);ctx.fillRect(0,0,128,1);}
 }
 texCache.set(key,c);return c;
}
export function texture(source){const t=new T.CanvasTexture(source);t.colorSpace=T.SRGBColorSpace;t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=4;return t;}
export async function productImage(url){
 const u=new URL(url);if(!['https:','http:'].includes(u.protocol)||u.username||u.password)throw Error('Use a direct HTTP or HTTPS image link.');
 const response=await fetch(u,{mode:'cors',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(8000)});
 if(!response.ok)throw Error('Image unavailable.');
 const image=await createImageBitmap(await response.blob(),{resizeWidth:512,resizeHeight:512});
 const c=document.createElement('canvas');c.width=image.width;c.height=image.height;c.getContext('2d').drawImage(image,0,0);image.close();return c;
}
export function finishMaterial(spec,source){
 const t=texture(source||swatch(spec.key));const mat=fixed('#ffffff',{map:t,metalness:spec.key==='steel'?.57:0,roughness:spec.key==='marble'?.39:.78});
 mat.name=palette[spec.key][0];return mat;
}
export function applyFinish(group,spec,source){
 const mat=finishMaterial(spec,source);
 for(const mesh of meshes.get(group)||[]){
  const defaults=finishDefaults[group];
  const isDefault=!source&&spec.key===defaults?.key&&spec.w===defaults.w&&spec.l===defaults.l;
  const original=(isDefault&&originalFinish.get(mesh))||
    (group==='exterior'&&spec.key==='plaster'?originalExterior.get(mesh):null);
  const module=exteriorUV.get(original);
  const uv=originalUV.get(mesh);
  if(uv)uv(mesh);
  if(!uv||!original)setUV(mesh,...(module??[spec.w,spec.l]),Boolean(module));
  mesh.material=original??mat;mesh.userData.finish=[spec.w,spec.l];
 }
 return mat;
}
export function tag(mesh,group){if(!meshes.has(group))meshes.set(group,new Set());meshes.get(group).add(mesh);mesh.userData.surface=group;}
const originalUV=new WeakMap();
export function preserveFinish(mesh,uv){
 originalFinish.set(mesh,mesh.material);
 if(uv){originalUV.set(mesh,uv);return;}
 // Snapshot after the builder has resolved coincident faces, before any
 // finish picker rewrites UVs. Reset restores authored box mapping.
 let base;
 originalUV.set(mesh,m=>{const uv=m.geometry.attributes.uv;if(!uv)return;
  base??=uv.array.slice();if(base.length===uv.array.length){uv.array.set(base);uv.needsUpdate=true;}
 });
}
export function inheritFinish(mesh,source){if(originalFinish.has(source))preserveFinish(mesh);}
export function release(group){group.traverse(o=>{if(o.geometry){meshes.get(o.userData.surface)?.delete(o);o.geometry.dispose();}});}
export function surfaces(group){return [...(meshes.get(group)||[])];}
export function setUV(mesh,w,l,anchor=false,world=false){
 const g=mesh.geometry,p=g.attributes.position,n=g.attributes.normal,uv=g.attributes.uv||new T.BufferAttribute(new Float32Array(p.count*2),2);
 if(world){
  const normal=new T.Vector3(),v=new T.Vector3(),matrix=new T.Matrix3().getNormalMatrix(mesh.matrixWorld);
  for(let i=0;i<p.count;i++){normal.fromBufferAttribute(n,i).applyNormalMatrix(matrix);v.fromBufferAttribute(p,i).applyMatrix4(mesh.matrixWorld);const horizontal=Math.abs(normal.y)>.65;uv.setXY(i,(horizontal||Math.abs(normal.z)>.5?v.x:v.z)*12/w,(horizontal?v.z:v.y)*12/l);}
 }else for(let i=0;i<p.count;i++){const y=Math.abs(n.getY(i)),z=Math.abs(n.getZ(i));const horiz=y>.65;const u=horiz||z>.5?p.getX(i):p.getZ(i),v=horiz?p.getZ(i):p.getY(i);uv.setXY(i,(u+(anchor?mesh.position.x:0))*12/w,(v+(anchor?mesh.position.y:0))*12/l);}
 g.setAttribute('uv',uv);uv.needsUpdate=true;
}
// Give coincident, same-facing patches one owner in the generated geometry.
// Keep materials, UVs, mesh identity and non-overlapping areas. Opposed faces
// (butt joints) and nearby planes (separate layers) are not coalesced.
export function assignSurfaceOwnership(root,canTrim=()=>true){
 root.updateMatrixWorld(true);
 const tol=1/(1024*12), eps=1e-9, rows=[];
 const cross=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
 const signedArea=p=>p.slice(2).reduce((sum,v,i)=>sum+cross(p[0],p[i+1],v),0);
 root.traverseVisible(m=>{
  if(m.isMesh&&m.geometry.attributes.position)rows.push({m,trim:canTrim(m),order:rows.length,b:new T.Box3().setFromObject(m,true)});
 });
 function faces(row){
  if(row.faces)return row.faces;
  const {m}=row,g=m.geometry,p=g.attributes.position,ix=g.index;
  const vertices=Array.from({length:p.count},(_,i)=>new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld));
  row.faces=[];
  for(let i=0;i<(ix?.count??p.count);i+=3){
   const ids=[0,1,2].map(k=>ix?ix.getX(i+k):i+k),[a,b,c]=ids.map(j=>vertices[j]);
   const u=b.clone().sub(a),v=c.clone().sub(a),n=u.clone().cross(v);
   const aa=u.dot(u),ab=u.dot(v),bb=v.dot(v),det=n.lengthSq();
   if(det<eps*eps)continue;
   const project=p=>{const w=p.clone().sub(a),x=w.dot(u),y=w.dot(v);return [(x*bb-y*ab)/det,(y*aa-x*ab)/det];};
   row.faces.push({ids,a,b,c,n:n.normalize(),project,box:new T.Box3().setFromPoints([a,b,c]),
     mat:g.groups.find(q=>q.start<=i&&i<q.start+q.count)?.materialIndex??0});
   const f=row.faces.at(-1), material=Array.isArray(m.material)?m.material[f.mat]:m.material;
   f.translucent=!!material?.transparent;
  }
  return row.faces;
 }
 // Subtract a convex triangle from a convex fragment: the strips rejected
 // by successive half-planes are disjoint and constitute the difference.
 function carve(poly,cut){
  const result=[];
  if(signedArea(cut)<0)cut.reverse();
  for(let k=0;k<3&&poly.length;k++){
   const a=cut[k],b=cut[(k+1)%3],inward=[],outward=[];
   for(let j=0;j<poly.length;j++){
    const p=poly[j],q=poly[(j+1)%poly.length],dp=cross(a,b,p),dq=cross(a,b,q);
    if(dp>=-eps)inward.push(p);
    if(dp<=eps)outward.push(p);
    if(dp>eps&&dq< -eps||dp< -eps&&dq>eps){
     const at=p.map((x,i)=>x+(q[i]-x)*dp/(dp-dq));inward.push(at);outward.push(at);
    }
   }
   if(signedArea(outward)>eps)result.push(outward);
   poly=inward;
  }
  // A mere shared edge must not retriangulate either member.
  return signedArea(poly)>eps?result:null;
 }
 const sweep=[...rows].sort((a,b)=>a.b.min.x-b.b.min.x);
 for(let i=0;i<sweep.length;i++)for(let j=i+1;j<sweep.length&&sweep[j].b.min.x<=sweep[i].b.max.x+tol;j++){
  const [first,second]=[sweep[i],sweep[j]].sort((a,b)=>a.order-b.order);
  if((!first.trim&&!second.trim)||!first.b.clone().expandByScalar(tol).intersectsBox(second.b))continue;
  for(const a of faces(first))for(const b of faces(second)){
   // Existing geometry is read-only in a scoped pass; otherwise opaque wins.
   const firstOwns=!first.trim||(second.trim&&(!a.translucent||b.translucent));
   const [owner,f]=firstOwns?[a,b]:[b,a];
   if(f.fragments?.length===0||f.n.dot(owner.n)<1-1e-7||!f.box.clone().expandByScalar(tol).intersectsBox(owner.box))continue;
   const vertices=[owner.a,owner.b,owner.c];
   if(vertices.some(v=>Math.abs(v.clone().sub(f.a).dot(f.n))>tol))continue;
   const cut=vertices.map(f.project);
   const fragments=f.fragments??[[[0,0],[1,0],[0,1]]];
   const clipped=fragments.map(p=>carve(p,cut));
   if(clipped.some(p=>p!==null))f.fragments=clipped.flatMap((p,i)=>p??[fragments[i]]);
  }
 }
 for(const {m,faces:fs} of rows){
  if(!fs?.some(f=>f.fragments))continue;
  const old=m.geometry, g=new T.BufferGeometry();
  const attrs=Object.entries(old.attributes).map(([key,a])=>[key,a,[]]);
  let count=0;
  for(const f of fs){
   const start=count;
   for(const polygon of f.fragments??[[[0,0],[1,0],[0,1]]])for(let i=2;i<polygon.length;i++){
    const triangle=[polygon[0],polygon[i-1],polygon[i]];
    if(signedArea(triangle)<=eps)continue;
    for(const [x,y] of triangle){
     for(const [,a,buffer] of attrs)for(let k=0;k<a.itemSize;k++){
      const [v0,v1,v2]=f.ids.map(j=>a.getComponent(j,k));
      buffer.push(v0+(v1-v0)*x+(v2-v0)*y);
     }
     count++;
    }
   }
   if(count>start&&Array.isArray(m.material))g.addGroup(start,count-start,f.mat);
  }
  for(const [key,a,buffer] of attrs)g.setAttribute(key,new T.Float32BufferAttribute(buffer,a.itemSize));
  // Nominal assembly dimensions remain available to the editor and plan QA.
  if(old.parameters)g.parameters=old.parameters;
  g.name=old.name;
  g.computeBoundingBox();g.computeBoundingSphere();m.geometry=g;
  // Several vegetation meshes share original geometries; do not dispose them here.
 }
}
export function group(parent,name){const g=new T.Group();g.name=name;parent.add(g);return g;}
export function box(p,name,w,h,d,x,y,z,mat=stone,finish){const m=new T.Mesh(new T.BoxGeometry(w,h,d),mat);m.position.set(x,y,z);m.name=name;m.castShadow=true;m.receiveShadow=true;p.add(m);if(finish)tag(m,finish);return m;}
function poly(p,name,polygon,top,thickness,mat,finish,hole){
 const shape=new T.Shape(polygon.map(([x,z])=>new T.Vector2(x,-z)));
 if(hole)shape.holes.push(new T.Path(hole.map(([x,z])=>new T.Vector2(x,-z))));
 const geo=new T.ExtrudeGeometry(shape,{depth:thickness,bevelEnabled:false});geo.rotateX(-Math.PI/2);
 if(typeof top==='function'){const a=geo.attributes.position;for(let i=0;i<a.count;i++)a.setY(i,a.getY(i)+top(a.getZ(i),a.getX(i))-thickness);geo.computeVertexNormals();}
 const m=new T.Mesh(geo,mat);m.name=name;if(typeof top==='number')m.position.y=top-thickness;m.receiveShadow=true;m.castShadow=true;p.add(m);if(finish)tag(m,finish);return m;
}
const collider=[];
function wall(p,name,a,b,y,h,thick,category,openings=[],outside=false,base=stone,treatment={}){
 const dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz), angle=-Math.atan2(dz,dx);
 const g=group(p,name);g.userData.editObject=true;g.position.set(a[0],y,a[1]);g.rotation.y=angle;
 const off=outside?-thick/2:0;
 g.userData.renderWall={len, faces:outside?[-thick-1/48]:[-thick/2,thick/2],
  ends:treatment.cornerMiters?[treatment.cornerMiters[0],len+treatment.cornerMiters[1]]:[0,len]};
 const solid=(s,e,lo,hi)=>{
  const split=treatment.finishBreaks?.find(x=>x>s+.001&&x<e-.001);
  if(split!==undefined){solid(s,split,lo,hi);solid(split,e,lo,hi);return;}
  const material=treatment.finishAt?.((s+e)/2)??base;
  if(e-s<.001||hi-lo<.001)return;
  const m=box(g,name,e-s,hi-lo,thick,(s+e)/2,(lo+hi)/2,off,material,category);
  // The traced outer corner stays fixed. Only the two *inner* endpoints
  // move to the common intersection of adjacent offset wall lines.
  if(treatment.cornerMiters){
   const p=m.geometry.attributes.position;
   for(let i=0;i<p.count;i++){
    const x=p.getX(i);
    if(p.getZ(i)<0){
     if(x<0&&s<.001)p.setX(i,x+treatment.cornerMiters[0]);
     if(x>0&&e>len-.001)p.setX(i,x+treatment.cornerMiters[1]);
    }
   }
   m.geometry.computeVertexNormals();
  }
  m.userData.wallSolid=true;m.userData.editableWall=!outside&&category==='interior';
  if(lo===0)m.userData.renderWallBase=[s,e,hi];
  if(category==='exterior'){originalExterior.set(m,material);const module=exteriorUV.get(material);if(module)setUV(m,...module,true);}
  if(outside){
   // The finish face is 1/4 in inside the wall; it does not compete with the substrate.
   const finishDepth=1/48, skin=box(g,'Inside finish',e-s,hi-lo,finishDepth,(s+e)/2,(lo+hi)/2,off-thick/2-finishDepth/2,treatment.liningFinish??stone,'interior');
   if(treatment.liningFinish)preserveFinish(skin);
   if(treatment.cornerMiters){
    const p=skin.geometry.attributes.position;
    for(let i=0;i<p.count;i++){
     const x=p.getX(i);
     if(x<0&&s<.001)p.setX(i,x+treatment.cornerMiters[0]);
     if(x>0&&e>len-.001)p.setX(i,x+treatment.cornerMiters[1]);
    }
    skin.geometry.computeVertexNormals();
   }
   // Render-only lining joint; editable source and previously approved views stay unchanged.
   if(treatment.liningJoins)skin.userData.renderLining={halfWidth:(e-s)/2,halfDepth:finishDepth/2,
    frontShift:[s<.001?treatment.liningJoins[0][1]-treatment.cornerMiters[0]:0,
      e>len-.001?treatment.liningJoins[1][1]-treatment.cornerMiters[1]:0],
    ends:[s<.001?treatment.cornerMiters[0]:0,e>len-.001?treatment.cornerMiters[1]:0]};
   skin.castShadow=false;
  }
  if(lo<5&&hi>1)collider.push({mesh:m});
 };
 let cursor=0;
 const ordered=openings.map(o=>Array.isArray(o)?{startIn:o[0]*len*12-o[1]/2,widthIn:o[1],sillIn:(o[2]??0)*12,headIn:(o[3]??7)*12}:o).sort((a,b)=>a.startIn-b.startIn);
 for(const o of ordered){
  const s=Math.max(cursor,o.startIn/12),e=Math.min(len,(o.startIn+o.widthIn)/12);
  const [sill,head]=[o.sillIn,o.headIn].map(v=>v/12);
  if(e<=s)continue;
  // FPG 446 fixes the span of this bay; the courtyard photos show it as
  // a blind, opaque continuation of the adjacent gray return, not a sash.
  if(treatment.blind && treatment.blind===o.id){
   solid(cursor,s,0,h);solid(s,e,0,h);cursor=e;
   const bay=group(g,`Blind bay · ${o.id}`);bay.userData={openingId:o.id,facade:o.facade,blind:true,deniedBy:treatment.deniedBy};
   continue;
  }
  solid(cursor,s,0,h);solid(s,e,0,sill);cursor=e;
  const before=g.children.length;
  solid(s,e,head,h);
  const lintel=g.children.slice(before).find(m=>m.userData.wallSolid);
  if(lintel){lintel.userData.renderAperture=[s,e,sill,head,o.kind??'door'];}

  if(outside){
   const opening=group(g,`${o.kind} · ${o.id}`);
   opening.userData={openingId:o.id,facade:o.facade,openingKind:openingKind(o.kind),factId:o.factId,
                     planIds:o.planIds??[o.id],openingSource:o.source,heightSource:o.heightSource,src:o.photos?.join('/')??o.source};
   const mid=(s+e)/2,w=e-s,hh=head-sill;
   const frosted=o.kind==='frosted';
   const depth=treatment.flushGlazing||o.kind==='entry'?-.09:off;
   const tint=frosted?privacyGlass:o.kind==='entry'?entryGlass:exteriorGlass;
   const visibleGlass=box(opening,'Glazing',w,hh,.075,mid,(head+sill)/2,depth,tint);visibleGlass.castShadow=false;
   visibleGlass.material=[glass,glass,glass,glass,o.kind==='stacked'?smokedSash:tint,frosted?privacyGlass:o.kind==='entry'?entryGlass:glass];
   const panels=o.kind==='slider'?(o.continuous?4:treatment.glazedBank?2:w>=7?4:2):treatment.split==='vertical'?2:1;
   const bar=(treatment.slimFrame||o.kind==='entry') ? .075 : .12;
   const sashFrame=o.kind==='entry'?entryFrame:frame;
   for(let i=0;i<=panels;i++)box(opening,'Vertical frame',bar,hh,.18,s+bar/2+(w-bar)*i/panels,(head+sill)/2,depth,sashFrame);
   const lights=railStations(o.rails??(o.kind==='stacked'?'offset':treatment.split==='stacked'?'three-stack':treatment.split));
   // Rails butt into continuous stiles; crossing solid boxes leave two coincident skins.
   for(const q of lights)for(let i=0;i<panels;i++){
    const pitch=(w-bar)/panels;
    if(pitch>bar)box(opening,'Horizontal frame',pitch-bar,bar,.18,s+bar/2+pitch*(i+.5),sill+bar/2+(hh-bar)*q,depth,sashFrame);
   }
   if(o.kind==='entry')box(g,'Black entry step',w+.55,.18,1.05,mid,-.09,.50,black);
   if(o.kind==='entry'||o.kind==='slider')box(opening,'Door pull',.07,.48,.09,s+w*.88,sill+3.15,depth+.12,frame);
  }
 }
 solid(cursor,len,0,h);
 return g;
}
export const roofHeight=z=>ROOF-Math.min(.42,Math.max(0,-z)*.017);
function contains(p,x,z){return p.reduce((hit,[a,b],i)=>{const [c,d]=p[(i+1)%p.length];return (b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a?!hit:hit;},false);}
function runBox(p,name,a,b,y,h,d,mat){const m=box(p,name,Math.hypot(b[0]-a[0],b[1]-a[1]),h,d,(a[0]+b[0])/2,y,(a[1]+b[1])/2,mat);m.rotation.y=-Math.atan2(b[1]-a[1],b[0]-a[0]);return m;}
function wire(p,name,points,radius,mat){const m=new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v))),24,radius,5,false),mat);m.name=name;p.add(m);}
function screen(p,a,b,h,mat,solid=false,graded=false){
 const member=(name,y,height,depth)=>graded?fenceMember(p,name,a,b,y,height,depth,mat):runBox(p,name,a,b,GRADE+y,height,depth,mat);
 if(solid)member('Privacy fence panel',h/2,h,.18);
 else for(let y=.25;y<h;y+=.38)member('Horizontal slat',y,.29,.13);
 for(const [x,z] of [a,b])box(p,'Fence post',.24,h,.24,x,(graded?terrainY(x):GRADE)+h/2,z,frame);
}
// Joined line segments as tubes: these remain visible in GLB exports.
function rod(p,name,a,b,r0,r1,mat,sides=6){
 const av=new T.Vector3(...a),bv=new T.Vector3(...b),delta=bv.clone().sub(av);
 const m=new T.Mesh(new T.CylinderGeometry(r1,r0,delta.length(),sides),mat);
 m.position.copy(av.addScaledVector(delta,.5));m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),delta.normalize());
 m.name=name;m.castShadow=r0>.12;m.receiveShadow=true;p.add(m);return m;
}
function canopyTree(site,name,x,z,height,spread,seed,dormant=false){
 const p=group(site,name),r=rng(seed);p.position.set(x,terrainY(x),z);
 p.userData.renderTree={height,diameter:spread*2,seed,dormant};
 const fork=[.37,height*.48,-.22];
 rod(p,'Tree trunk',[0,0,0],[.1,height*.19,-.17],height*.027,height*.022,bark,9);
 rod(p,'Tree trunk',[.1,height*.19,-.17],fork,height*.022,height*.016,bark,8);
 const geo=new T.IcosahedronGeometry(1,1);
 for(let i=0;i<11;i++){
  const angle=i*2.39996,reach=spread*(.27+r()*.48);
  const elbow=[Math.cos(angle)*reach*.48,fork[1]+height*(.07+r()*.15),Math.sin(angle)*reach*.48];
  const tip=[Math.cos(angle)*reach,height*(.69+r()*.28),Math.sin(angle)*reach];
  const base=[fork[0],fork[1]+(i%4)*height*.042,fork[2]];
  rod(p,'Scaffold branch',base,elbow,height*(.007+r()*.006),height*.006,bark);
  rod(p,'Scaffold branch',elbow,tip,height*.006,height*.002,bark);
  for(let j=0;j<5;j++){
   const f=.22+j*.175,start=elbow.map((v,k)=>T.MathUtils.lerp(v,tip[k],f));
   const q=angle+(j%2?1:-1)*(.45+r()*.95);
   const end=[start[0]+Math.cos(q)*spread*(.08+r()*.23),start[1]+height*(.045+r()*.13),start[2]+Math.sin(q)*spread*(.08+r()*.23)];
   rod(p,'Branch',start,end,height*.0026,height*.0007,bark,5);
   if(dormant){
    for(let k=0;k<3;k++){
     const pt=start.map((v,n)=>T.MathUtils.lerp(v,end[n],.43+.2*k));
     rod(p,'Twig',pt,[pt[0]+spread*(r()-.5)*.25,pt[1]+height*(.018+r()*.037),pt[2]+spread*(r()-.5)*.25],height*.001,height*.00024,bark,4);
    }
   }else{
    for(let k=0;k<4;k++){
     const leaf=new T.Mesh(geo,leaves[(i+k)%4]),size=spread*(.10+r()*.13);
     leaf.name='Irregular foliage';leaf.scale.set(size,size*(.55+r()*.35),size*.9);
     leaf.position.set(end[0]+(r()-.5)*size*2,end[1]+(r()-.5)*size*1.4,end[2]+(r()-.5)*size*2);
     leaf.rotation.y=r()*6;leaf.castShadow=true;leaf.receiveShadow=true;p.add(leaf);
    }
   }
  }
 }
}
function yucca(parent,x,z,h,seed,profile={}){
 const p=group(parent,profile.name??'Spiky yucca');p.position.set(x,terrainY(x),z);
 if(profile.src)p.userData.src=profile.src;
 const crowns=profile.crowns??[[.13,h*.62,.15,1]];
 crowns.forEach(([ox,trunk,oz,mult],index)=>{
 const r=rng(seed+index*137);
 if(h>3)rod(p,'Yucca trunk',[0,0,0],[ox,trunk,oz],h*.045*mult,h*.034*mult,bark,8);
 const mats=['#36422b','#475334','#60623c','#7d7c4d'].map(c=>fixed(c,{side:T.DoubleSide}));
 for(let ring=0;ring<4;ring++){
  const verts=[],indices=[];
  for(let j=0;j<22;j++){
   const a=j*2.39996+ring*.55, length=h*mult*(.22+r()*.24),fall=(ring-1.45)*.48+(r()-.5)*.26;
   const spread=Math.sqrt(1-Math.min(.95,fall*fall));
   const dx=Math.cos(a),dz=Math.sin(a),w=h*(.012+r()*.009),start=verts.length/3;
   const cx=ox+dx*.08,cz=oz+dz*.08,cy=trunk-ring*h*.013;
   verts.push(cx,cy,cz,cx+dx*length*.55*spread-dz*w,cy+length*(.12-fall*.42),cz+dz*length*.55*spread+dx*w,
    cx+dx*length*.57*spread,cy+length*(.15-fall*.42),cz+dz*length*.57*spread,
    cx+dx*length*.55*spread+dz*w,cy+length*(.12-fall*.42),cz+dz*length*.55*spread-dx*w,
    cx+dx*length*spread,cy-length*fall,cz+dz*length*spread);
   indices.push(start,start+1,start+2,start,start+2,start+3,start+1,start+4,start+2,start+2,start+4,start+3);
  }
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(verts,3));geo.setIndex(indices);geo.computeVertexNormals();
  const m=new T.Mesh(geo,mats[ring]);m.castShadow=true;m.receiveShadow=true;p.add(m);
 }
 });
}
// A fence's visible members follow the house site's grade, not the carport's
// finished-floor datum. Rack straight runs over each linear grade segment.
function fenceMember(p,name,a,b,y,h,d,mat){
 const t=[0,1,...gradeStations.map(([x])=>(x-a[0])/(b[0]-a[0])).filter(t=>t>0&&t<1)].sort((a,b)=>a-b);
 const lerp=t=>a.map((v,i)=>T.MathUtils.lerp(v,b[i],t));
 return t.slice(1).map((end,i)=>{
  const l=lerp(t[i]),r=lerp(end);
  const m=runBox(p,name,l,r,terrainY((l[0]+r[0])/2)+y,h,d,mat);
  const pos=m.geometry.attributes.position,v=new T.Vector3();m.updateMatrix();
  for(let j=0;j<pos.count;j++){
   v.fromBufferAttribute(pos,j).applyMatrix4(m.matrix);
   pos.setY(j,pos.getY(j)+terrainY(v.x)-terrainY(m.position.x));
  }
  m.geometry.computeVertexNormals();return m;
 });
}
function fencePosts(p,a,b,h,grade=()=>GRADE){
 const n=Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/6);
 for(let i=0;i<=n;i++){
  const x=T.MathUtils.lerp(a[0],b[0],i/n),z=T.MathUtils.lerp(a[1],b[1],i/n);
  box(p,'Black fence frame',.21,h,.21,x,grade(x)+h/2,z,black);
 }
}
function chainLink(site,a,b,h){
 const p=group(site,'Chain-link mesh');fencePosts(p,a,b,h);
 const l=Math.hypot(b[0]-a[0],b[1]-a[1]),metal=fixed('#7b827d',{metalness:.28});
 const pt=(u,y)=>[T.MathUtils.lerp(a[0],b[0],u/l),GRADE+y,T.MathUtils.lerp(a[1],b[1],u/l)];
 rod(p,'Chain-link top rail',pt(0,h),pt(l,h),.065,.065,metal);
 for(const slope of [-1,1])for(let u=-h;u<l+h;u+=.48){
  const lo=Math.max(0,Math.min(u,u+slope*h)),hi=Math.min(l,Math.max(u,u+slope*h));
  if(hi>lo+.04)rod(p,'Galvanized diamond',pt(lo,(lo-u)/slope),pt(hi,(hi-u)/slope),.011,.011,metal,4);
 }
}
// Split at each grade break before triangulating, so no triangle bridges slopes.
function buildTerrain(site, lot, cut){
 const clip=(loop,x,side,k)=>loop.flatMap((p,i)=>{
  const q=loop[(i+1)%loop.length], a=side*(p[k]-x)>=0,b=side*(q[k]-x)>=0;
  return [...(a?[p]:[]),...(a!==b?[p.map((v,j)=>j===k?x:v+(q[j]-v)*(x-p[k])/(q[k]-p[k]))]:[])];
 });
 const yard=group(site,'Orange decomposed granite');
 const breaks=[...new Set([Math.min(...lot.map(p=>p[0])),...gradeStations.map(p=>p[0]),
  ...(cut?[cut.min.x,cut.max.x]:[]),Math.max(...lot.map(p=>p[0]))])].sort((a,b)=>a-b);
 breaks.slice(1).forEach((x,i)=>{
  const left=breaks[i], strip=clip(clip(lot,left,1,0),x,-1,0);
  const loops=cut&&left>=cut.min.x-1e-6&&x<=cut.max.x+1e-6?
   [clip(strip,cut.min.z,-1,1),clip(strip,cut.max.z,1,1)]:[strip];
  for(const loop of loops.filter(p=>p.length>=3)){
   const mesh=poly(yard,'Permit grade surface',loop,(z,X)=>terrainY(X),.24,soil);
   setUV(mesh,58,58);mesh.castShadow=false;mesh.userData.src='2013 permit pp. 9, 12–13, A/B/C section controls';
  }
 });
}
function buildSite(root){
 const site=group(root,'Site · Lot 9');site.userData.orientation='House +X approximately N30°E';
 box(site,'Context ground',270,.2,220,35,GRADE-.42,-14,fixed('#90947a'));
 const lot=[[-27,-33],[100.7,-33],[94.2,12.4],[62,12.4],[56,11.85],[52,11.76],[48,12.4],[43,12.88],[-27.5,12.88],[-31.2,12.3],[-33.1,10.6],[-33.85,8.7]];
 site.userData.terrainLot=lot; // Grade is generated after the approach footprint is known.
 box(site,'Bouldin Avenue',206,.15,27,35,GRADE-.23,27.7,fixed('#525756')).userData.driveSurface='street';
 poly(site,'W Live Oak Street',[[-68,-72],[-43,-72],[-54,15],[-78,15]],GRADE-.14,.14,asphalt);
 const curb=fixed('#c3bdb3');
 runBox(site,'Front curb',[-53,14.4],[59.5,14.4],GRADE-.11,.38,.52,curb);
 runBox(site,'Far curb',[83,14.4],[109,14.4],GRADE-.11,.38,.52,curb);
 const walk=poly(site,'Curving corner concrete sidewalk',[[-47,-42],[-43.4,-42],[-49.7,8.5],[-48.4,11.5],[-44.4,12.85],[59.75,12.85],[59.75,14.55],[-44.8,14.55],[-49.8,13.35],[-52.1,10.35],[-52.9,7.8]],GRADE+.018,.13,curb);walk.castShadow=false;
 const patio=group(site,'Courtyard patio and fences');
 box(patio,'Rectangular concrete patio',17.6,.19,17.4,-11,terrainY(-11)+.08,-10.8,paving);
 for(const xx of [-17,-11,-5])box(patio,'Slab control joint',.026,.006,17.35,xx,terrainY(-11)+.179,-10.8,pavingJoint);
 for(const zz of [-16.5,-10.75,-5])box(patio,'Slab control joint',17.55,.006,.026,-11,terrainY(-11)+.179,zz,pavingJoint);
 for(let x=-22;x<0;x+=3.45)box(patio,'Individual stepping stone',2.52,.15,2.26,x,terrainY(x)+.075,-22,walkway);
 for(let x=4;x<29;x+=2.65)box(patio,'Side path paver',2.43,.13,2.43,x,terrainY(x)+.08,-23.9,walkway);
 const graySlats=fixed('#5e605e');
 const fenceBay=(a,b,h,base=0)=>{
  const src='site_img1.jpg; site_img3.jpg; MLS 037_img38';
  for(let y=base+.18;y<h-.06;y+=.31)for(const m of fenceMember(patio,'Front fence board',a,b,y,.30,.13,graySlats))m.userData.src=src;
  for(const y of [base+.065,h-.08])for(const m of fenceMember(patio,'Black horizontal fence frame',a,b,y,.13,.15,black))m.userData.src=src;
  fencePosts(patio,a,b,h,terrainY);
  if(base)for(const m of fenceMember(patio,'Front fence masonry plinth',a,b,base/2,base,.72,chalk))m.userData.src=src;
 };
 for(const [a,b,h] of [[[-25,-25],[-25,-10],5.55],[[-25,-10],[-25,-2.3],5.55],[[-25,3.7],[-16.5,6.2],5.35],[[-16.5,6.2],[-3,6.2],5.35]]){
  fenceBay(a,b,h,a[0]===-25&&a[1]>=3?.55:0);
 }
 box(patio,'Masonry mailbox wall',.74,5.35,6,-25,GRADE+2.675,.7,chalk).userData.src='site_img1.jpg; MLS hidden-005_img2';
 // Wrap the full-height corner with a short matching masonry return.
 runBox(patio,'Masonry mailbox return',[-25,3.7],[-23.5,4.14],GRADE+2.675,5.35,.74,chalk).userData.src='site_img1.jpg; site_img3.jpg';
 box(patio,'Masonry coping',.95,.19,7.25,-25,GRADE+5.34,.7,chalk);
 box(patio,'Inset mailbox',.1,.54,1.42,-25.41,GRADE+3.76,.28,black);
 const address=group(patio,'Street number plaque');address.position.set(-25.44,GRADE+3.58,1.87);address.rotation.y=-Math.PI/2;
 labelPlaque(address,'900',1.6,1.1,.018);
 screen(patio,[-25,-25],[25,-25],5.8,cedar,false,terrainY);fencePosts(patio,[-25,-25],[25,-25],5.8,terrainY);
 const front=[-3,1.4,5.8,10.2];
 for(let i=1;i<front.length;i++)fenceBay([front[i-1],6.2],[front[i],6.2],5.35);
 const lights=group(patio,'Courtyard string lights'),bulb=fixed('#e1ca99',{emissive:'#ac831f',emissiveIntensity:.27});
 for(let i=0;i<4;i++){
  const a=-15+i*6,b=a+6;
  wire(lights,'Sagging light cord',[[a,GRADE+6,6.08],[(a+b)/2,GRADE+5.45,6.08],[b,GRADE+6,6.08]],.014,black);
  for(let j=1;j<=5;j++){const t=j/6;box(lights,'String bulb',.095,.16,.095,a+6*t,GRADE+5.91-.55*Math.sin(Math.PI*t),6.08,bulb);}
 }
 // P01/P29 independently show a broad multi-crown plant above the mailbox fence.
 // Anchor to the masonry return; the photo-derived crown dimensions are approximate.
 const mailbox=layout.mailboxYucca;
 yucca(patio,mailbox.x,mailbox.z,mailbox.height,731,mailbox);
 for(const [i,[x,z,h]] of [[-5.8,9.8,7.1],[5.5,8,4.4],[19.3,8.2,2.6],[49,4,2.1],[54,6.5,1.5],[-20,-21,7.5],[-17,-22,5.8],[-11,3.9,6.5],[8,-22.9,3.4],[23,-24,2.8],[42,-24,2.8]].entries())yucca(patio,x,z,h,731+(i+1)*45);
 buildNeighbors(site);
 const t=layout.referenceTree;
 canopyTree(site,t.label,...t.at,t.h,t.r,578,true);
 for(const [x,z,h,s,seed] of layout.neighborTrees)canopyTree(site,'Neighbor tree',x,z,h,s,seed);
 buildUtilities(site);
 return site;
}
function buildNeighbors(site){
 const n=layout.neighbor, neighbor=group(site,'Dark-clad neighboring house');
 const whiteSiding=fixed('#d5d4cc'), lowerTop=9.2, edge=n.z+n.d/2;
 box(neighbor,'White lower volume',n.w,lowerTop,n.d,n.x,GRADE+lowerTop/2,n.z,whiteSiding);
 for(let h=.35;h<lowerTop;h+=.38){
  box(neighbor,'Neighbor horizontal siding',n.w+.03,.032,.046,n.x,GRADE+h,edge+.022,fixed('#a7a79e'));
  box(neighbor,'Neighbor horizontal siding',.04,.032,n.d,n.x-n.w/2-.02,GRADE+h,n.z,fixed('#a7a79e'));
 }
 const upper=box(neighbor,'Projecting dark upper neighbor box',n.w-3,n.h-lowerTop,n.d+1.75,n.x-1.5,GRADE+(n.h+lowerTop)/2,n.z+.75,cladding);
 setUV(upper,30,18);
 box(neighbor,'Neighbor metal coping',n.w-2.9,.25,n.d+1.85,n.x-1.5,GRADE+n.h,n.z+.75,charcoal);
 box(neighbor,'Large pale upper wall inset',10.9,8.8,.12,n.x-8.6,GRADE+15.1,edge+1.67,whiteSiding);
 for(const [x,z,turn] of [[n.x+2,edge+1.69,false],[n.x-17,edge+1.69,false],[n.x-n.w/2-.045,n.z-1.2,true]]){
  const m=box(neighbor,'Neighbor stacked sash',turn?.1:2.1,7.15,turn?2.1:.1,x,GRADE+15,z,darkGlass);
  for(const y of [12.1,15,17.9])box(neighbor,'Neighbor sash division',turn?.14:2.1,.13,turn?2.1:.14,x,GRADE+y,z,frame);
 }
 const annexEdge=n.x-n.w/2;
 box(neighbor,'Low neighbor annex',13.5,8.1,13,annexEdge-6.75,GRADE+4.05,n.z+.8,whiteSiding);
 const roof=box(neighbor,'Low metal annex roof',16,.33,13.9,n.x-n.w/2-6,GRADE+8.5,n.z+.8,fixed('#8b8d85'));roof.rotation.x=.09;
 const across=group(site,'Light neighbor beyond the carport');
 box(across,'Light house wall',31,9.8,26,117,GRADE+4.9,-10,fixed('#d0ccba'));
 for(const roll of [-.34,.34]){const x=117+8*Math.sign(roll);box(across,'Pitched gray neighbor roof',18,.31,27.2,x,GRADE+12.3,-10,fixed('#696c68')).rotation.z=-roll;}
 for(const z of [-16,-6,0])box(across,'Neighbor return window',.09,3.5,3.4,101.45,GRADE+5.8,z,darkGlass);
 box(across,'Neighbor lawn',65,.12,38,125,GRADE-.12,-6,fixed('#76814d'));
 // No chain-link: no photo shows one (owner, Dec 11). Site objects need photo evidence (R36).
}
function buildUtilities(site){
 const utilities=group(site,'Overhead utilities'),poles=layout.poles;
 for(const [x,z,h] of poles){rod(utilities,'Utility pole',[x,GRADE,z],[x,GRADE+h,z],.34,.22,bark,10);box(utilities,'Pole crossarm',.28,.21,4.1,x,GRADE+h-.88,z,bark);}
 const [a,b]=poles;
 for(const [dz,dy] of [[-1.6,0],[-.56,-.55],[.5,-.36],[1.51,.22]]){
  const points=Array.from({length:9},(_,j)=>{const t=j/8;return [T.MathUtils.lerp(a[0],b[0],t),GRADE+T.MathUtils.lerp(a[2],b[2],t)+dy-1.05-3.25*Math.sin(Math.PI*t),T.MathUtils.lerp(a[1],b[1],t)+dz];});wire(utilities,'Overhead line',points,.026,frame);
 }
 const g=layout.guy,[px,pz,ph]=poles[g.pole],foot=[g.x,GRADE+.05,g.z],top=[px,GRADE+ph-4,pz];
 rod(utilities,'Diagonal guy wire',foot,top,.030,.030,frame);
 rod(utilities,'Guy-wire yellow sleeve',foot,foot.map((v,i)=>T.MathUtils.lerp(v,top[i],.17)),.066,.066,fixed('#d7ae36'));
}
function buildCarport(root){
 const car=group(root,'Open carport'), {minX,maxX,minZ,maxZ}=layout.carport;
 const x=(minX+maxX)/2,z=(minZ+maxZ)/2,w=maxX-minX,d=maxZ-minZ;
 box(car,'Carport slab',w,.28,d,x,carportFF-.14,z,charcoal).userData.driveSurface='carport';
 const crest=11.55,bottom=10.05,soffitThickness=.36;
 box(car,'Separate carport canopy',w+.32,.43,d+.34,x,crest-.215,z,timber).userData.roofSurface=true;
 for(const zz of [minZ-.14,maxZ+.14])box(car,'Carport fascia',w+.45,crest-bottom,.22,x,(crest+bottom)/2,zz,[coatedEdge,coatedEdge,charcoal,chalk,coatedEdge,coatedEdge]);
 box(car,'Carport fascia',.24,crest-bottom,d+.31,maxX+.16,(crest+bottom)/2,z,[coatedEdge,coatedEdge,charcoal,chalk,coatedEdge,coatedEdge]);
 // Smooth ceiling closes the structural cavity; the visible fixtures sit in its lower plane.
 const soffit=box(car,'Carport soffit',w,soffitThickness,d,x,bottom+soffitThickness/2,z,charcoal);
 soffit.userData.src='site_img4.jpg; site_img6.jpg';
 for(const dx of [-5.6,5.6]){
  const lamp=new T.Mesh(new T.CylinderGeometry(.28,.28,.045,32),fixed('#dedad0',{emissive:'#e9d9b1',emissiveIntensity:.6}));
  lamp.name='Recessed carport light';lamp.position.set(x+dx,bottom-.012,z);lamp.userData.src=soffit.userData.src;car.add(lamp);
 }
 // Behind the slab, not across either open carport edge.
 const rear=group(root,'Photo-supported rear carport screen');
 for(let y=.25;y<5.8;y+=.39)runBox(rear,'Rear screen slat',[minX+.3,minZ-3.65],[maxX-2,minZ-3.65],GRADE+y,.355,.13,cedar).userData.src=soffit.userData.src;
 for(const xx of [minX+.3,x,maxX-2])box(rear,'Rear screen post',.18,5.8,.18,xx,GRADE+2.9,minZ-3.65,frame).userData.src=soffit.userData.src;
 const pierHeight=bottom-GRADE;
 box(car,'Outer rectangular pier',3.25,pierHeight,1.22,maxX-2.1,GRADE+pierHeight/2,maxZ-.85,blockwork);
 // +X points N30°E: tilt the short wall 30° toward -Z to run north–south.
 box(car,'Gray carport wall',3.25,pierHeight,.65,maxX-2.1,GRADE+pierHeight/2,minZ+3.1,grayBlock).rotation.y=Math.PI/6;
 box(car,'Northwest corner support',.48,pierHeight,.48,maxX-.4,GRADE+pierHeight/2,minZ+.35,grayBlock);
 const rocks=group(car,'Rock garden behind carport');const random=rng(827);
 for(let i=0;i<180;i++){const r=.14+random()*.26,m=new T.Mesh(new T.IcosahedronGeometry(r,0),i%2?stone:grayBlock);const xx=minX+random()*w;m.position.set(xx,terrainY(xx)+r*.45,minZ-.3-random()*3);m.scale.y=.65;rocks.add(m);}
 // West lot-line fence continues only to the house-side edge of the carport garden.
 screen(root,[25,-25],[minX-1,-25],5.8,cedar);
 const path=group(root,'Entry approach');
 const approach=layout.approach, floor=plan.floors[approach.floor];
 const [x0,z0]=floor.outline[approach.wall], [x1,z1]=floor.outline[(approach.wall+1)%floor.outline.length];
 const length=Math.hypot(x1-x0,z1-z0), ux=(x1-x0)/length, uz=(z1-z0)/length;
 const entry=facadeOpenings(approach.floor,approach.wall).find(o=>o.id===approach.entryId);
 if(!entry || approach.photoIds.length<2 || approach.arrival!=='carport-house-edge' || Math.abs(ux)<.001)throw Error('Missing entry approach anchors');
 const runEnd=(minX-x0)/ux, door=(entry.startIn+entry.widthIn/2)/12;
 const {landing,walk,steps}=entryRun({...approach,door,runEnd,threshold:entry.sillIn/12,arrival:carportFF});
 const point=(s,n)=>[x0+s*ux-n*uz,z0+s*uz+n*ux];
 const normalA=approach.edgeOffset, normalB=normalA+approach.width;
 const base=Math.min(carportFF,terrainY(x0+landing.start*ux))-.25;
 const paving=(name,role,{start,end},startTop,endTop)=>{
  const loop=[point(start,normalA),point(end,normalA),point(end,normalB),point(start,normalB)];
  const m=poly(path,name,loop,base+1,1,charcoal), attr=m.geometry.attributes.position;
  m.position.y=0;
  for(let i=0;i<attr.count;i++){
   const s=(attr.getX(i)-x0)*ux+(attr.getZ(i)-z0)*uz;
   if(attr.getY(i)>.5)attr.setY(i,T.MathUtils.lerp(startTop,endTop,T.MathUtils.clamp((s-start)/(end-start),0,1)));
   else attr.setY(i,base);
  }
  m.geometry.computeVertexNormals();
  Object.assign(m.userData,{approachRole:role,src:[...approach.photoIds,approach.datum].join('; '),photoIds:approach.photoIds});
 };
 paving('Entry walkway landing','landing',landing,landing.top,landing.top);
 paving('Stepped concrete walk','walk',walk,walk.startTop,walk.endTop);
 for(const step of steps)paving('Stepped concrete walk','tread',step,step.top,step.top);
 // House return is the FPG x=830 wall; the low utilities face into the bay.
 for(const [zz,h] of [[-12,1.34],[-11.35,1.08],[-10.65,1.46]]){
  const m=new T.Mesh(new T.CylinderGeometry(.15,.15,.17,14),charcoal);m.rotation.z=Math.PI/2;m.position.set(minX+.12,GRADE+h,zz);m.name='Utility fitting on house return';car.add(m);
 }
 const {streetZ,apronZ}=layout.driveway;
 poly(car,'Driveway paving',[[minX,maxZ-.02],[maxX,maxZ-.02],[maxX,apronZ+.04],[minX+.3,apronZ+.04],[minX+.06,apronZ-2],[minX-.43,apronZ-3.3],[minX-.58,apronZ-4.65]],GRADE+.035,.14,charcoal).userData.driveSurface='driveway';
 poly(car,'Concrete curb apron',[[minX,apronZ],[maxX,apronZ],[maxX+.65,streetZ+.07],[minX-.65,streetZ+.07]],zz=>GRADE+.04-(zz-apronZ)*.045,.14,walkway).userData.driveSurface='driveway';
 for(const dx of [-5.8,5.8]){
  box(car,'Gravel driveway channel',1.28,.018,apronZ-maxZ+.09,x+dx,GRADE+.051,(apronZ+maxZ)/2,grayBlock).userData.driveSurface='driveway';
  for(let j=0;j<65;j++){
   const pebble=new T.Mesh(new T.IcosahedronGeometry(.075+random()*.08,0),j%3?grayBlock:stone);
   pebble.position.set(x+dx+(random()-.5)*1.0,GRADE+.065,maxZ+.2+random()*(apronZ-maxZ-.4));pebble.scale.y=.55;car.add(pebble);
  }
 }
 return car;
}
// Presentation only. Extents and existence come from the reconciled wall inventory.
const openingStyles={
 // No 'street-left' window: the FPG floor plan shows no opening on the street wall between the fireplace and the entry (R42).
 'street-right':{rails:'three-stack'},
 // P02 shows the two dividers toward the sill; other views confirm three lights.
 'upper-left':{rails:[0,.17,.43,1]},
 'upper-middle':{facade:'Bouldin'},
 'patio-door':{facade:'Live Oak end',kind:'slider',continuous:true},
};
export function facadeOpenings(floor,j){
 const f=plan.floors[floor], a=f.outline[j], b=f.outline[(j+1)%f.outline.length];
 return resolveOpenings(f.openings[j]??[],openingFacts[`${floor+1}:${j+1}`],
   Math.hypot(b[0]-a[0],b[1]-a[1]),openingStyles);
}
export function createHouse(root){
 const site=buildSite(root);
 const levels=plan.floors.map((f,i)=>{
  const y=i?FF2:0,g=group(root,i?'Upper floor':'Ground floor');
  const hole=i?plan.stair.hole:null;
  // Structure and finish are separate: the slab edge is part of the facade (stucco above,
  // concrete at grade); only a thin top skin takes the floor finish, so a floor
  // texture can never wrap the outside of the house as a band (R24).
  poly(g,'Floor structure',f.outline,y-.06,i?FF2-10-.06:3,i?chalk:grayBlock,null,hole);
  const primary=i&&rooms.floors[i].rooms.find(r=>r.id==='r1_1');
  const atlas=floorAtlas(f.outline,primary?.poly,swatch('white'));
  const floor=poly(g,'Floor slab',f.outline,y,.06,atlas.mat,'floors',hole);
  atlas.uv(floor);preserveFinish(floor,atlas.uv);
  // The ordered perimeter keeps each thick masonry run inward of the measured face.
  f.outline.forEach((a,j)=>{
   const b=f.outline[(j+1)%f.outline.length];
   const dark=i&&[2,3,6,8].includes(j), masonry=!i&&[8,9,10,11].includes(j);
   const treatment=i?{
    split:j===9?'vertical':dark&&j!==6?'stacked':j===6?'vertical':'horizontal',slimFrame:true,flushGlazing:j===2
   }:j===11?{flushGlazing:true,glazedBank:true}:{};
   if(!f.facadeDepths[j])return;
   const n=f.outline.length, prev=(j+n-1)%n, next=(j+1)%n;
   const len0=Math.hypot(b[0]-a[0],b[1]-a[1]);
   const ux=(b[0]-a[0])/len0,uz=(b[1]-a[1])/len0;
   // Orthogonal measured perimeter; concave returns extend the inner edge.
   const prevVec=a.map((v,k)=>v-f.outline[prev][k]);
   const nextVec=f.outline[(j+2)%n].map((v,k)=>v-b[k]);
   const inset=([x,z],depth)=>Math.sign(ux*z-uz*x)*depth;
   treatment.cornerMiters=[inset(prevVec,f.facadeDepths[prev]),inset(nextVec,f.facadeDepths[next])];
   treatment.liningJoins=liningJoins(f.outline,f.facadeDepths,j,1/48);
   // P14 shows the green wall at upper end window F2-W09-47.
   if(i&&j===9)treatment.liningFinish=bedroomGreen;
   // Photo 4: dark cladding wraps the broad shoulder; keep the narrow gray return.
   const finish=dark?cladding:!i&&j===9?sliderHead:masonry?blockwork:!i&&[4,5].includes(j)?entryPanel:chalk;
   const openings=facadeOpenings(i,j);
   const facade=wall(g,`Facade ${j+1}`,a,b,y,i?CEILING2-FF2:10,f.facadeDepths[j],'exterior',openings,true,finish,treatment);
   const len=Math.hypot(b[0]-a[0],b[1]-a[1]);
   // Where the upper stair void crosses a lower exterior wall, the upper
   // slab does not close that wall head. Continue the wall through the rim
   // zone only at the void crossing; do not change the opening or the stair.
   if(!i&&plan.stair?.hole?.length){
    const ring=plan.stair.hole, stations=[0,len];
    const local=([x,z])=>[(x-a[0])*ux+(z-a[1])*uz,(z-a[1])*ux-(x-a[0])*uz];
    const points=ring.map(local);
    points.forEach(([s,n],k)=>{
     const [e,m]=points[(k+1)%points.length];
     if((n>0)!==(m>0)){
      const u=s+(e-s)*n/(n-m);
      if(u>0&&u<len)stations.push(u);
     }
    });
    stations.sort((a,b)=>a-b);
    for(let k=1;k<stations.length;k++){
     const lo=stations[k-1],hi=stations[k], mid=(lo+hi)/2;
     if(hi-lo>1e-5&&contains(points,mid,0)){
      const d=f.facadeDepths[j], h=FF2-10;
      const rim=box(facade,'Wall head at stair void',hi-lo,h,d,mid,10+h/2,-d/2,finish);
      rim.userData.src='Lower exterior wall and measured upper stair opening';
     }
    }
   }
   if(!i&&j===4){
    // Finish the exposed slab face without moving either the slab or grade datum.
    box(facade,'Dark foundation finish',len,1.94,.024,len/2,-1.03,.001,charcoal)
      .userData.src='P03/P04/P11/P16/P42: dark exposed base below the panel zone';
   }
   if(!i&&j===2){
    // The measured wall jog is the mass. Finish its actual exposed face,
    // not a second box floating over a full-width masonry skin.
    facade.userData.feature='fireplace-mass';
    facade.userData.src='FPG 7B/7C; P02/P16; BRIEF-v4#11';
   }
   if(!i&&j===4){
    box(facade,'Entry canopy',28,.74,2.8,33.9,10.08,1.0,chalk);
    for(const x of [14.0,26.2,36.35,44.7]){
     box(facade,'Black wall sconce',.42,.88,.30,x,6.47,.17,black).userData.src='P42: four fixtures indexed by the entry and tall ground sash';
     box(facade,'Sconce diffuser',.25,.12,.24,x,6.11,.18,fixed('#d5c4a2')).userData.src='P42';
    }
   }
   const slider=!i&&j===11&&openings.find(o=>o.kind==='slider');
   if(slider){
    const mid=(slider.startIn+slider.widthIn/2)/12, width=slider.widthIn/12;
    const band=box(facade,'Wood siding band below upper stucco',width+.5,2.74,.045,mid,8.63,.023,sliderHead);
    band.userData.claddingModuleIn=[32,8];band.userData.src='site_img1.jpg / MLS 038_img39';setUV(band,32,8,true);

    box(facade,'Black slider threshold',width,.20,.94,mid,-.016,-.44,black);
   }
  });
  f.interior.forEach(({handle,ends,thickness,openings,heightFraction})=>wall(g,`Partition ${handle}`,...ends,y,heightFraction!=null?heightFraction*FF2:i?CEILING2-FF2:10,thickness,'interior',openings));
  return g;
 });
 buildInterior(levels,{box,group,preserveFinish,setUV},{FF2});
 const roof=group(root,'Sloped roof and parapet');const [lower,outline]=plan.floors.map(f=>f.outline);
 // Partition the exposed part of the orthogonal lower outline into cells;
 // the upper slab covers the overlap, not the ground-only setbacks.
 const axes=[0,1].map(k=>[...new Set([...lower,...outline].map(p=>p[k]))].sort((a,b)=>a-b));
 for(let i=1;i<axes[0].length;i++)for(let j=1;j<axes[1].length;j++){
  const [a,b]=axes[0].slice(i-1,i+1),[c,d]=axes[1].slice(j-1,j+1),x=(a+b)/2,z=(c+d)/2;
  if(contains(lower,x,z)&&!contains(outline,x,z))
   poly(roof,'Lower setback roof',[[a,c],[b,c],[b,d],[a,d]],zz=>11.52+zz*.008,1.5,chalk).userData.roofSurface=true;
 }
 // Keep the cream silhouette level, independent of the concealed drain plane.
 const parapetTop=parapet;
 // Miter the *inside* edge of the parapet; the outside edge is exactly
 // the DXF face, including corners. The measured outline is orthogonal.
 const inward=outline.map(([x,z],i)=>{
  const [X,Z]=outline[(i+1)%outline.length],len=Math.hypot(X-x,Z-z);
  return [(Z-z)/len,(x-X)/len];
 });
 const inner=outline.map((p,i)=>p.map((v,j)=>v+.77*(inward[i][j]+inward[(i+outline.length-1)%outline.length][j])));
 // The roof terminates at the parapet's inside face; the two shells share only an opposed seam.
 poly(roof,'Drainage roof',inner,roofHeight,.7,asphalt).userData.roofSurface=true;
 outline.forEach((a,i)=>{
  const j=(i+1)%outline.length;
  const edge=poly(roof,'Flush stucco parapet',[a,outline[j],inner[j],inner[i]],parapetTop,parapetTop-CEILING2,chalk);
  Object.assign(edge.userData,{roofSurface:true,upperEdge:true,facadeIndex:i+1});
 });
 Object.assign(box(roof,'Masonry rooftop projection',3.1,2.55,2.6,44.3,23.28,-15.1,stone).userData,{roofSurface:true,src:'2013 permit elevations; BRIEF.md'});
 // Inset bay surround (owner photos 1–3): follow only the dark main
 // elevation and its carport return. The DXF wall planes stay unchanged.
 const surroundSource='owner:BRIEF-v4#8; site photos 1–3';
 for(const i of [2,3]){
  const facade=levels[1].getObjectByName(`Facade ${i+1}`);
  const span=Math.hypot(...outline[i].map((v,j)=>v-outline[i+1][j]));
  for(const [name,height,depth,y] of [['Upper projecting soffit',1.94,.86,parapetTop-1.94/2],['Overhang edge',1.64,.75,FF2-.82]]){
   // Close the outside corner without adding a band to the white walls.
   const extra=i===2?depth:0;
   const band=box(facade,name,span+extra,height,depth,(span+extra)/2,y-FF2,depth/2,chalk);
   band.userData.src=surroundSource;
   if(name==='Upper projecting soffit')band.userData.roofSurface=true;
  }
  if(i===3){
   // End leg closes the cream surround on the carport return. Keep it
   // outside the measured dark wall, away from the window jambs.
   box(facade,'Inset frame return',.82,CEILING2-FF2,.86,span-.41,(CEILING2-FF2)/2,.41,chalk).userData.src=surroundSource;
  }
 }
 const car=buildCarport(root);
 // The orthogonal site adapter gives the built walk exclusive ownership of its footprint.
 const cut=new T.Box3().setFromObject(root.getObjectByName('Entry approach'),true);
 buildTerrain(site,site.userData.terrainLot,cut);
 assignSurfaceOwnership(root);
 return {site,levels,roof,car};
}
export function walkObstacles(level){return collider.map(o=>o.mesh).filter(m=>{if(!m.visible)return false;let g=m;while(g){if(g===level)return true;g=g.parent;}return false;}).map(m=>new T.Box3().setFromObject(m));}
function crown(g,name,large){
 const r=rng(167),s=large?1:.46;
 box(g,'Trunk',1.15*s,10*s,1.05*s,0,5*s,0,bark);
 for(let i=0;i<(large?14:7);i++){
  const a=i*2.39996,l=(i?2+r()*6:0)*s,mesh=new T.Mesh(new T.IcosahedronGeometry(3+r()*2.5,2),leaves[i%4]);
  mesh.name=name;mesh.position.set(Math.cos(a)*l,(9.5+r()*6)*s,Math.sin(a)*l);mesh.scale.set(1.15*s,.66*s,1.08*s);mesh.castShadow=true;mesh.receiveShadow=true;g.add(mesh);
 }
}
function labelPlaque(g,text,w,h,d,offset=.009){
 const c=document.createElement('canvas');c.width=512;c.height=96;const ctx=c.getContext('2d');ctx.fillStyle='#242e2b';ctx.fillRect(0,0,512,96);ctx.font='42px sans-serif';ctx.fillStyle='#fff9eb';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(text,256,48,476);
 const mesh=new T.Mesh(new T.PlaneGeometry(Math.min(w*.84,3),Math.min(.46,h*.32)),new T.MeshBasicMaterial({map:texture(c)}));mesh.name='Label';mesh.position.set(0,h*.68,d/2+offset);g.add(mesh);
}
export function renderObject(parent,o,deckY,context){
 const g=group(parent,o.label||o.type);g.userData.objectId=o.id;g.userData.src='User design concept';if(o.type==='tub')g.userData.warning='Needs an engineer to check';
 const w=o.w/12,d=o.d/12,h=o.h/12,mat=fixed(o.color);
 if(o.module){
  const cap=o.module.kind==='base'?1.5/12:0,bh=h-cap;
  box(g,'Cabinet box',w,bh,d,0,bh/2,0,mat,o.finish?'cabinets':undefined);
  const drawers=o.module.style==='drawers'?3:1;
  for(let i=0;i<drawers;i++){
   const cy=(i+.5)*bh/drawers,fh=bh/drawers-.035;
   box(g,o.module.style==='drawers'?'Drawer front':'Door front',w-.032,fh,.047,0,cy,d/2-.022,mat,o.finish?'cabinets':undefined);
   if(o.module.style==='shaker')box(g,'Inset panel',w-.34,fh-.34,.009,0,cy,d/2+.004,mat,o.finish?'cabinets':undefined);
   box(g,'Pull',.29,.041,.072,0,cy+Math.min(.44,fh*.28),d/2+.041,frame);
  }
  if(cap)box(g,'Worktop',w,cap,d,0,h-cap/2,0,stone,'counters');
  if(o.productUrl)g.userData.productUrl=o.productUrl;
  return g;
 }

 if(o.type==='deck')buildDeck(g,context.roof,o,mat,poly,box,frame,glass,context.access);
 else if(o.shopId&&o.type==='appliance'&&context.shopRangeMesh){context.shopRangeMesh(g,o,box);Object.assign(g.userData,{productUrl:o.productUrl,dimensionsIn:[o.w,o.d,o.h],replaces:o.replaces||null});}
 else if(o.type==='lounge'){
  box(g,'Lounge base',w,.32,d,0,.36,0,frame);box(g,'Seat cushion',w-.12,.26,d-.15,0,.65,0,mat);
  box(g,'Back cushion',w-.12,.26,d*.34,0,.99,-d*.31,mat).rotation.x=.49;
 }
 else if(o.type==='tree'||o.type==='liveoak')crown(g,'Oak canopy',o.type==='liveoak');
 else if(o.type==='plant'){for(let i=0;i<5;i++){const m=new T.Mesh(new T.IcosahedronGeometry(.65,1),leaves[i%4]);m.position.set(Math.cos(i*2)*.45,.66+Math.sin(i)*.18,Math.sin(i*2)*.45);m.castShadow=true;g.add(m);}}
 else if(o.type==='fence'){
  for(let i=0;i<3;i++)box(g,'Fence rail',w,.31,.14,0,.75+i*1.75,0,mat);
  const n=Math.ceil(w/6);for(let i=0;i<=n;i++)box(g,'Fence post',.29,4.6,.29,-w/2+i*w/n,2.3,0,mat);
 }else if(o.type==='extstairs'){
  buildExteriorStairs(g,deckY-context.stairBase,box,frame);
 }else if(o.type==='tub'){
  box(g,'Spa shell',8,2.65,8,0,1.325,0,mat);box(g,'Water',7.3,.06,7.3,0,2.71,0,water);
  for(const s of [-1,1]){box(g,'Spa rim',8,.35,.35,0,2.825,s*3.825,mat);box(g,'Spa rim',.35,.35,7.3,s*3.825,2.825,0,mat);}
 }else{
  const k=['cabinet','island','outdoor'].includes(o.type), cap=k?Math.min(.13,h/3):0;
  box(g,'Body',w,h-cap,d,0,(h-cap)/2,0,mat,k&&o.finish?'cabinets':undefined);
  if(k){box(g,'Worktop',w+.03,cap,d+.03,0,h-cap/2,0,stone,o.level==='roof'?undefined:'counters');box(g,'Pull',.38,.065,.1,0,h-.42,d/2+.035,frame);}
  if(o.type==='appliance'||o.productUrl)labelPlaque(g,o.label,w,h,d,.001);
  if(o.productUrl)Object.assign(g.userData,{productUrl:o.productUrl,dimensionsIn:[o.w,o.d,o.h],replaces:o.replaces||null});
 }
 return g;
}
export function worldY(o,deckY){return o.level==='roof'?deckY:o.level==='yard'?terrainY(o.x):o.level===1?FF2:0;}
export {plan};
