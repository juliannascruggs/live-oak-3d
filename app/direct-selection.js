import * as T from 'three';
import {finishMaterial,palette,setUV} from './model.js';

// Stable source identities: placed objects have UUIDs; modeled parts use their
// source hierarchy and construction order, not runtime Three.js IDs.
export function directSelection({root,levels,roof,rooms,roomContains,placed,canvas,camera,ray,visible,enabled,design,nodes,surface,persist,status,changed,legacy,redraw,applied,removePlaced}){
 const paintOriginal=new Map();
 const sources=new Map(), sourceByMesh=new WeakMap(), dynamic=new Map(), original=new Map(), hidden=new Set();
 const toolbar=document.getElementById('selection-tools'), label=document.getElementById('selection-label');
 const overlay=new T.Group();overlay.name='Selection highlight';root.parent.add(overlay);
 let selection=null,gesture,tap,visual, extras=[], marks=[], spotlit=null;
 const addButton=document.getElementById('pt-add');
 addButton.onclick=()=>addButton.setAttribute('aria-pressed',String(addButton.getAttribute('aria-pressed')==='false'));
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
  for(const [id,n] of nodes()){const key=`object:${id}`;dynamic.set(key,{owner:n,name:n.name,parts:partsFor(n)});}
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
 function baseline(n){if(!original.has(n))original.set(n,{position:n.position.clone(),geometry:n.geometry});return original.get(n);}
 function clearPaint(){
  for(const [m,b] of paintOriginal){if(m.geometry!==b.geometry)m.geometry.dispose();m.geometry=b.geometry;m.material=b.material;for(const mat of b.owned){mat.map?.dispose();mat.dispose();}}
  paintOriginal.clear();
 }
 function paint(r,op){
  const f=op.face;
  for(const m of f?[r.parts.get(f.part)]:members(r).values()){
   if(!m?.isMesh||f&&!validFace(m,f))continue;
   if(!paintOriginal.has(m))paintOriginal.set(m,{geometry:m.geometry,material:m.material,owned:[]});
   const b=paintOriginal.get(m),base=Array.isArray(m.material)?m.material:[m.material];
   const mat=op.finish?finishMaterial({key:op.finish}):new T.MeshStandardMaterial({color:op.color,roughness:.8,side:base[0]?.side});
   mat.name=op.finish?palette[op.finish][0]:op.color;b.owned.push(mat);
   if(!f&&!op.finish){m.material=mat;continue;}
   const old=m.geometry, selected=new Set(f?.tris),groups=old.groups.map(x=>({...x}));
   // Keep geometry used for picking stable; face indices refer to the original triangle order.
   m.geometry=f&&op.finish&&old.index?old.toNonIndexed():old.clone();
   if(op.finish){
    setUV(m,palette[op.finish][1],palette[op.finish][2],false,false);
    const uv=m.geometry.attributes.uv, originalUV=old.attributes.uv;
    if(f&&originalUV){for(let i=0;i<uv.count;i++)if(!selected.has(Math.floor(i/3))){const at=old.index?old.index.getX(i):i;uv.setXY(i,originalUV.getX(at),originalUV.getY(at));}uv.needsUpdate=true;}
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
  clearPaint();
  for(const [m,s] of original){m.position.copy(s.position);if(m.geometry!==s.geometry){m.geometry.dispose();m.geometry=s.geometry;}}
  original.clear();for(const m of hidden)m.visible=true;hidden.clear();
 }
 function translate(n,delta){baseline(n);n.parent.updateWorldMatrix(true,false);const inv=n.parent.matrixWorld.clone().invert(),v=new T.Vector3().fromArray(delta).divideScalar(12);v.applyMatrix4(inv).sub(new T.Vector3().applyMatrix4(inv));n.position.add(v);}
 function displace(m,f,n,commit){
  const g=m.geometry,p=g.attributes.position,normal=new T.Vector3().fromArray(f.normal),v=new T.Vector3();
  m.updateWorldMatrix(true,false);const inv=m.matrixWorld.clone().invert(),global=normal.clone().applyMatrix3(new T.Matrix3().getNormalMatrix(m.matrixWorld)).normalize();
  const delta=global.multiplyScalar(n/12).applyMatrix4(inv).sub(new T.Vector3().applyMatrix4(inv));
  const affected=new Set(f.vertices);
  // Keep coincident corners welded and refuse to invert a solid.
  const plane=v.fromBufferAttribute(p,f.vertices[0]).dot(normal);let nearest=-Infinity, atPlane=true;
  for(let i=0;i<p.count;i++){const d=v.fromBufferAttribute(p,i).dot(normal)-plane;if(affected.has(i))atPlane&&=Math.abs(d)<.0001;else if(d<-.0001)nearest=Math.max(nearest,d);}
  if(!atPlane||n<0&&delta.dot(normal)<=nearest+.0001)return false;
  if(!commit)return true;
  if(baseline(m).geometry===g)m.geometry=g.clone();
  const dest=m.geometry.attributes.position;
  for(const i of f.vertices){v.fromBufferAttribute(dest,i).add(delta);dest.setXYZ(i,v.x,v.y,v.z);}
  dest.needsUpdate=true;m.geometry.computeVertexNormals();m.geometry.computeBoundingBox();m.geometry.computeBoundingSphere();return true;
 }
 function sync(ops=design().directEdits??[]){
  clearPaint();index();
  for(const op of ops.filter(o=>o.kind!=='finish')){const r=row(op.target);if(!r)continue;
   if(op.kind==='delete')for(const m of members(r).values()){if(m.visible){hidden.add(m);m.visible=false;}}
   if(op.kind==='move')for(const n of movingTargets(r))translate(n,op.delta);
   if(op.kind==='face'){const m=r.parts.get(op.face.part);if(m&&validFace(m,op.face))displace(m,op.face,op.amount,true);}
  }
  root.updateMatrixWorld(true);for(const op of ops)if(op.kind==='finish'){const r=row(op.target);if(r)paint(r,op);}view();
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
 function pick(e,face){
  root.updateMatrixWorld(true);camera.updateMatrixWorld();
  for(const hit of ray(e).intersectObject(root,true)){
   if(!visible(hit.object))continue;
   const ref=resolve(hit.object);if(!ref)return null;
   return {id:ref.idOwner,...(face?{face:faceOf(hit,ref.id)}:{})};
  }
  return null;
 }
 function select(s,record=true,add=false){
  if(add&&s&&selection){
   if(selection.id===s.id)return;
   if(extras.some(x=>x.id===s.id))extras=extras.filter(x=>x.id!==s.id);
   else if(extras.length<5)extras=[...extras,s];
  }else{if(JSON.stringify(s)===JSON.stringify(selection)&&!extras.length)return;selection=s;extras=[];}
  view();changed(record?(s?`Selected ${name(s)}`:'Cleared selection'):null);
 }
 function boxFor(r){const b=new T.Box3();for(const m of members(r).values())if(visible(m)){m.geometry.computeBoundingBox();b.union(m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld));}return b;}
 function name(s=selection){const r=row(s?.id);if(!r)return '';
  const f=s.face,m=r.parts.get(f?.part);if(!m)return r.name||'House part';
  m.updateWorldMatrix(true,false);const n=new T.Vector3().fromArray(f.normal).applyMatrix3(new T.Matrix3().getNormalMatrix(m.matrixWorld)).normalize();
  return `${r.name||'House part'} · ${n.y>.65?'top':n.y<-.65?'bottom':'side'} face`;
 }
 function view(){
  for(const mark of marks){mark.geometry.dispose();mark.material.dispose();mark.removeFromParent();}marks=[];
  if(visual){visual.geometry.dispose();visual.material.dispose();visual.removeFromParent();visual=null;}
  const r=row(selection?.id),b=r&&boxFor(r);
   label.title=r?.tooltip||'';
  toolbar.hidden=!b||b.isEmpty();if(toolbar.hidden)return;
  const f=selection.face,m=r.parts.get(f?.part);
  if(m&&validFace(m,f)&&visible(m)){
   const g=m.geometry,coords=[],v=new T.Vector3();
   for(const i of f.tris)for(let j=0;j<3;j++)coords.push(...v.fromBufferAttribute(g.attributes.position,vertex(g,i*3+j)).applyMatrix4(m.matrixWorld).toArray());
   const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(coords,3));geo.computeBoundingBox();
   visual=new T.Mesh(geo,new T.MeshBasicMaterial({color:0xffad35,side:T.DoubleSide,opacity:.57,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}));
  }else{
   visual=outline(r);
  }
  visual.userData.target=selection.id;visual.renderOrder=30;overlay.add(visual);label.textContent=extras.length?`${extras.length+1} selected`:name();toolbar.dataset.face=String(!!f);
  for(const s of extras){const other=row(s.id),b=other&&boxFor(other);if(b&&!b.isEmpty()){const mark=outline(other);mark.userData.target=s.id;marks.push(mark);overlay.add(mark);}}
  addButton.hidden=!r;
 }
 function outline(row){
  // Assemblies with inset details (e.g. the island sink) get a single
  // outer outline; individual mesh edges can look like a second selection.
  if([...row.parts.values()].some(m=>m.userData.editAssembly)){
   const box=boxFor(row), size=box.getSize(new T.Vector3()), center=box.getCenter(new T.Vector3());
   const solid=new T.BoxGeometry(size.x,size.y,size.z);
   const edges=new T.EdgesGeometry(solid).translate(center.x,center.y,center.z);solid.dispose();
   return new T.LineSegments(edges,new T.LineBasicMaterial({color:0xffad35,depthWrite:false}));
  }
  const coords=[];
  for(const mesh of members(row).values())if(visible(mesh)){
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
  for(const mark of [visual,...marks])if(mark){
   const hot=mark.userData.target===id;
   mark.material.color.setHex(hot?0xffe3a4:0xffad35);
   mark.material.transparent=!!id||mark===visual&&!!selection?.face&&mark.material.side===T.DoubleSide;
   mark.material.opacity=id?(hot?1:.2):(mark.material.transparent?.57:1);
   mark.material.needsUpdate=true;
  }
 }
 function highlightPoint(id){
  const mark=[visual,...marks].find(m=>m?.userData.target===id);
  if(!mark)return null;
  mark.geometry.computeBoundingBox();
  const p=mark.geometry.boundingBox.getCenter(new T.Vector3()).project(camera);
  const r=canvas.getBoundingClientRect();
  if(Math.abs(p.x)>1||Math.abs(p.y)>1||Math.abs(p.z)>1)return null;
  return {x:(p.x+1)*r.width/2,y:(1-p.y)*r.height/2,width:r.width,height:r.height};
 }
 function restoreSubjects(subjects){
  [selection=null,...extras]=subjects.map(({name,tooltip,...s})=>s);view();changed(null);
 }
 function finishName({id,face}){
  const r=row(id);if(!r)return '';
  const materials=face?[r.parts.get(face.part)].filter(Boolean).flatMap(m=>{
   if(!Array.isArray(m.material))return [m.material];
   return face.tris.map(tri=>m.material[m.geometry.groups.find(g=>tri*3>=g.start&&tri*3<g.start+g.count)?.materialIndex??0]);
  }):[...members(r).values()].filter(visible).flatMap(m=>m.material);
  const names=new Set(materials.map(m=>m?.name?.trim()));
  return names.size===1?[...names][0]||'':'';
 }
 function removeSubject(id){
  const remaining=[selection,...extras].filter(s=>s&&s.id!==id);
  selection=remaining.shift()??null;extras=remaining;
  view();changed(selection?`Selected ${name()}`:'Cleared selection');
 }
 function selectionBox(){
  const box=new T.Box3();
  for(const s of [selection,...extras]){
   const r=row(s?.id);if(!r)continue;
   if(s.face&&s===selection&&visual?.material.transparent)box.union(visual.geometry.boundingBox);
   else box.union(boxFor(r));
  }
  return box;
 }
 canvas.addEventListener('pointerdown',e=>{
  if(!enabled()||legacy()||e.button!==0||document.querySelector('#pt-review:not([hidden])'))return;
  if(!e.isPrimary||gesture){gesture=null;tap=null;return;}
  gesture={id:e.pointerId,x:e.clientX,y:e.clientY,time:e.timeStamp,drag:false};
 },true);
 canvas.addEventListener('pointermove',e=>{if(gesture?.id===e.pointerId&&Math.hypot(e.clientX-gesture.x,e.clientY-gesture.y)>6){gesture.drag=true;tap=null;}},true);
 canvas.addEventListener('pointercancel',()=>{gesture=null;tap=null;});
 function selectAt(e){
  const rect=canvas.getBoundingClientRect();if(e.clientX<rect.left||e.clientX>=rect.right||e.clientY<rect.top||e.clientY>=rect.bottom)return;
  const now=e.timeStamp,point=[e.clientX,e.clientY];
  const twice=tap&&tap.type===e.pointerType&&now-tap.time<450&&Math.hypot(point[0]-tap.x,point[1]-tap.y)<9;
  tap=twice?null:{type:e.pointerType,time:now,x:point[0],y:point[1]};
  canvas.focus({preventScroll:true});const add=e.shiftKey||addButton.getAttribute('aria-pressed')==='true';select(pick(e,twice&&!add),true,add);
 }
 canvas.addEventListener('pointerup',e=>{
  const g=gesture;if(g?.id!==e.pointerId)return;gesture=null;
  if(g.drag||Math.hypot(e.clientX-g.x,e.clientY-g.y)>6||e.timeStamp-g.time>300){tap=null;return;}
  selectAt(e);
 },true);
 function edit(key,step){
  const r=row(selection?.id);if(!enabled()||legacy()||!r||toolbar.hidden)return false;
  const target=selection.id,f=selection.face,title=name(),size=`${step} in`;
  let op,message;
  const placedId=target.startsWith('object:')?target.slice(7):null;
  if(key==='Delete'||key==='Backspace'){
   message=`Deleted ${r.name}`;selection=null;
   if(placedId){reset();removePlaced(placedId);redraw();changed(null);persist(message);status(message);return true;}
   op={kind:'delete',target};
  }
  else if(f){
   if(!key.startsWith('Arrow'))return false;
   const amount=['ArrowRight','ArrowUp'].includes(key)?step:-step,m=r.parts.get(f.part);
   if(!m||!validFace(m,f)||!displace(m,f,amount,false)){status('This face cannot move farther in.');return true;}
   op={kind:'face',target,face:f,amount};message=`${amount>0?'Pushed':'Pulled'} ${title} ${size}`;
  }else{
   const forward=camera.getWorldDirection(new T.Vector3());forward.y=0;
   if(forward.lengthSq()<1e-8)forward.set(0,0,-1);else forward.normalize();
   const right=new T.Vector3(-forward.z,0,forward.x);
   const keys={ArrowRight:[right,'right'],ArrowLeft:[right.clone().negate(),'left'],ArrowUp:[forward,'forward'],ArrowDown:[forward.clone().negate(),'back'],PageUp:[new T.Vector3(0,1,0),'up'],PageDown:[new T.Vector3(0,-1,0),'down']};
   if(!keys[key])return false;const [v,dir]=keys[key];const delta=v.multiplyScalar(step).toArray();
   op={kind:'move',target,delta};message=`Moved ${title} ${size} ${dir}`;
  }
  reset();(design().directEdits??=[]).push(op);sync();applied();changed(null);persist(message);status(message);return true;
 }
 window.addEventListener('keydown',e=>{
   if(document.getElementById('point-talk').contains(e.target)||document.querySelector('#pt-review:not([hidden])'))return;
  if(!enabled()||legacy()||!selection||e.defaultPrevented||e.ctrlKey||e.metaKey||e.altKey||e.target.closest?.('input, textarea, select, button, [contenteditable]'))return;
  if(e.key==='Escape'){tap=null;select(selection.face?{id:selection.id}:null);e.preventDefault();}
  else if(edit(e.key,e.shiftKey?12:1)){e.preventDefault();e.stopImmediatePropagation();}
 },true);
 toolbar.addEventListener('click',e=>{const key=e.target.closest('[data-key]')?.dataset.key;if(key)edit(key,1);});
 function editableRows(){return [...sources,...dynamic].filter(([,r])=>!r.alias).map(([id,r])=>{
  const parts=[...members(r).values()].filter(m=>m.visible&&!surface().prunes(m));
  const box=new T.Box3();for(const m of parts)box.union(new T.Box3().setFromObject(m,true));
  return {id,name:r.name,parts,box};
 }).filter(r=>!r.box.isEmpty());}
 function commitTarget(id,action,delta,label){
  const r=row(id);if(!r)return false;
  if(action==='delete'&&id.startsWith('object:')){reset();selection=null;removePlaced(id.slice(7));redraw();}
  else{reset();selection=action==='delete'?null:{id};(design().directEdits??=[]).push({kind:action,target:id,...(delta?{delta}:{})});sync();applied();}
  changed(null);persist(label);return true;
 }
 function command(text){
  if(/^delete (this|selection)[.!]?$/i.test(text)){if(edit('Delete',1)){status(`Selection deleted.`);document.getElementById('surface-result').textContent='Selection deleted.';return true;}}
  return false;
 }
 function selectedSubjects(){return [selection,...extras].filter(s=>{const r=row(s?.id);return r&&!boxFor(r).isEmpty();}).map(s=>({...s,name:name(s),...(row(s.id).tooltip?{tooltip:row(s.id).tooltip}:{})}));}
 function stage(request,subject){
  const forward=camera.getWorldDirection(new T.Vector3()).setY(0).normalize();if(!forward.lengthSq())forward.set(0,0,-1);
  const right=new T.Vector3(-forward.z,0,forward.x);
  const dirs={left:right.clone().negate(),right,forward,back:forward.clone().negate(),up:new T.Vector3(0,1,0),down:new T.Vector3(0,-1,0)};
  return subject.map(({id,face,name})=>{
   const r=row(id);if(!r||boxFor(r).isEmpty())throw Error('Select a visible target again.');
   if(request.kind==='finish')return {target:id,kind:'finish',...(face?{face}:{}),...(request.finish?{finish:request.finish}:{color:request.color})};
   if(face||/^site.*grade|terrain|floor slab/i.test(name))throw Error(face?'Select the whole object to move or remove it.':'This surface can be recolored, but not moved or removed here.');
   if(request.kind==='move')return {target:id,kind:'move',delta:dirs[request.dir].clone().multiplyScalar(request.inches).toArray()};
   return {target:id,kind:'delete'};
  });
 }
 return {editableRows,commitTarget,reset,sync,view,highlight,highlightPoint,removeSubject,restoreSubjects,finishName,selectionBox,select,selectAt,edit,command,selectedSubjects,stage,editable:()=>!toolbar.hidden,hidden:n=>hidden.has(n),selection:()=>selection,name,placed:()=>selection?.id.startsWith('object:')?selection.id.slice(7):null};
}

export function cleanDirectEdits(ops=[]){
 if(!Array.isArray(ops)||ops.length>10000)throw Error('Invalid model edits.');
 const number=(n,max)=>Number.isFinite(n)&&Math.abs(n)<=max;
 const ids=(a,max)=>Array.isArray(a)&&a.length>0&&a.length<=20000&&a.every(n=>Number.isInteger(n)&&n>=0&&n<max);
 return ops.map(({target,kind,delta,face,amount,finish,color})=>{
  if(typeof target==='string'&&target.length<=240){
   if(kind==='delete')return {kind,target};
   if(kind==='move'&&Array.isArray(delta)&&delta.length===3&&delta.every(x=>number(x,600)))return {kind,target,delta};
   const valid=face&&typeof face.part==='string'&&face.part.length<=240&&Array.isArray(face.normal)&&face.normal.length===3&&face.normal.every(x=>number(x,1.001))&&Math.abs(Math.hypot(...face.normal)-1)<.001&&ids(face.vertices,1e6)&&ids(face.tris,1e6);
   const f=valid?{part:face.part,normal:face.normal,vertices:face.vertices,tris:face.tris}:null;
   if(kind==='face'&&number(amount,12)&&f)return {target,kind,face:f,amount};
   if(kind==='finish'&&(!face||f)&&(finish!==undefined?finish!=='custom'&&Object.hasOwn(palette,finish):typeof color==='string'&&/^#[\da-f]{6}$/i.test(color)))return {target,kind,...(f?{face:f}:{}),...(finish?{finish}:{color})};
  }
  throw Error('Invalid model edit.');
 });
}
