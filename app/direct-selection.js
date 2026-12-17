import * as T from 'three';
import {palette,finishMaterial,setUV} from './model.js';
import {roomFloorPatch} from './design-surfaces.js';

const targetsOf=s=>s?[{id:s.id,...(s.face?{face:s.face}:{})},...(s.extra??[]).map(x=>typeof x==='string'?{id:x}:x)]:[];
const pack=([first,...extra])=>first?{...first,...(extra.length?{extra:extra.map(s=>s.face?s:s.id)}:{})}:null;
const faceKey=f=>f?`${f.part}:${f.tris[0]}`:'';
const targetKey=s=>JSON.stringify([s.id,faceKey(s.face)]);

// Stable source identities: placed objects have UUIDs; modeled parts use their
// source hierarchy and construction order, not runtime Three.js IDs.
export function directSelection({root,levels,roof,rooms,roomContains,floorHit,floorRows,placed,sculpture,removeSculpture,afterDelete,canvas,camera,ray,visible,enabled,walking,canRotate,draggable,canLift,design,nodes,surface,persist,status,changed,legacy,shopOwnsSelection,redraw,wallPicked,applied,removePlaced}){
 const paintOriginal=new Map(), floorPaint=new Map();
 const sources=new Map(), sourceByMesh=new WeakMap(), dynamic=new Map(), original=new Map(), hidden=new Set();
 const toolbar=document.getElementById('selected-panel'), label=document.getElementById('selection-label');
 const overlay=new T.Group();overlay.name='Selection highlight';root.parent.add(overlay);
 let selection=null,gesture,tap,visual,anchor,spin,spotlit=null,pending=null,lift=null,liftMessage='';
 const icon=document.createElement('canvas');icon.width=icon.height=96;
 const ink=icon.getContext('2d');ink.beginPath();ink.arc(48,48,45,0,2*Math.PI);ink.fillStyle='#36594a';ink.fill();ink.lineWidth=5;ink.strokeStyle='#fffef9';ink.stroke();
 ink.beginPath();ink.arc(48,48,22,.2,5.4);ink.lineWidth=6;ink.stroke();ink.beginPath();ink.moveTo(66,25);ink.lineTo(68,41);ink.lineTo(52,37);ink.fillStyle='#fffef9';ink.fill();
 const handle=new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(icon),depthTest:false,depthWrite:false,transparent:true,sizeAttenuation:false}));
 handle.name='Rotate selection handle';handle.renderOrder=40;handle.visible=false;overlay.add(handle);
 const extraVisuals=[];
 const addButton=document.getElementById('pt-add');
 const liftButton=document.getElementById('lift-handle'), liftHint=document.getElementById('lift-hint'), liftReadout=document.getElementById('lift-readout');
 const guide=document.getElementById('selection-guide'),faceHandle=document.getElementById('face-handle'),faceHint=document.getElementById('face-hint'),actionHint=document.getElementById('selection-action-hint'),receipt=document.getElementById('selection-action-result');
 let faceDrag;
 const report=text=>{receipt.textContent=text;status(text);};
 const unavailable=()=>!enabled()||legacy()||shopOwnsSelection()||!!document.querySelector('#pt-review:not([hidden])');
 const adding=()=>addButton.getAttribute('aria-pressed')==='true';
 const closeWalls=()=>{if(!document.getElementById('wf-chat').hidden)document.getElementById('wf-close').click();};
 addButton.onclick=()=>{flushPending();tap=null;if(!adding())closeWalls();addButton.setAttribute('aria-pressed',String(!adding()));};
 function wallName(owner,i){
  const {len,faces}=owner.userData.renderWall;
  const level=i===0?'Ground floor':i===1?'Upper floor':`Floor ${i+1}`;
  const candidates=rooms.filter(r=>r.level===i&&!/^(other|room|unknown)$/i.test(r.name));
  const labels=[];
  owner.updateWorldMatrix(true,false);
  for(const side of [-1,1]){
   const hits=new Map();
   for(const t of [.25,.5,.75])for(const gap of [.2,.5,1,1.5]){
    const p=owner.localToWorld(new T.Vector3(len*t,0,side*(Math.abs(faces[1])+gap)));
    const room=candidates.find(r=>roomContains(p.x,p.z,r.poly));
    if(room){hits.set(room.name,(hits.get(room.name)||0)+1);break;}
   }
   const best=[...hits].sort((a,b)=>b[1]-a[1])[0];
   if(!best)continue;
   const n=new T.Vector3(0,0,-side).transformDirection(owner.matrixWorld);
   const dir=Math.abs(n.x)>Math.abs(n.z)?(n.x>0?'east':'west'):(n.z>0?'south':'north');
   labels.push(`${best[0][0].toUpperCase()+best[0].slice(1)} · ${dir} wall`);
  }
  return labels.length?labels[0]:`${level} · ${Math.abs(Math.sin(owner.rotation.y))>.707?'north–south':'east–west'} interior wall`;
 }
 function register(m,id,owner,idOwner,name){
  if(!sources.has(idOwner))sources.set(idOwner,{name, owner, parts:new Map()});
  sources.get(idOwner).parts.set(id,m);sourceByMesh.set(m,{id,idOwner});
 }
 // A wall owns its attached openings; an opening can also be selected on its own.
 for(const [i,level] of [...levels,roof].entries()){
  function visit(n,path,owner,ownerId){
   if(n.userData.editObject){owner=n;ownerId=path;}
   if(n.isMesh){
    const opening=n.parent.userData.openingId, cabinet=n.userData.cabinet??n.userData.editAssembly, wall=n.userData.wall;
    const idOwner=opening?`${i}:opening:${opening}`:cabinet?.module?cabinet.module.replace(/^(\d+):/,'$1:cabinet-module:'):cabinet?`${i}:cabinet:${cabinet.id}`:wall?`${i}:wall:${wall}`:ownerId??path;
    const fallback=n.userData.room?`${n.userData.room} floor`:n.userData.kind==='glass'?'Window':n.userData.fixture||n.userData.kind||'House part';
    register(n,path,opening?n.parent:owner??n,idOwner,opening?n.parent.name.replace(/ · .*$/,''):cabinet?.moduleLabel??cabinet?.label??owner?.name??(n.name||fallback));
    if(!opening&&/^Partition /.test(owner?.name)&&owner.userData.renderWall){
     const source=sources.get(idOwner);
     if(!source.tooltip){source.tooltip=owner.name;source.name=wallName(owner,i);}
    }
    if(cabinet?.module){ // Replay older whole-run edits without exposing that alias for picking.
     const key=`${i}:cabinet:${cabinet.id}`;
     if(!sources.has(key))sources.set(key,{name:cabinet.label,owner:n,parts:new Map(),alias:true});
     sources.get(key).parts.set(path,n);
    }
   }
   n.children.forEach((c,j)=>visit(c,`${path}.${j}`,owner,ownerId));
  }
  visit(level,`part:${i}`);
 }
 // The site and carport are outside the story/roof trees. Keep existing IDs intact.
 function siteVisit(n,path){
  if(n===placed||levels.includes(n)||n===roof||n.name==='Floor finish patches')return;
  if(n.isMesh&&!sourceByMesh.has(n)&&!n.userData.guide&&n.geometry)
   register(n,path,n,path,n.name||n.userData.kind||n.parent.name||'Site surface');
  n.children.forEach((child,i)=>siteVisit(child,`${path}.${i}`));
 }
 siteVisit(root,'site');
 function partsFor(n){const p=new Map();n.traverse(m=>{if(m.isMesh)p.set(String(p.size),m);});return p;}
 function index(){
  dynamic.clear();
  const bloom=sculpture();if(bloom)dynamic.set(bloom.userData.surfaceId,{owner:bloom,name:"Bloom",parts:partsFor(bloom),sculpture:true});
  for(const [id,n] of nodes()){const key=`object:${id}`;dynamic.set(key,{owner:n,name:n.name,parts:partsFor(n)});}
  for(const {id,m,name,room} of floorRows()){dynamic.set(id,{owner:m,name,room,parts:new Map([[String(m.size),m]])});}
  for(const row of surface().displayRows()){
   const key=row.id;dynamic.set(key,{owner:row.display,name:row.name,parts:partsFor(row.display)});
  }
 }
 function row(id){return dynamic.get(id)??sources.get(id);}
 function members(r){
  // Opening members are independently selectable, but the wall group also
  // carries them, as well as its finish skins, when translated or deleted.
  return r.owner.userData.editObject?partsFor(r.owner):r.parts;
 }
 function movingTargets(r){return r.owner.isMesh?[...members(r).values()]:r.owner.userData.editObject||dynamicHasOwner(r.owner)?[r.owner]:[...members(r).values()];}
 function dynamicHasOwner(n){return [...dynamic.values()].some(r=>r.owner===n);}
 function baseline(n){if(!original.has(n))original.set(n,{position:n.position.clone(),rotation:n.quaternion.clone(),scale:n.scale.clone(),geometry:n.geometry});return original.get(n);}
 function clearPaint(){
  for(const [m,b] of paintOriginal){if(m.geometry!==b.geometry)m.geometry.dispose();m.geometry=b.geometry;m.material=b.material;for(const mat of b.owned){mat.map?.dispose();mat.dispose();}}
  paintOriginal.clear();
  for(const m of floorPaint.values()){m.removeFromParent();m.geometry.dispose();m.material.map?.dispose();m.material.dispose();}floorPaint.clear();
 }
 function paint(r,op){
  const f=op.face;
  if(r.room){
   let m=floorPaint.get(op.target);
   if(!m){m=roomFloorPatch(root,r.room,r.room.y+.011);floorPaint.set(op.target,m);m.userData.designLevel=r.room.level;}
   m.material.map?.dispose();m.material.dispose();
   m.material=op.finish?finishMaterial({key:op.finish}):new T.MeshStandardMaterial({color:op.color,roughness:.8});
   m.material.name=op.finish?palette[op.finish][0]:op.color;
   if(op.finish){m.updateWorldMatrix(true,false);setUV(m,...palette[op.finish].slice(1,3),false,true);}
   return;
  }
  for(const m of f?[r.parts.get(f.part)]:op.counterPart?[r.parts.get(op.counterPart)]:members(r).values()){
   if(op.counterPart&&m?.userData.surface!=='counters')continue;
   if(!m?.isMesh||f&&!validFace(m,f))continue;
   if(!paintOriginal.has(m))paintOriginal.set(m,{geometry:m.geometry,material:m.material,owned:[]});
   const b=paintOriginal.get(m),base=Array.isArray(m.material)?m.material:[m.material];
   const mat=op.finish?finishMaterial({key:op.finish}):new T.MeshStandardMaterial({color:op.color,roughness:.8,side:base[0]?.side});
   mat.name=op.finish?palette[op.finish][0]:op.color;b.owned.push(mat);
   if(!f&&!op.finish){m.material=mat;continue;}
   const old=m.geometry, selected=new Set(f?.tris),groups=Array.isArray(m.material)?old.groups.map(x=>({...x})):[];
   // Keep geometry used for picking stable; face indices refer to the original triangle order.
   m.geometry=f&&op.finish&&old.index?old.toNonIndexed():old.clone();
   if(op.finish){
    setUV(m,palette[op.finish][1],palette[op.finish][2],false,false);
    const uv=m.geometry.attributes.uv, originalUV=old.attributes.uv;
    if(f&&originalUV&&!m.geometry.index){for(let i=0;i<uv.count;i++)if(!selected.has(Math.floor(i/3))){const at=old.index?old.index.getX(i):i;uv.setXY(i,originalUV.getX(at),originalUV.getY(at));}uv.needsUpdate=true;}
   }
   if(old!==b.geometry)old.dispose();
   if(!f){m.material=mat;continue;}
   const out=m.geometry;out.clearGroups();let start=0,last=-1;
   for(let i=0,n=(out.index?.count??out.attributes.position.count)/3;i<=n;i++){
    const val=i===n?-1:selected.has(i)?base.length:groups.find(x=>i*3>=x.start&&i*3<x.start+x.count)?.materialIndex??0;
    if(val!==last){if(last>=0)out.addGroup(start*3,(i-start)*3,last);start=i;last=val;}
   }
   m.material=[...base,mat];
  }
 }
 function reset(){
  cancelDrag();
  clearPaint();
  for(const [m,s] of original){m.position.copy(s.position);m.quaternion.copy(s.rotation);m.scale.copy(s.scale);if(m.geometry!==s.geometry){m.geometry.dispose();m.geometry=s.geometry;}}
  original.clear();for(const m of hidden)m.visible=true;hidden.clear();
 }
 function translate(n,delta){baseline(n);n.parent.updateWorldMatrix(true,false);const inv=n.parent.matrixWorld.clone().invert(),v=new T.Vector3().fromArray(delta).divideScalar(12);v.applyMatrix4(inv).sub(new T.Vector3().applyMatrix4(inv));n.position.add(v);}
 function displace(m,f,n,commit,preview=false){
  const g=m.geometry,p=g.attributes.position,normal=new T.Vector3().fromArray(f.normal),v=new T.Vector3();
  m.updateWorldMatrix(true,false);const inv=m.matrixWorld.clone().invert(),global=normal.clone().applyMatrix3(new T.Matrix3().getNormalMatrix(m.matrixWorld)).normalize();
  const delta=global.multiplyScalar(n/12).applyMatrix4(inv).sub(new T.Vector3().applyMatrix4(inv));
  const affected=new Set(f.vertices);
  // Keep coincident corners welded and refuse to invert a solid.
  const plane=v.fromBufferAttribute(p,f.vertices[0]).dot(normal);let nearest=-Infinity, atPlane=true;
  for(let i=0;i<p.count;i++){const d=v.fromBufferAttribute(p,i).dot(normal)-plane;if(affected.has(i))atPlane&&=Math.abs(d)<.0001;else if(d<-.0001)nearest=Math.max(nearest,d);}
  const front=m.userData.cabinet?.role==='top'&&Math.abs(normal.y)<.01;
  let back=Infinity;if(front)for(let i=0;i<p.count;i++)back=Math.min(back,v.fromBufferAttribute(p,i).dot(normal));
  if(!atPlane||(front?plane-back+delta.dot(normal)<.01:n<0&&delta.dot(normal)<=nearest+.0001))return false;
  if(!commit)return true;
  if(preview||baseline(m).geometry===g)m.geometry=g.clone();
  const dest=m.geometry.attributes.position;
  if(front){for(let i=0;i<p.count;i++){v.fromBufferAttribute(p,i);v.addScaledVector(delta,(v.dot(normal)-back)/(plane-back));dest.setXYZ(i,v.x,v.y,v.z);}}
  else for(const i of f.vertices){v.fromBufferAttribute(dest,i).add(delta);dest.setXYZ(i,v.x,v.y,v.z);}
  dest.needsUpdate=true;m.geometry.computeVertexNormals();m.geometry.computeBoundingBox();m.geometry.computeBoundingSphere();return true;
 }
 function sync(ops=design().directEdits??[]){
  clearPaint();index();
  for(const op of ops.filter(o=>o.kind!=='finish')){const r=row(op.target);if(!r)continue;
   if(op.kind==='delete')for(const m of members(r).values()){if(m.visible){hidden.add(m);m.visible=false;}}
   if(op.kind==='move')for(const n of movingTargets(r))translate(n,op.delta);
   if(op.kind==='rotate'&&canRotate(r))turnNodes(movingTargets(r),new T.Vector3().fromArray(op.pivot),op.degrees);

  }
  for(const r of sources.values()){
   if(r.alias)continue;
   const parts=[...r.parts.values()].filter(m=>m.visible&&!m.userData.withdrawn&&m.userData.cabinet?.module);
   const body=parts.find(m=>(m.userData.cabinet.role??'body')==='body'),top=parts.find(m=>m.userData.cabinet.role==='top');
   if(!body||!top||body.parent!==top.parent||!body.quaternion.equals(top.quaternion))continue;
   const cab=body.userData.cabinet,overhang=design().cabinets[`${body.userData.designLevel}:${cab.id}`]?.overhangIn??(cab.flushTop?0:null);
   if(overhang===null)continue;
   baseline(top);
   const axis=cab.axis,along=axis==='x'?'z':'x',front=axis==='x'?-1:1;
   const frame=body.quaternion.clone().invert(), b=body.position.clone().applyQuaternion(frame), t=top.position.clone().applyQuaternion(frame);
   body.geometry.computeBoundingBox();top.geometry.computeBoundingBox();
   const bb=body.geometry.boundingBox,tb=top.geometry.boundingBox;
   for(const k of [axis,along]){
    const lo=b[k]+bb.min[k]*body.scale[k]+(k===axis&&front<0?-overhang/12:0);
    const hi=b[k]+bb.max[k]*body.scale[k]+(k===axis&&front>0?overhang/12:0);
    top.scale[k]=(hi-lo)/(tb.max[k]-tb.min[k]);t[k]=lo-tb.min[k]*top.scale[k];
   }
   top.position.copy(t.applyQuaternion(top.quaternion));
  }
  root.updateMatrixWorld(true);for(const op of ops)if(op.kind==='face'){const r=row(op.target),m=r?.parts.get(op.face.part);if(m&&!r.owner.userData.sculptedIsland&&validFace(m,op.face))displace(m,op.face,op.amount,true);}
   for(const op of ops)if(op.kind==='finish'){const r=row(op.target);if(r)paint(r,op);}view();
 }
 function validFace(m,f){const g=m.geometry,n=g.attributes.position.count,total=(g.index?.count??n)/3;return f.vertices.every(i=>i<n)&&f.tris.every(i=>i<total);}
 function vertex(g,i){return g.index?g.index.getX(i):i;}
 function faceOf(h,part){
  const g=h.object.geometry,p=g.attributes.position,normal=h.face.normal, v=new T.Vector3();
  const plane=v.fromBufferAttribute(p,h.face.a).dot(normal),eps=.00003;
  const tris=[],vertices=[];
  for(let i=0;i<p.count;i++)if(Math.abs(v.fromBufferAttribute(p,i).dot(normal)-plane)<eps)vertices.push(i);
  const set=new Set(vertices);
  for(let i=0,n=(g.index?.count??p.count)/3;i<n;i++)if([0,1,2].every(j=>set.has(vertex(g,i*3+j))))tris.push(i);
  return {part,normal:normal.toArray(),vertices,tris};
 }
 function resolve(m){
  for(let n=m;n&&n!==root;n=n.parent){const id=n.parent===placed?`object:${n.userData.objectId}`:n.userData.surfaceId;
   if(id&&dynamic.has(id)){const r=dynamic.get(id),p=[...r.parts].find(([,x])=>x===m);if(p)return {id:p[0],idOwner:id};}
  }
  return sourceByMesh.get(m);
 }
 function pick(e,face,grab=false){
  root.updateMatrixWorld(true);camera.updateMatrixWorld();
  const bloom=sculpture();
  for(const hit of ray(e).intersectObjects(bloom&&visible(bloom)?[root,bloom]:[root],true)){
   if(!visible(hit.object))continue;
   const room=floorHit(hit);if(room&&row(room))return {id:room,...(grab?{point:hit.point}:{})};
   const ref=resolve(hit.object);if(!ref)return null;
   return {id:ref.idOwner,...(face&&!row(ref.idOwner)?.sculpture&&!row(ref.idOwner)?.owner.userData.sculptedIsland?{face:faceOf(hit,ref.id)}:{}),...(grab?{point:hit.point}: {})};
  }
  return null;
 }
 function select(s,record=true){
  if(gesture?.grab||lift||faceDrag)cancelDrag();
  if(JSON.stringify(s)===JSON.stringify(selection))return;
  selection=s;liftMessage='';receipt.textContent='';view();changed(record?(s?`Selected ${summary()}`:'Cleared selection'):null);
 }
 function activeTargets(){return targetsOf(selection).filter(s=>{const r=row(s.id);if(!r)return false;if(!s.face)return !boxFor(r).isEmpty();const m=r.parts.get(s.face.part);return m&&visible(m)&&validFace(m,s.face);});}
 function ids(){return [...new Set(activeTargets().map(s=>s.id))];}
 const isSurface=s=>!!s.face||!!row(s.id)?.room;
 const onlyObjects=()=>activeTargets().length>0&&!activeTargets().some(isSurface);
 function toggle(hit){if(!hit)return;const next=targetsOf(selection), i=next.findIndex(s=>targetKey(s)===targetKey(hit));
  if(i<0){if(next.length>=251){status('Selection is full. Remove an item first.');return;}next.push(hit);}else next.splice(i,1);select(pack(next));}
 function summary(list=activeTargets()){
  if(list.length===1)return name(list[0]);
  const surfaces=list.filter(isSurface).length,objects=list.length-surfaces;
  return surfaces?[`${surfaces} surface${surfaces===1?'':'s'}`,objects&&`${objects} object${objects===1?'':'s'}`].filter(Boolean).join(', '):`${objects} selected`;
 }
 function flushPending(){if(!pending)return;const {hit,timer}=pending;pending=null;clearTimeout(timer);toggle(hit);}
 function cancelPending(){if(pending)clearTimeout(pending.timer);pending=null;}
 const facesOf=(list=activeTargets())=>list.filter(s=>s.face);
 function faceAnchor(s){const m=row(s.id).parts.get(s.face.part),p=m.geometry.attributes.position,v=new T.Vector3(),avg=new T.Vector3();
  for(const i of s.face.vertices)avg.add(v.fromBufferAttribute(p,i));return m.localToWorld(avg.multiplyScalar(1/s.face.vertices.length));
 }
 function boxFor(r){const b=new T.Box3();for(const m of members(r).values())if(visible(m)){m.geometry.computeBoundingBox();b.union(m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld));}return b;}
 function name(s=selection){const r=row(s?.id);if(!r)return '';
  const f=s.face,m=r.parts.get(f?.part);if(!m)return r.name||'House part';
  m.updateWorldMatrix(true,false);const n=new T.Vector3().fromArray(f.normal).applyMatrix3(new T.Matrix3().getNormalMatrix(m.matrixWorld)).normalize();
  return `${r.name||'House part'} · ${n.y>.65?'top':n.y<-.65?'bottom':'side'} face`;
 }
 function faceMark(s){
  const f=s.face,m=row(s.id).parts.get(f.part),g=m.geometry,coords=[],v=new T.Vector3();
  for(const i of f.tris)for(let j=0;j<3;j++)coords.push(...v.fromBufferAttribute(g.attributes.position,vertex(g,i*3+j)).applyMatrix4(m.matrixWorld).toArray());
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(coords,3));geo.computeBoundingBox();
  return new T.Mesh(geo,new T.MeshBasicMaterial({color:0xffad35,side:T.DoubleSide,opacity:.42,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}));
 }
 function view(){
  for(const x of extraVisuals.splice(0)){x.geometry.dispose();x.material.dispose();x.removeFromParent();}
  if(visual){visual.geometry.dispose();visual.material.dispose();visual.removeFromParent();visual=null;}anchor=null;
  const list=activeTargets(),r=row(list[0]?.id),b=r&&boxFor(r);
   label.title=r?.tooltip||'';
  toolbar.hidden=!b||b.isEmpty();if(toolbar.hidden)return;
  const objects=list.filter(s=>!isSurface(s));
  const faces=facesOf(list), rotateButton=document.getElementById('rotate'), deleteButton=document.getElementById('delete');
  deleteButton.disabled=!objects.length||!onlyObjects();
  rotateButton.disabled=!onlyObjects()||!objects.every(s=>canRotate(row(s.id)));
  toolbar.dataset.face=String(!!faces.length);
  actionHint.textContent=!onlyObjects()?`Select only whole objects to move, lift, rotate, resize, duplicate or delete.${faces.length&&list.length>faces.length?' Pull in / Push out changes only the selected faces.':''}`:rotateButton.disabled?'One or more selected objects can’t rotate.':'';
  const hasBloom=list.some(s=>row(s.id)?.sculpture);
  if(hasBloom&&onlyObjects())actionHint.textContent='Use Bloom to adjust the flowers, lights and base.';
  rotateButton.hidden=hasBloom;
  document.getElementById('point-talk-open').hidden=hasBloom;
  actionHint.hidden=!actionHint.textContent;
  faceHint.hidden=!faces.length;
  list.forEach((s,i)=>{const mark=s.face?faceMark(s):outline(row(s.id));mark.userData.target=targetKey(s);mark.renderOrder=30;overlay.add(mark);if(i)extraVisuals.push(mark);else visual=mark;});
  if(onlyObjects())anchor=b;
  label.textContent=summary(list);
  const names=document.getElementById('selection-names');
  // Keep focus and avoid rebuilding inputs on every drag frame.
  const key=JSON.stringify(list.map(s=>[targetKey(s),name(s)]));
  if(names.dataset.key!==key){names.dataset.key=key;names.replaceChildren(...(list.length>1?list.map(s=>{
   const button=document.createElement('button');button.type='button';button.textContent=`${name(s)} ×`;button.setAttribute('aria-label',`Remove ${name(s)} from selection`);
   button.onclick=()=>{const i=[...names.children].indexOf(button);toggle(s);(names.children[i]||names.lastElementChild||addButton.offsetWidth&&addButton||label).focus({preventScroll:true});};return button;
  }):[]));}
  liftHint.hidden=!liftable();liftReadout.textContent=liftMessage;
 }
 function outline(row){
  const coords=[];
  if(row.room){const room=row.room,y=room.y+.015;for(const [i,[x,z]] of room.poly.entries()){const [a,b]=room.poly[(i+1)%room.poly.length];coords.push(x,y,z,a,y,b);}}
  else for(const mesh of members(row).values())if(visible(mesh)){
   const edges=new T.EdgesGeometry(mesh.geometry,25).applyMatrix4(mesh.matrixWorld);
   for(const value of edges.attributes.position.array)coords.push(value);
   edges.dispose();
  }
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(coords,3));
  const mark=new T.LineSegments(g,new T.LineBasicMaterial({color:0xffad35,depthWrite:false}));mark.renderOrder=30;return mark;
 }
 function highlight(id){
  if(!spotlit&&!id)return;
  spotlit=id;
  for(const mark of [visual,...extraVisuals])if(mark){
   const hot=mark.userData.target===id;
   mark.material.color.setHex(hot?0xffe3a4:0xffad35);
   mark.material.transparent=!!id||mark.isMesh;
   mark.material.opacity=id?(hot?1:.2):(mark.material.transparent?.42:1);
   mark.material.needsUpdate=true;
  }
 }
 function restoreSubjects(subjects){select(pack(subjects.map(({id,face})=>({id,...(face?{face}:{})}))),false);}
 function finishName({id,face}){
  const r=row(id);if(!r)return '';
  if(r.room&&floorPaint.has(id))return floorPaint.get(id).material.name;
  const materials=face?[r.parts.get(face.part)].filter(Boolean).flatMap(m=>{
   if(!Array.isArray(m.material))return [m.material];
   return face.tris.map(tri=>m.material[m.geometry.groups.find(g=>tri*3>=g.start&&tri*3<g.start+g.count)?.materialIndex??0]);
  }):[...members(r).values()].filter(visible).flatMap(m=>m.material);
  const names=new Set(materials.map(m=>m?.name?.trim()));
  return names.size===1?[...names][0]||'':'';
 }
 function removeSubject(s){toggle(typeof s==='string'?{id:s}:s);}
 function selectionBox(){const box=new T.Box3();for(const id of ids())box.union(boxFor(row(id)));return box;}
 function frame(){
  const shopping=shopOwnsSelection(), available=!unavailable();
  for(const [id,m] of floorPaint)m.visible=visible(row(id).owner);
  guide.hidden=!available;if(!available&&adding())addButton.setAttribute('aria-pressed','false');
  for(const mark of [visual,...extraVisuals])if(mark)mark.visible=!shopping;
  const liftableNow=available&&!adding()&&anchor&&ids().every(id=>canLift(row(id)));
  const face=available&&!adding()&&facesOf()[0];
  if(face){const world=faceAnchor(face),p=world.clone().project(camera),[x,y]=pixel(world),cv=canvas.getBoundingClientRect(),v=document.getElementById('view').getBoundingClientRect();
   faceHandle.hidden=!(p.z>=-1&&p.z<=1&&x>=cv.left+22&&x<cv.right-22&&y>=cv.top+22&&y<cv.bottom-22);
   faceHandle.style.left=`${x-v.left+Math.min(24,cv.right-22-x)}px`;faceHandle.style.top=`${y-v.top-Math.min(26,y-cv.top-22)}px`;
  }else faceHandle.hidden=true;
  const lb=liftableNow?(lift?lift.top:topCenter()):null;
  let inside=false;
  if(lb){const world=lb.clone().add(new T.Vector3(0,(lift?.amount??0)/12+.24,0));const p=world.clone().project(camera),cv=canvas.getBoundingClientRect(),view=document.getElementById('view').getBoundingClientRect();
   const [x,y]=pixel(world);inside=p.z>=-1&&p.z<=1&&x>=cv.left+22&&x<=cv.right-22&&y>=cv.top+22&&y<=cv.bottom-22;
   if(inside){liftButton.style.left=`${x-view.left}px`;liftButton.style.top=`${y-view.top}px`;}
  }
  liftButton.hidden=!inside;
  if(!toolbar.hidden)liftHint.hidden=!inside;
  const r=row(selection?.id);
  handle.visible=!!(anchor&&r&&!selection.face&&ids().every(id=>canRotate(row(id)))&&available&&!adding());
  if(!handle.visible)return;
  const b=anchor,c=b.getCenter(new T.Vector3());
  handle.position.set(c.x,b.max.y+.25,c.z);
  // Offset toward screen-right so the handle can be grabbed without hiding the center.
  const right=new T.Vector3(1,0,0).applyQuaternion(camera.quaternion);
  handle.position.addScaledVector(right,Math.max(Math.min(4,Math.max(b.max.x-b.min.x,b.max.z-b.min.z)*.40), handleOffset(c)));
  handle.scale.setScalar(2*19/canvas.clientHeight/camera.projectionMatrix.elements[5]*2);
 }
 function turnNodes(targets,pivot,degrees,initial){
  const q=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),-degrees*Math.PI/180);
  targets.forEach((n,i)=>{
   if(!initial)baseline(n);
   const [pos,rotation]=initial?.[i]??[n.position.clone(),n.quaternion.clone()];
   n.parent.updateWorldMatrix(true,false);
   const pq=n.parent.getWorldQuaternion(new T.Quaternion());
   n.position.copy(n.parent.worldToLocal(n.parent.localToWorld(pos.clone()).sub(pivot).applyQuaternion(q).add(pivot)));
   n.quaternion.copy(pq.clone().invert().multiply(q).multiply(pq).multiply(rotation));
   n.updateMatrixWorld(true);
  });
 }
 function rotate(id,degrees){
  const r=row(id);if(!r||!canRotate(r)||(id===selection?.id&&!onlyObjects())||!Number.isFinite(degrees)||!degrees||Math.abs(degrees)>360)return null;
  const targets=id===selection?.id?ids():[id];if(!targets.every(i=>canRotate(row(i))))return null;
  const box=boxFor(r);if(box.isEmpty())return null;
  const label=`Rotated ${targets.length>1?`${targets.length} selected objects`:r.name} ${Math.abs(degrees)}°${degrees<0?' counterclockwise':''}`;
  return commitTarget(id,'rotate',null,label,{degrees,pivot:box.getCenter(new T.Vector3()).toArray()})?label:null;
 }
 function restoreSpin(){
  if(!spin)return;
  spin.targets.forEach((n,i)=>{n.position.copy(spin.initial[i][0]);n.quaternion.copy(spin.initial[i][1]);n.updateMatrixWorld(true);});
  spin=null;view();
 }
 function liftable(){return onlyObjects()&&ids().every(id=>canLift(row(id)));}
 function topCenter(){const b=anchor;const c=b.getCenter(new T.Vector3());c.y=b.max.y;return c;}
 function handleOffset(c){const right=new T.Vector3(1,0,0).applyQuaternion(camera.quaternion);return 45/Math.max(.01,Math.abs(pixel(c.clone().add(right))[0]-pixel(c)[0]));}
 function heightTo(dir,offset=0){
  if(!liftable())throw Error('Select only whole objects that can be lifted.');
  const targets=ids(),excluded=new Set(targets.flatMap(id=>[...members(row(id)).values()]));
  const ops=targets.map(target=>{const r=row(target),b=boxFor(r),c=b.getCenter(new T.Vector3());
  const below=new T.Raycaster(new T.Vector3(c.x,Math.max(b.max.y,b.min.y+(dir==='counter'?8:.02)),c.z),new T.Vector3(0,-1,0));
  // For floor queries cast from the current base, not through the story above.
  if(dir==='floor')below.ray.origin.y=b.min.y+.05;
  const hit=below.intersectObject(root,true).find(h=>visible(h.object)&&!excluded.has(h.object)&&h.face?.normal.clone().transformDirection(h.object.matrixWorld).y>.75&&(dir==='counter'?h.object.userData.surface==='counters':['floors','deck'].includes(h.object.userData.surface)));
  if(!hit)throw Error(dir==='counter'?'Place the object over a counter first.':'No floor is directly below the object.');
  const amount=+((hit.point.y-b.min.y)*12+offset).toFixed(4);
  if(Math.abs(amount)>600)throw Error('That height is out of range.');
  return {kind:'move',target,delta:[0,amount,0]};}).filter(op=>Math.abs(op.delta[1])>=.001);
  const label=dir==='counter'?`Placed ${summary()} on the counter`:`Set ${summary()} ${offset} in off the floor`;
  if(!ops.length)return 'No change: selection is already at that height';
  applyBatch(ops,label);return label;
 }
 function liftResult(amount){return amount?`${amount>0?'Lifted':'Lowered'} ${Math.abs(amount)} in`:'';}
 function liftBy(amount){
  if(!amount||!liftable())return;
  const message=liftResult(amount);
  if(commitTarget(selection.id,'move',[0,amount,0],`${message} · ${summary()}`)){liftMessage=message;liftReadout.textContent=message;status(message);}
 }
 function isSecondTap(e){
  return tap&&tap.type===e.pointerType&&e.timeStamp-tap.time<450&&Math.hypot(e.clientX-tap.x,e.clientY-tap.y)<9;
 }
 function cancelLift(){
  if(!lift)return;
  const g=lift;lift=null;
  for(const [n,p] of g.nodes)n.position.copy(p);
  root.updateMatrixWorld(true);
  if(liftButton.hasPointerCapture(g.id))liftButton.releasePointerCapture(g.id);
  view();
 }
 liftButton.addEventListener('pointerdown',e=>{
  if(e.button!==0||!e.isPrimary||!liftable()||!enabled())return;
  e.preventDefault();e.stopPropagation();cancelPending();liftMessage='';
  const top=topCenter(),base=top.clone().add(new T.Vector3(0,.24,0));
  const p=pixel(base),q=pixel(base.clone().add(new T.Vector3(0,1,0)));
  // Selecting the object can put the lift grip under the finger (especially from above).
  // Keep a stationary second touch a face pick, while still allowing a grip drag.
  const secondTap=e.pointerType==='touch'&&isSecondTap(e);
  if(!secondTap)tap=null;
  lift={id:e.pointerId,top,secondTap,start:new T.Vector2(e.clientX,e.clientY),axis:new T.Vector2(q[0]-p[0],q[1]-p[1]),amount:0,nodes:[...new Set(ids().flatMap(id=>movingTargets(row(id))))].map(n=>[n,n.position.clone()])};
  // A straight-down camera has no useful projected vertical direction.
  if(lift.axis.lengthSq()<16)lift.axis.set(0,-Math.max(12,45/handleOffset(top)));
  liftButton.setPointerCapture(e.pointerId);canvas.focus({preventScroll:true});
 });
 function sampleLift(e){
  if(lift?.id!==e.pointerId)return;
  const g=lift,step=e.shiftKey?12:1;
  const movement=new T.Vector2(e.clientX,e.clientY).sub(g.start);
  g.amount=T.MathUtils.clamp(Math.round(movement.dot(g.axis)*12/g.axis.lengthSq()/step)*step,-600,600);
  const delta=new T.Vector3(0,g.amount/12,0);
  for(const [n,p] of g.nodes){n.parent.updateWorldMatrix(true,false);const inv=n.parent.matrixWorld.clone().invert();n.position.copy(p).add(delta.clone().applyMatrix4(inv).sub(new T.Vector3().applyMatrix4(inv)));}
  root.updateMatrixWorld(true);view();liftReadout.textContent=liftResult(g.amount);
 }
 liftButton.addEventListener('pointermove',e=>{
  if(lift?.id!==e.pointerId)return;
  if(lift.secondTap&&Math.hypot(e.clientX-lift.start.x,e.clientY-lift.start.y)<=6)return;
  lift.secondTap=false;tap=null;sampleLift(e);
 });
 liftButton.addEventListener('pointerup',e=>{
  if(lift?.id!==e.pointerId)return;
  if(lift.secondTap&&Math.hypot(e.clientX-lift.start.x,e.clientY-lift.start.y)<=6){
   cancelLift();if(isSecondTap(e))selectAt(e);else tap=null;return;
  }
  tap=null;sampleLift(e);const {amount}=lift;cancelLift();liftBy(amount);
 });
 const abortLift=()=>{if(lift){tap=null;cancelLift();}};
 liftButton.addEventListener('lostpointercapture',abortLift);
 liftButton.addEventListener('pointercancel',abortLift);
 liftButton.addEventListener('keydown',e=>{if(!['ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();liftBy((e.key==='ArrowUp'?1:-1)*(e.shiftKey?12:1));});
 function finishSelected(props,label){
  const list=activeTargets();if(!list.length)return false;
  return commitTarget(selection.id,'finish',null,label??`Applied ${palette[props.finish]?.[0]??props.color} · ${summary(list)}`,props);
 }
 function wallFaces(){return activeTargets().filter(s=>s.face).map(s=>{const m=row(s.id).parts.get(s.face.part),g=m.geometry;
   if(!m.userData.editableWall&&!m.parent?.userData.renderWall)return null;
  return {key:targetKey(s),name:name(s),n:new T.Vector3().fromArray(s.face.normal).applyNormalMatrix(new T.Matrix3().getNormalMatrix(m.matrixWorld)),tris:s.face.tris.map(i=>[0,1,2].map(j=>new T.Vector3().fromBufferAttribute(g.attributes.position,vertex(g,i*3+j)).applyMatrix4(m.matrixWorld)))};
  }).filter(f=>f&&Math.abs(f.n.y)<.2);}
 function pixel(point){const r=canvas.getBoundingClientRect(),p=point.clone().project(camera);return [r.left+(1+p.x)*r.width/2,r.top+(1-p.y)*r.height/2];}
 function angle(e,[x,y]){return Math.atan2(e.clientY-y,e.clientX-x);}
 function restoreDrag(g){
  if(g?.edge){const {m,geometry}=g.edge;if(m.geometry!==geometry){m.geometry.dispose();m.geometry=geometry;}view();return;}
  if(!g?.grab)return;
  for(const [node,pos] of g.nodes)node.position.copy(pos);
  canvas.style.cursor='';root.updateMatrixWorld(true);view();
 }
 function cancelDrag(){
  cancelLift();cancelFaceDrag();cancelPending();restoreSpin();
  const g=gesture;gesture=null;tap=null;
  restoreDrag(g);
  if((g?.grab||g?.edge)&&canvas.hasPointerCapture(g.id))canvas.releasePointerCapture(g.id);
 }
 const touches=new Map();let twist=null;
 function twistDown(e){
  if(e.pointerType!=='touch'||adding())return false;
  touches.set(e.pointerId,{x:e.clientX,y:e.clientY,selected:ids().includes(pick(e,false)?.id)});
  if(touches.size!==2||!onlyObjects()||!ids().every(id=>canRotate(row(id)))||![...touches.values()].some(p=>p.selected))return false;
  cancelDrag();const [a,b]=[...touches.values()];
  twist={target:selection.id,start:Math.atan2(b.y-a.y,b.x-a.x),degrees:0};
  if(e.isTrusted)canvas.setPointerCapture(e.pointerId);
  return true;
 }
 function twistMove(e){
  if(!twist||!touches.has(e.pointerId))return false;
  const t=touches.get(e.pointerId);t.x=e.clientX;t.y=e.clientY;
  const [a,b]=[...touches.values()];if(b){const d=Math.atan2(b.y-a.y,b.x-a.x)-twist.start;twist.degrees=Math.round(Math.atan2(Math.sin(d),Math.cos(d))*12/Math.PI)*15;}
  return true;
 }
 function twistEnd(e,commit){
  if(!touches.delete(e.pointerId)||!twist)return false;
  const {target,degrees}=twist;twist=null;touches.clear();
  if(commit&&enabled()){const label=rotate(target,degrees);if(label)status(label);}
  return true;
 }
 function hitsRotateHandle(e){if(!e.isPrimary||adding()||e.shiftKey||!handle.visible)return false;const [x,y]=pixel(handle.position);return Math.hypot(e.clientX-x,e.clientY-y)<=22;}
 canvas.addEventListener('pointerdown',e=>{
  if(!enabled()||legacy()||document.querySelector('#pt-review:not([hidden])')||e.button!==0||e.altKey||e.ctrlKey||e.metaKey)return;
  if(lift){e.stopImmediatePropagation();return;}
  if(!document.getElementById('wf-chat').hidden&&document.getElementById('wf-add').getAttribute('aria-pressed')==='true')return;
  if(!walking()&&twistDown(e)){e.stopImmediatePropagation();return;}
  if(hitsRotateHandle(e)){
    const r=row(selection.id),pivot=boxFor(r).getCenter(new T.Vector3()),center=pixel(pivot),targets=[...new Set(ids().flatMap(id=>movingTargets(row(id))))];
    spin={id:e.pointerId,target:selection.id,center,start:angle(e,center),targets,pivots:targets.map(n=>boxFor(row(ids().find(id=>movingTargets(row(id)).includes(n)))).getCenter(new T.Vector3())),initial:targets.map(n=>[n.position.clone(),n.quaternion.clone()]),degrees:0};
    if(e.isTrusted)canvas.setPointerCapture(e.pointerId);
    e.stopImmediatePropagation();return;
  }
  if(walking())return; // Walk owns canvas tap/drag; only explicit handles claim gestures.
  if(!e.isPrimary){const held=gesture?.grab;cancelDrag();if(held)e.stopImmediatePropagation();return;}
  const g=gesture={id:e.pointerId,x:e.clientX,y:e.clientY,time:e.timeStamp,drag:false};
  if(activeTargets().length===1&&selection?.face&&!adding()&&!e.shiftKey){
   const hit=pick(e,true,true),r=row(selection.id),f=selection.face,m=r?.parts.get(f.part),cab=m?.userData.cabinet;
   if(hit?.id===selection.id&&hit.face&&faceKey(hit.face)===faceKey(f)&&cab?.role==='top'){
    const normal=new T.Vector3().fromArray(f.normal).applyMatrix3(new T.Matrix3().getNormalMatrix(m.matrixWorld)).normalize();
    const body=[...r.parts.values()].find(x=>visible(x)&&x.userData.cabinet&&(x.userData.cabinet.role??'body')==='body');
    const axis=body?.userData.cabinet.axis??cab.axis;
     const toward=new T.Vector3(axis==='x'?-1:0,0,axis==='x'?0:1);
    if(body&&normal.dot(toward)>.9){
     const box=new T.Box3().setFromObject(body,true),front=normal.x<-.9?-box.min.x:box.max.z,overhang=(hit.point.dot(normal)-front)*12;
     const orig=pixel(hit.point),next=pixel(hit.point.clone().addScaledVector(normal,1/12)),screen=new T.Vector2(next[0]-orig[0],next[1]-orig[1]);
     if(screen.lengthSq()>.01){g.edge={m,f,geometry:m.geometry,screen,overhang,amount:0};if(e.isTrusted)canvas.setPointerCapture(e.pointerId);e.stopImmediatePropagation();return;}
    }
   }
  }
  if(adding()||e.shiftKey||!onlyObjects()||toolbar.hidden||!ids().every(draggable))return;
  const hit=pick(e,false,true);if(!ids().includes(hit?.id))return;
  const r=row(hit.id);
  g.grab=hit;g.plane=new T.Plane(new T.Vector3(0,1,0),-hit.point.y);
  g.nodes=[...new Set(ids().flatMap(id=>movingTargets(row(id))))].map(n=>[n,n.position.clone()]);
  g.title=ids().length>1?`${ids().length} selected objects`:r.name;
  if(e.isTrusted)canvas.setPointerCapture(e.pointerId);
  e.stopImmediatePropagation();
 },true);
 function dragEdge(g,e){
  const {m,f,geometry,screen,overhang}=g.edge;
  if(m.geometry!==geometry){m.geometry.dispose();m.geometry=geometry;}
  const raw=overhang+new T.Vector2(e.clientX-g.x,e.clientY-g.y).dot(screen)/screen.lengthSq();
  const snap=[0,1,1.5].reduce((a,b)=>Math.abs(raw-a)<=Math.abs(raw-b)?a:b);
  const amount=+(snap-overhang).toFixed(4);
  const ok=displace(m,f,amount,true,true);
  g.edge.amount=ok?amount:0;view();
 }
 function dragAt(g,e){
  const hit=ray(e).ray.intersectPlane(g.plane,new T.Vector3());if(!hit)return;
  const step=e.shiftKey?12:1, snap=v=>T.MathUtils.clamp(Math.round(v*12/step)*step,-600,600);
  g.delta=[snap(hit.x-g.grab.point.x),0,snap(hit.z-g.grab.point.z)];
  const delta=new T.Vector3().fromArray(g.delta).divideScalar(12);
  for(const [n,pos] of g.nodes){
   n.parent.updateWorldMatrix(true,false);const inv=n.parent.matrixWorld.clone().invert();
   n.position.copy(pos).add(delta.clone().applyMatrix4(inv).sub(new T.Vector3().applyMatrix4(inv)));
  }
  canvas.style.cursor='grabbing';root.updateMatrixWorld(true);view();
 }
 canvas.addEventListener('pointermove',e=>{
  if(twistMove(e)){e.stopImmediatePropagation();return;}
  if(spin?.id===e.pointerId){
   e.stopImmediatePropagation();if(!enabled()||legacy()){restoreSpin();return;}
   const step=e.shiftKey?1:15, d=angle(e,spin.center)-spin.start;
   spin.degrees=Math.round(Math.atan2(Math.sin(d),Math.cos(d))*180/Math.PI/step)*step;
   spin.targets.forEach((node,i)=>turnNodes([node],spin.pivots[i],spin.degrees,[spin.initial[i]]));view();return;
  }
  const g=gesture;if(g?.id!==e.pointerId)return;
  if(g.edge){e.stopImmediatePropagation();if(!enabled()||legacy()){cancelDrag();return;}if(g.drag||Math.hypot(e.clientX-g.x,e.clientY-g.y)>6){g.drag=true;dragEdge(g,e);}return;}
  if(g.grab){e.stopImmediatePropagation();if(!enabled()||legacy()){cancelDrag();return;}}
  if(Math.hypot(e.clientX-g.x,e.clientY-g.y)>6){g.drag=true;tap=null;}
  if(g.grab&&g.drag)dragAt(g,e);
 },true);
 canvas.addEventListener('pointercancel',e=>twistEnd(e,false),true);
 for(const type of ['pointercancel','lostpointercapture'])canvas.addEventListener(type,e=>{if(gesture?.id===e.pointerId||spin?.id===e.pointerId)cancelDrag();},true);
 window.addEventListener('blur',cancelDrag);
 function selectAt(e){
  if(unavailable()||e.altKey||e.ctrlKey||e.metaKey)return;
  const rect=canvas.getBoundingClientRect();if(e.clientX<rect.left||e.clientX>=rect.right||e.clientY<rect.top||e.clientY>=rect.bottom)return;
  const now=e.timeStamp,point=[e.clientX,e.clientY];
  const twice=isSecondTap(e);
  canvas.focus({preventScroll:true});
  if(e.shiftKey||adding()){
   closeWalls();
   if(twice&&pending){cancelPending();tap=null;toggle(pick(e,true));return;}
   flushPending();const hit=pick(e,false);
   tap={type:e.pointerType,time:now,x:point[0],y:point[1]};
   // A double pick is one selection and one History row, never two object toggles.
   pending={hit,timer:setTimeout(flushPending,450)};return;
  }
  flushPending();tap=twice?null:{type:e.pointerType,time:now,x:point[0],y:point[1]};select(pick(e,twice));
   if(twice&&!walking()){const faces=wallFaces();if(faces.length)wallPicked(faces);}
 }
 canvas.addEventListener('pointerup',e=>{
  if(twistEnd(e,true)){e.stopImmediatePropagation();return;}
  if(spin?.id===e.pointerId){
   e.stopImmediatePropagation();const {target,degrees}=spin;restoreSpin();
   const label=rotate(target,degrees);if(label)status(label);return;
  }
  const g=gesture;if(g?.id!==e.pointerId)return;gesture=null;
  if(g.edge){
   e.stopImmediatePropagation();if(g.drag){dragEdge(g,e);restoreDrag(g);if(g.edge.amount){
    const label='Snapped countertop edge to the cabinet front';commitTarget(selection.id,'face',null,label,{face:g.edge.f,amount:g.edge.amount});status(label);
   }}else selectAt(e);return;
  }
  if(g.grab){
   e.stopImmediatePropagation();
   if(enabled()&&!legacy()&&(g.drag||Math.hypot(e.clientX-g.x,e.clientY-g.y)>6)){
    dragAt(g,e);restoreDrag(g);tap=null;
    if(g.delta?.some(Boolean)){
     const message=`Moved ${g.title} ${Math.round(Math.hypot(...g.delta))} in`;
     commitTarget(selection.id,'move',g.delta,message);status(message);
    }
    return;
   }
   restoreDrag(g);
  }
  if(!enabled()||legacy()||g.drag||Math.hypot(e.clientX-g.x,e.clientY-g.y)>6||e.timeStamp-g.time>300){tap=null;return;}
  selectAt(e);
 },true);
 function surfaceEdit(amount){try{report(adjustFaces(amount));}catch(e){report(e.message);}return true;}
 function edit(key,step,button=false){
  if(!button&&walking()&&key.startsWith('Arrow'))return false;
  const r=row(selection?.id);if(unavailable()||!r||toolbar.hidden){if(button)report('Switch back to the editable 3D model to make this change.');return false;}
  if(key==='['||key===']'||button&&key.startsWith('Arrow'))return surfaceEdit(key==='['||key==='ArrowDown'?-step:step);
  const list=activeTargets();
  const target=selection.id,f=selection.face,title=name(),size=`${step} in`;
  let op,message;
  const placedId=target.startsWith('object:')?target.slice(7):null;
  if(key==='Delete'||key==='Backspace'){
   const objects=list.filter(s=>!isSurface(s));if(!onlyObjects()){report('Select only whole objects to delete them. Nothing changed.');return true;}
   if(list.length>1){message=`Deleted ${objects.length} selected object${objects.length===1?'':'s'}`;if(!commitTarget(target,'delete',null,message))return false;status(message);return true;}
   message=`Deleted ${r.name}`;if(r.sculpture){commitTarget(target,'delete',null,message);status(message);return true;}selection=null;
   if(placedId){reset();removePlaced(placedId);redraw();changed(null);persist(message);status(message);return true;}
   op={kind:'delete',target};
  }
  else if(list.some(isSurface)){
   if(key.startsWith('Arrow'))return surfaceEdit(['ArrowRight','ArrowUp'].includes(key)?step:-step);
   if(key.startsWith('Page')){report('Select only whole objects to raise or lower them.');return true;}
   return false;
  }else{
   const forward=camera.getWorldDirection(new T.Vector3());forward.y=0;
   if(forward.lengthSq()<1e-8)forward.set(0,0,-1);else forward.normalize();
   const right=new T.Vector3(-forward.z,0,forward.x);
   const keys={ArrowRight:[right,'right'],ArrowLeft:[right.clone().negate(),'left'],ArrowUp:[forward,'forward'],ArrowDown:[forward.clone().negate(),'back'],PageUp:[new T.Vector3(0,1,0),'up'],PageDown:[new T.Vector3(0,-1,0),'down']};
   if(!keys[key]||!ids().every(draggable)||key.startsWith('Page')&&(!liftable()))return false;const [v,dir]=keys[key];const delta=v.multiplyScalar(step).toArray();
   if(ids().length>1){message=`Moved ${ids().length} selected objects ${size} ${dir}`;if(!commitTarget(target,'move',delta,message))return false;status(message);return true;}
   op={kind:'move',target,delta};message=`Moved ${title} ${size} ${dir}`;
  }
  reset();(design().directEdits??=[]).push(op);sync();applied();changed(null);persist(message);status(message);return true;
 }
 window.addEventListener('keydown',e=>{
   if(document.getElementById('point-talk').contains(e.target)||document.querySelector('#pt-review:not([hidden])'))return;
  if(!enabled()||legacy()||!selection&&!pending||e.defaultPrevented||e.ctrlKey||e.metaKey||e.altKey||e.target.closest?.('input, textarea, select, button, [contenteditable]'))return;
  if(e.key==='Escape'){if(faceDrag)cancelFaceDrag();else if(gesture?.grab)cancelDrag();else if(lift)cancelLift();else{cancelPending();tap=null;if(adding())addButton.setAttribute('aria-pressed','false');select(selection?.face&&!selection.extra?.length?{id:selection.id}:null);}e.preventDefault();}
  else if(edit(e.key,e.shiftKey?12:1)){e.preventDefault();e.stopImmediatePropagation();}
 },true);
 toolbar.addEventListener('click',e=>{const key=e.target.closest('[data-key]')?.dataset.key;if(key)edit(key,1,true);});
 function subject(){
  if(toolbar.hidden)return null;
  const r=row(selection?.id);if(!r)return null;
  const subjects=activeTargets(),parts=[...new Set(subjects.flatMap(s=>s.face?[row(s.id).parts.get(s.face.part)]:[...members(row(s.id)).values()].filter(visible)))];
  return parts.length?{...selection,name:summary(subjects),objectName:r.name,parts,subjects,hasSurfaces:subjects.some(isSurface)}:null;
 }
 function counterParts(){
  const r=row(selection?.id);
  if(!r||selection.extra?.length)return [];
  return [...r.parts].filter(([key,m])=>m.userData.surface==='counters'&&m.userData.islandRole!=='waterfall'&&/counter|worktop/i.test(m.name)&&visible(m)&&(!selection.face||selection.face.part===key));
 }
 function editableRows(){return [...sources,...dynamic].filter(([,r])=>!r.alias).map(([id,r])=>{
  const parts=[...members(r).values()].filter(m=>m.visible&&!surface().prunes(m));
  const box=new T.Box3();for(const m of parts)box.union(new T.Box3().setFromObject(m,true));
  return {id,name:r.name,parts,box};
 }).filter(r=>!r.box.isEmpty());}
 function commitTarget(id,action,delta,label,props={}){
  const r=row(id);if(!r)return false;
  const selected=id===selection?.id, list=selected?activeTargets():[{id}],
   targets=action==='delete'?list.filter(s=>!isSurface(s)):list;
  if(action!=='delete'&&targets.some(s=>row(s.id)?.sculpture)){report('Use Bloom to adjust this sculpture. Nothing changed.');return false;}
  if(!targets.length||action==='move'&&targets.some(s=>!draggable(s.id))||action!=='finish'&&action!=='face'&&targets.some(isSurface)||delta?.[1]&&targets.some(s=>!canLift(row(s.id))))return false;
  const group=targets.map(s=>s.id);
  const operations=targets.map(({id:target,face})=>({kind:action,target,...props,...(action==='finish'&&face?{face}:{}),...(delta?{delta}:{}),...(action==='rotate'?{pivot:boxFor(row(target)).getCenter(new T.Vector3()).toArray()}:{})}));
  reset();if(action==='delete')selection=selected?pack(list.filter(s=>isSurface(s)&&!group.includes(s.id))):null;
  else if(!selected||action==='face')selection={id,...(props.face?{face:props.face}:{})};
  const removed=action==='delete'?group.filter(i=>i.startsWith('object:')):[];
  for(const i of removed)removePlaced(i.slice(7));
  (design().directEdits??=[]).push(...operations.filter(op=>!removed.includes(op.target)&&!(op.kind==='delete'&&row(op.target)?.sculpture)));
  const bloomRemoved=action==='delete'&&group.some(i=>row(i)?.sculpture);
  if(bloomRemoved)removeSculpture();
  if(removed.length||bloomRemoved)redraw();else {sync();applied();}
  changed(null);const saved=persist(label);if(bloomRemoved)afterDelete(label,saved);return true;
 }
 function command(text){
  if(/^delete (this|selection)[.!]?$/i.test(text)){if(edit('Delete',1)){status(`Selection deleted.`);document.getElementById('surface-result').textContent='Selection deleted.';return true;}}
  return false;
 }
 function bloomSelected(){return activeTargets().some(s=>row(s.id)?.sculpture);}
 function selectedSubjects(){return activeTargets().map(s=>({...s,key:targetKey(s),name:name(s),...(row(s.id).tooltip?{tooltip:row(s.id).tooltip}:{})}));}
 function applyBatch(operations,label){reset();design().directEdits.push(...operations);sync();applied();changed(null);persist(label);}
 function adjustFaces(amount){
  if(unavailable())throw Error('Switch back to the editable 3D model to reshape surfaces.');
  const list=activeTargets(),faces=facesOf(list);
  if(!faces.length)throw Error('Double-click or double-tap an editable face first.');
  if(!Number.isFinite(amount)||!amount||Math.abs(amount)>12)throw Error('Choose a distance from more than 0 to 12 in.');
  const trial=new Map();
  try{
   // Test in replay order, on scratch geometry. Two faces can share vertices;
   // preflighting them independently would allow a partially replayed batch.
   for(const s of faces){const m=row(s.id).parts.get(s.face.part),original=paintOriginal.get(m)?.geometry??m.geometry;
    if(!trial.has(m)){const proxy=new T.Mesh(original);proxy.userData=m.userData;proxy.matrixAutoUpdate=false;proxy.matrix.copy(m.matrixWorld);trial.set(m,proxy);}
    const proxy=trial.get(m),g=proxy.geometry;
    if(!validFace(proxy,s.face)||!displace(proxy,s.face,amount,true,true))throw Error(`${name(s)} can’t move that far. Nothing changed.`);
    if(g!==original)g.dispose();
   }
  }finally{for(const [m,proxy] of trial)if(proxy.geometry!==(paintOriginal.get(m)?.geometry??m.geometry))proxy.geometry.dispose();}
  const label=`${amount>0?'Pushed':'Pulled'} ${faces.length===1?name(faces[0]):`${faces.length} surfaces`} ${Math.abs(amount)} in`;
  applyBatch(faces.map(({id:target,face})=>({kind:'face',target,face,amount})),label);
  return label+(faces.length===list.length?'':' · Other selected items unchanged');
 }
 function cancelFaceDrag(){if(!faceDrag)return;const {id}=faceDrag;faceDrag=null;if(faceHandle.hasPointerCapture(id))faceHandle.releasePointerCapture(id);}
 faceHandle.addEventListener('pointerdown',e=>{if(e.button!==0||unavailable()||!facesOf().length)return;
  e.preventDefault();faceDrag={id:e.pointerId,x:e.clientX};faceHandle.setPointerCapture(e.pointerId);canvas.focus({preventScroll:true});});
 const faceDragAmount=e=>T.MathUtils.clamp(Math.round((e.clientX-faceDrag.x)/14),-12,12);
 faceHandle.addEventListener('pointermove',e=>{if(faceDrag?.id!==e.pointerId)return;const n=faceDragAmount(e);receipt.textContent=n?`${n>0?'Push out':'Pull in'} ${Math.abs(n)} in — release to apply`:'';});
 faceHandle.addEventListener('pointerup',e=>{if(faceDrag?.id!==e.pointerId)return;const n=faceDragAmount(e);cancelFaceDrag();if(n)surfaceEdit(n);else receipt.textContent='Drag left to pull in, or right to push out.';});
 for(const type of ['pointercancel','lostpointercapture'])faceHandle.addEventListener(type,()=>{if(faceDrag){cancelFaceDrag();receipt.textContent='Face drag canceled. Nothing changed.';}});
 function stage(request,subject){
  const forward=camera.getWorldDirection(new T.Vector3()).setY(0).normalize();if(!forward.lengthSq())forward.set(0,0,-1);
  const right=new T.Vector3(-forward.z,0,forward.x);
  const dirs={left:right.clone().negate(),right,forward,back:forward.clone().negate(),up:new T.Vector3(0,1,0),down:new T.Vector3(0,-1,0)};
  return subject.map(({id,face,name})=>{
   const r=row(id);if(!r||boxFor(r).isEmpty())throw Error('Select a visible target again.');
   if(r.sculpture&&request.kind!=='delete')throw Error('Use Bloom to adjust the flowers, lights and base.');
   if(request.kind==='finish')return {target:id,kind:'finish',...(face?{face}:{}),...(request.finish?{finish:request.finish}:{color:request.color})};
   if(r.room||face||/^site.*grade|terrain|floor slab/i.test(name))throw Error(face?'Select the whole object to move or remove it.':'This surface can be recolored, but not moved or removed here.');
   if(request.kind==='move')return {target:id,kind:'move',delta:dirs[request.dir].clone().multiplyScalar(request.inches).toArray()};
   return {target:id,kind:'delete'};
  });
 }
 return {ids,subject,bloomSelected,adding,finishSelected,heightTo,wallFaces,box: id=>row(id)&&boxFor(row(id)),counterParts,highlight,removeSubject,restoreSubjects,finishName,selectionBox,selectedSubjects,adjustFaces,hitsRotateHandle,stage,editableRows,rotate,commitTarget,reset,cancelDrag,sync,view,frame,select,selectAt,edit,command,editable:()=>!toolbar.hidden,hidden:n=>hidden.has(n),selection:()=>selection,name,placed:()=>selection?.id.startsWith('object:')?selection.id.slice(7):null};
}

export function cleanDirectEdits(ops=[]){
 if(!Array.isArray(ops)||ops.length>10000)throw Error('Invalid model edits.');
 const number=(n,max)=>Number.isFinite(n)&&Math.abs(n)<=max;
 const ids=(a,max)=>Array.isArray(a)&&a.length>0&&a.length<=20000&&a.every(n=>Number.isInteger(n)&&n>=0&&n<max);
 return ops.map(({target,kind,delta,face,amount,finish,color,degrees,pivot,counterPart})=>{
 const faceOK=()=>face&&typeof face.part==='string'&&face.part.length<=240&&Array.isArray(face.normal)&&face.normal.length===3&&face.normal.every(x=>number(x,1.001))&&Math.abs(Math.hypot(...face.normal)-1)<.001&&ids(face.vertices,1e6)&&ids(face.tris,1e6);
 const cleanFace=()=>({part:face.part,normal:face.normal,vertices:face.vertices,tris:face.tris});
  if(typeof target==='string'&&target.length<=240){
   if(kind==='delete')return {kind,target};
   if(kind==='rotate'&&number(degrees,360)&&degrees&&Array.isArray(pivot)&&pivot.length===3&&pivot.every(n=>number(n,1e6)))return {kind,target,degrees,pivot};
   if(kind==='move'&&Array.isArray(delta)&&delta.length===3&&delta.every(x=>number(x,600)))return {kind,target,delta};
   if(kind==='face'&&number(amount,12)&&faceOK())return {kind,target,face:cleanFace(),amount};
   if(kind==='finish'&&counterPart!==undefined&&!face&&!finish&&typeof counterPart==='string'&&counterPart.length<=240&&/^#[0-9a-f]{6}$/i.test(color))return {kind,target,color,counterPart};
   if(kind==='finish'&&counterPart===undefined&&(!face||faceOK())&&(finish?finish!=='custom'&&Object.hasOwn(palette,finish):typeof color==='string'&&/^#[0-9a-f]{6}$/i.test(color)))return {kind,target,...(finish?{finish}:{color}),...(face?{face:cleanFace()}:{})};
  }
  throw Error('Invalid model edit.');
 });
}
