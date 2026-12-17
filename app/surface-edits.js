import * as T from 'three';
import {finishMaterial,palette,setUV} from './model.js';
import {polygonContains,roomKey} from './design-surfaces.js';

export const shapes=['box','wall','opening','shelf','island','built-in'];
const presets={island:'marble', 'window seat':'white',beam:'walnut',fireplace:'concrete',bookshelf:'oak',countertop:'marble'};
export function semanticPreset(label){return Object.keys(presets).find(k=>new RegExp(`\\b${k}\\b`,'i').test(label));}
const conceptPieces=['partition','sink','dishwasher','cabinet','shelf','door','toilet','vanity'];
const safeId=s=>typeof s==='string'&&s.length>0&&s.length<=240;
const number=(n,min,max)=>Number.isFinite(n)&&n>=min&&n<=max;
const vec=(v,n,limit)=>Array.isArray(v)&&v.length===n&&v.every(x=>number(x,-limit,limit));
export function cleanOps(ops=[]){
 if(!Array.isArray(ops)||ops.length>500)throw Error('Invalid surface edits.');
 const ids=new Set();
 return ops.map(o=>{
  if(!o||!safeId(o.id)||ids.has(o.id)||!safeId(o.target))throw Error('Invalid edit ID.');ids.add(o.id);
  const z={id:o.id,target:o.target,kind:o.kind};
  switch(o.kind){
   case 'delete':case 'split':return z;
   case 'room-label':if(z.target.startsWith('room:')&&typeof o.label==='string'&&/^[a-z][a-z -]{0,59}$/.test(o.label))return {...z,label:o.label};break;
   case 'finish':if(Object.hasOwn(palette,o.finish)&&o.finish!=='custom')return {...z,finish:o.finish};break;
   case 'label':if(typeof o.label==='string'&&o.label.trim()&&o.label.length<=120)return {...z,label:o.label.trim()};break;
   case 'add':if(shapes.includes(o.shape)&&o.shape!=='opening'&&vec(o.at,3,1e6)&&number(o.yaw,-Math.PI*2,Math.PI*2)&&vec(o.size,3,600)&&o.size.every(n=>n>=1)&&Number.isInteger(o.level)&&o.level>=0&&o.level<100)return {...z,shape:o.shape,at:o.at,yaw:o.yaw,size:o.size,level:o.level,...(conceptPieces.includes(o.conceptPiece)&&/^#[0-9a-f]{6}$/i.test(o.color)?{conceptPiece:o.conceptPiece,color:o.color}:{})};break;
   case 'opening':if(number(o.station,-1e5,1e5)&&number(o.w,1,600)&&number(o.h,1,600)){
    if(o.openingType===undefined)return {...z,station:o.station,w:o.w,h:o.h};
    if(['door','window','opening'].includes(o.openingType)&&number(o.sill,0,120))return {...z,station:o.station,w:o.w,h:o.h,openingType:o.openingType,sill:o.sill};
   }break;
   case 'move':if(vec(o.delta,3,600))return {...z,delta:o.delta};break;
   case 'extend':if(number(o.amount,1,600)&&['width','height'].includes(o.axis))return {...z,amount:o.amount,axis:o.axis};break;
  }
  throw Error('Invalid surface edit.');
 });
}

// Stable across refresh and scene rebuild; never use a Three.js UUID or sibling index.
function identity(m, level){
 const d=m.userData;
 const parts=[level,d.wall??d.openingId??d.cabinet?.id??m.parent.name,m.name||d.kind,d.src??'',...m.position.toArray().map(v=>v.toFixed(4))];
 const text=JSON.stringify(parts);let a=2166136261,b=5381;
 for(const c of text){a=Math.imul(a^c.charCodeAt(0),16777619);b=Math.imul(b,33)^c.charCodeAt(0);}
 return `mesh:${level}:${(a>>>0).toString(36)}${(b>>>0).toString(36)}`;
}
const named=s=>s?s[0].toUpperCase()+s.slice(1):'';
const normalOf=(m,h)=>h.face.normal.clone().transformDirection(m.matrixWorld);
const direction=n=>Math.abs(n.y)>.55?(n.y>0?'top':'bottom'):Math.abs(n.x)>Math.abs(n.z)?(n.x>0?'east':'west'):(n.z>0?'south':'north');

export function createSurfaceEdits({root,levels,roof,rooms,placed,patches,floorY,visible,design,showLevel}){
 const edits=new T.Group();edits.name='Surface design edits';root.add(edits);
 const glazing=new T.MeshStandardMaterial({color:0xa1c6ce,transparent:true,opacity:.46,roughness:.2,depthWrite:false});
 const byMesh=new WeakMap(), byId=new Map(), roomRows=new Map(), generated=new Map(), hidden=new Map(), cached=new Map();
 let labels=new Map();
 root.updateMatrixWorld(true);
 for(const room of rooms){const id=`floor:${roomKey(room)}`;const r={id,room,level:room.level,name:`${named(room.name)} floor`};roomRows.set(roomKey(room),r);byId.set(id,r);}
 levels.forEach((node,level)=>node.traverse(m=>{
  if(!m.isMesh)return;
  const d=m.userData, room=roomRows.get(d.roomScope);
  if(d.surface==='floors'&&room){room.m=m;byMesh.set(m,room);m.userData.surfaceId=room.id;return;}
  if(d.surface==='floors'||d.kind==='floor'){if(d.stair)return;byMesh.set(m,{level,sharedFloor:true});return;}
  if(m.name==='Floor structure'){byMesh.set(m,{id:`ceiling:${level-1}`,level:level-1,m,name:'Ceiling',ceiling:true});if(level>0)byId.set(`ceiling:${level-1}`,byMesh.get(m));return;}
  const id=identity(m,level), wall=!!(d.wallSolid||d.kind==='wall');
  const row={id,m,level,wall,editableWall:d.editableWall===true,vertical:d.kind==='wall'?'z':'y',name:m.name||({glass:'Window',door:'Door',wall:d.editableWall?'Interior wall':'Exterior wall',fixture:named(d.fixture)}[d.kind]??named(d.kind??'Surface'))};
  if(byId.has(id))return;
  byId.set(id,row);byMesh.set(m,row);m.userData.surfaceId=id;
 }));
 roof?.traverse(m=>{if(!m.isMesh||m.userData.kind!=='roof')return;const level=levels.length-1,id=identity(m,level),row={id,m,level,name:'Ceiling',ceiling:true};byMesh.set(m,row);byId.set(id,row);m.userData.surfaceId=id;});
 function hide(m){if(!hidden.has(m))hidden.set(m,m.visible);m.visible=false;}
 function reset(){
  for(const [m,was] of hidden)m.visible=was;hidden.clear();generated.clear();
  for(const n of [...edits.children]){n.traverse(m=>m.geometry?.dispose());n.removeFromParent();}
 }
 function mat(key){if(!cached.has(key)){const [,w,l]=palette[key];cached.set(key,finishMaterial({key,w,l}));}return cached.get(key);}
 function tint(color){if(!cached.has(color))cached.set(color,new T.MeshStandardMaterial({color,roughness:.75}));return cached.get(color);}
 function mesh(g,name,w,h,d,x,y,z,material){const m=new T.Mesh(new T.BoxGeometry(w,h,d),material);m.name=name;m.position.set(x,y,z);m.castShadow=m.receiveShadow=true;g.add(m);return m;}
 function attach(row,group){group.name=row.name;group.userData={surfaceId:row.id,designLevel:row.level,src:row.m?.userData.src??row.room?.src??'User design concept',...(row.m?.userData.objectId?{objectId:row.m.userData.objectId}:{})};if(labels.has(row.id))group.userData.semanticLabel=labels.get(row.id);edits.add(group);generated.set(row.id,{...row,display:group});}
 function shapeFloor(row){const shape=new T.Shape(row.room.poly.map(([x,z])=>new T.Vector2(x,-z)));const geometry=new T.ShapeGeometry(shape);geometry.rotateX(-Math.PI/2);return geometry;}
 function floorMesh(row,material){const m=new T.Mesh(shapeFloor(row),material);m.position.y=floorY(row.level)+.009;m.receiveShadow=true;return m;}
 function dress(group,base,preset,label){
  group.updateMatrixWorld(true);const b=new T.Box3().setFromObject(base,true),p=b.getCenter(new T.Vector3()),s=b.getSize(new T.Vector3());
  if(s.x<.1||s.z<.05)return;
  const detail=new T.Group();detail.userData.src='User semantic preset';edits.add(detail);
  // World-aligned details are only added to volumes that are square to the plan axes.
  const x=new T.Vector3(1,0,0).transformDirection(base.matrixWorld);if(Math.max(Math.abs(x.x),Math.abs(x.z))<.999){detail.removeFromParent();return;}
  const top=(name,w,h,d,key)=>mesh(detail,name,w,h,d,p.x,b.max.y+h/2,p.z,mat(key));
  if(preset==='island')top('Stone island top',s.x+1/6,.125,s.z+1/6,'marble');
  if(preset==='window seat')top('Seat cushion',s.x*.94,.19,s.z*.94,'white');
  if(preset==='fireplace')top('Hearth mantel',s.x+.16,.15,s.z+.2,'walnut');
  if(preset==='bookshelf'&&s.y>.6){for(let i=1;i<4;i++)mesh(detail,'Bookcase shelf',s.x,.08,s.z+.08,p.x,b.min.y+s.y*i/4,p.z,mat('oak'));}
  for(const m of detail.children){m.userData.surfaceId=group.userData.surfaceId;m.userData.designLevel=group.userData.designLevel;}
  if(detail.children.length){detail.userData.semanticLabel=label;group.attach(detail);}else detail.removeFromParent();
 }
 function sync(){
  reset();labels=new Map();const series=new Map();
  for(const op of design().surfaceOps??[]){if(op.kind==='room-label')continue;const id=op.kind==='add'?`added:${op.id}`:op.target;if(!series.has(id))series.set(id,[]);series.get(id).push(op);if(op.kind==='label')labels.set(id,op.label);}
  root.updateMatrixWorld(true);
  for(const [id,ops] of series){
   const add=ops.find(o=>o.kind==='add'),row=byId.get(id)??placedRow(id)??(add?{id,level:add.level,name:named(add.conceptPiece??add.shape),wall:add.shape==='wall'||!!add.conceptPiece,editableWall:add.shape==='wall',movable:true,vertical:'y'}:null);
   if(!row)continue;
   const deleted=ops.some(o=>o.kind==='delete');
   const finish=ops.findLast(o=>o.kind==='finish'),label=labels.get(id),preset=semanticPreset(label??(add?.shape==='island'?'island':''));
   if(row.room){
    const patch=patches.children.find(m=>m.userData.roomScope===roomKey(row.room));
    if(deleted){if(row.m)hide(row.m);if(patch)hide(patch);}
    if(!deleted&&(finish||label)){
     const base=patch?.material??row.m?.material;
     const g=new T.Group(),m=floorMesh(row,finish?mat(finish.finish):(Array.isArray(base)?base[0]:base)??mat('white'));g.add(m);
     attach(row,g);m.updateWorldMatrix(true,false);if(finish)setUV(m,...palette[finish.finish].slice(1,3),false,true);
    }
    continue;
   }
   if(row.m&&!row.m.visible&&!hidden.has(row.m)&&!row.m.userData.objectId)continue;
   if(row.m)hide(row.m);
   if(deleted)continue;
   const group=new T.Group();let base,w,h,d;
   if(add){[w,d,h]=add.size.map(x=>x/12);group.position.fromArray(add.at);group.rotation.y=add.yaw;group.translateY(h/2);}
   else row.m.matrixWorld.decompose(group.position,group.quaternion,group.scale);
   const material=finish?mat(finish.finish):preset&&preset!=='island'&&preset!=='window seat'?mat(presets[preset]):row.m?.material??mat(add?.shape==='wall'?'plaster':'oak');
   if(row.m){if(row.m.isMesh){row.m.geometry.computeBoundingBox();({x:w,y:h,z:d}=row.m.geometry.boundingBox.getSize(new T.Vector3()));}}
   const state={...row};
   const changes=ops.filter(o=>['split','extend','opening'].includes(o.kind));
   if(changes.length&&row.editableWall){
    const generatedVertical=row.vertical==='z';let H=generatedVertical?d:h;const depth=generatedVertical?h:d;let bottom=-H/2;
    for(const o of changes)if(o.kind==='extend'){if(o.axis==='width')w+=o.amount/12;else H+=o.amount/12;}
    state.wallSize={width:w,height:generatedVertical?depth:H,depth:generatedVertical?H:depth};state.cut=changes.some(o=>o.kind==='opening');
    state.planOpenings=[];
    const borders=[-w/2,w/2,...(changes.some(o=>o.kind==='split')?[0]:[])];const openings=[];
    for(const o of changes.filter(o=>o.kind==='opening')){
     const a=o.station-o.w/24,b=o.station+o.w/24,sill=(o.sill??0)/12,head=sill+o.h/12;if(a<=-w/2||b>=w/2||head>=H||openings.some(p=>p.a<b&&p.b>a))continue;
     borders.push(a,b);openings.push({a,b,head,sill,type:o.openingType});state.planOpenings.push({station:o.station,w:o.w,openingType:o.openingType});
    }
    const cuts=[...new Set(borders)].sort((a,b)=>a-b);
    for(let i=1;i<cuts.length;i++){
     const a=cuts[i-1],b=cuts[i],x=(a+b)/2,cut=openings.find(o=>x>o.a&&x<o.b);
     const piece=(name,w,lo,hi,x,d=depth,matl=material)=>{const y=bottom+(hi+lo)/2;return mesh(group,name,w,generatedVertical?d:hi-lo,generatedVertical?hi-lo:d,x,generatedVertical?0:y,generatedVertical?y:0,matl);};
     piece(cut?'Opening header':row.name,b-a,cut?.head??0,H,x);
     if(cut?.sill)piece('Window sill',b-a,0,cut.sill,x);
     if(cut?.type==='door'||cut?.type==='window'){
      const window=cut.type==='window', frame=mat(window?'steel':'walnut'),k=.055;
      for(const edge of [a+k/2,b-k/2])piece('Opening jamb',k,cut.sill,cut.head,edge,depth,frame);
      piece('Opening trim',b-a,cut.head-k,cut.head,x,depth,frame);
      if(window)piece('Window trim',b-a,cut.sill,cut.sill+k,x,depth,frame);
      const panel=piece(window?'Window glass':'Door leaf',b-a-k*2,cut.sill+k,cut.head-k,x,window?.05:.12,window?glazing:mat('white'));
      panel.userData.planOpening=cut.type;
      if(!window)piece('Door handle',.16,3,3.06,b-.22,.26,frame);
     }
    }
   }else if(add?.conceptPiece){
    const k=add.conceptPiece, color=tint(add.color), top=tint('#d8d2c9'), dark=tint('#344745'), porcelain=tint('#f7f4ed');
    const part=(n,W,H,D,X,Y,Z,m)=>mesh(group,n,W,H,D,X,Y,Z,m);
    if(k==='sink'||k==='vanity'){
     base=part(row.name,w,h-.3,d,0,-.15,0,color);
     const rim=.18;for(const xx of [-1,1])part('Counter rim',rim,.19,d,xx*(w-rim)/2,(h-.19)/2,0,top);
     for(const zz of [-1,1])part('Counter rim',w-2*rim,.19,rim,0,(h-.19)/2,zz*(d-rim)/2,top);
     part('Basin',w-2*rim,.07,d-2*rim,0,h/2-.24,0,k==='vanity'?porcelain:dark);
     part('Faucet',.07,.29,.07,0,h/2+.14,-(d-rim)/2,dark);
    }else if(k==='toilet'){
     base=part('Toilet pedestal',w*.52,1,d*.55,0,-h/2+.5,-d*.1,porcelain);
     const bowl=new T.Mesh(new T.CylinderGeometry(.5,.36,.36,24),porcelain);bowl.position.set(0,-h/2+1.2,-d*.15);bowl.scale.set(w,.95,d*.73);group.add(bowl);
     part('Toilet tank',w*.85,1.2,d*.25,0,h/2-.6,d*.32,porcelain);
    }else if(k==='cabinet'||k==='dishwasher'){
     base=part(row.name,w,h-.12,d,0,-.06,0,color);part('Worktop',w,.12,d,0,h/2-.06,0,top);
    }else {base=part(row.name,w,h,d,0,0,0,color);if(k==='door')part('Door pull',.14,.055,.11,w/2-.22,0,d/2,dark);}
    group.userData.conceptPiece=k;
   }else if(add){base=mesh(group,row.name,w,h,d,0,0,0,material);}
   else if(row.m.isMesh){base=new T.Mesh(row.m.geometry.clone(),material);base.castShadow=row.m.castShadow;base.receiveShadow=row.m.receiveShadow;group.add(base);}
   else {for(const node of row.m.children)group.add(node.clone(true));group.traverse(m=>{if(m.isMesh){m.geometry=m.geometry.clone();if(finish||(preset&&preset!=='island'&&preset!=='window seat'))m.material=material;}});base=group;}
   for(const o of ops.filter(o=>o.kind==='move'))group.position.add(new T.Vector3().fromArray(o.delta).divideScalar(12));
   attach({...state,wallSize:state.wallSize??(add?{width:w,height:h,depth:d}:undefined)},group);group.updateWorldMatrix(true,true);
   if(finish)group.traverse(m=>{if(m.isMesh)setUV(m,...palette[finish.finish].slice(1,3),false,true);});
   if(base&&preset&&!add?.conceptPiece)dress(group,base,preset,label??add?.shape);
  }
  visibility();
 }
 function visibility(){for(const row of generated.values())row.display.visible=showLevel(row.level)&&(!row.ceiling||visible(row.m.parent));}
 function placedRow(id){if(!id.startsWith('object:'))return null;const m=placed.children.find(o=>`object:${o.userData.objectId}`===id);return m?{id,m,level:design().objects.find(o=>o.id===m.userData.objectId)?.level,name:m.name,movable:true}:null;}
 function lookup(id){return generated.get(id)??byId.get(id)??placedRow(id);}
 function pick(ray){
  for(const h of ray.intersectObject(root,true)){
   const m=h.object;if(!visible(m))continue;
   const normal=normalOf(m,h);let row=byMesh.get(m);
   for(let n=m;n&&n!==root&&!row;n=n.parent){if(n.userData.surfaceId)row=lookup(n.userData.surfaceId);if(!row&&n.userData.objectId)row=placedRow(`object:${n.userData.objectId}`);}
   if(!row&&m.userData.roomScope)row=roomRows.get(m.userData.roomScope);
   if(!row)return null; // Visible non-editable geometry occludes the selection behind it.
   if(row.sharedFloor){const r=rooms.find(r=>r.level===row.level&&polygonContains(r.poly,h.point.x,h.point.z));row=r&&roomRows.get(roomKey(r));if(!row)return null;}
   if(row.room&&normal.y<.6)return null;
   if(row.ceiling&&(row.level<0||normal.y>-.6))return null;
   const face=row.wall?direction(normal):null;
   return {row,id:row.id,key:face?`${row.id}/${face}`:row.id,name:face?`${row.name} · ${face} face`:row.name,point:h.point,normal,hit:h};
  }
  return null;
 }
 function preview(p){
  const row=lookup(p.id);if(!row)return null;
  if(!showLevel(row.level))return null;
  if(row.room)return floorMesh(row,new T.MeshBasicMaterial({color:0xf3a83c,transparent:true,opacity:.48,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}));
  const target=row.display??row.m;if(!target||!visible(target))return null;
  const box=new T.BoxHelper(target,0xf3a83c);box.material.depthTest=false;box.renderOrder=80;return box;
 }
 function prunes(m){return hidden.has(m);}
 function labelExamples(){return (design().surfaceOps??[]).filter(o=>o.kind==='label').map(({id:editId,target:surfaceId,label})=>{const r=lookup(surfaceId);return {editId,surfaceId,label,preset:semanticPreset(label)??null,source:r?.m?.userData.src??r?.room?.src??'User design concept',level:r?.level};});}
 function wallBounds(level){const out=[];for(const row of generated.values())if(row.level===level&&row.wall){row.display.updateWorldMatrix(true,true);for(const m of row.display.children)if(m.isMesh){const b=new T.Box3().setFromObject(m);if(b.min.y<floorY(level)+5&&b.max.y>floorY(level)+1)out.push(b);}}return out;}
 return {displayRows:()=>generated.values(),pick,sync,reset,visibility,lookup,preview,prunes,labelExamples,wallBounds,labelFor:id=>labels.get(id)};
}
