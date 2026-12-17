import * as T from 'three';
import {group,surfaces,tag,release} from './model.js';

import {polygonContains} from './fixture-placement.js';
export {polygonContains};
export const roomKey=r=>`room:${r.level}:${r.id}`;
export function catalog(root,levels,rooms){
 root.updateMatrixWorld(true);
 const cabinets=new Map(), appliances=[], patches=group(root,'Room floor finishes');
 levels.forEach((level,i)=>level.traverse(m=>{
  if(!m.isMesh)return;
  m.userData.designLevel=i;
  const d=m.userData, part=d.cabinet;
  if(part){const id=`${i}:${part.id}`, run=cabinets.get(id)||{id,label:part.label||part.id,parts:[]};
   const axis=part.axis??'z';m.geometry.computeBoundingBox();
   run.parts.push({m,axis,vertical:part.vertical??'y',role:part.role??'body',size:m.geometry.boundingBox.getSize(new T.Vector3()),pos:m.position.clone(),scale:m.scale.clone()});cabinets.set(id,run);}
  if(d.appliance){const b=new T.Box3().setFromObject(m,true),p=b.getCenter(new T.Vector3());
   const q=new T.Vector3(1,0,0).transformDirection(m.matrixWorld);
   appliances.push({id:`${i}:${d.appliance.id}`,kind:d.appliance.kind,label:m.name||d.appliance.kind,level:i,x:p.x,y:d.appliance.floorBase?0:b.min.y,z:p.z,turn:(Math.round(Math.atan2(-q.z,q.x)/(Math.PI/2))+4)%4,m});}
 }));
 for(const run of cabinets.values()){
  const primary=run.parts.find(p=>p.role==='body')||run.parts[0];
  run.backAnchored=primary.m.userData.cabinet?.wallBack===true;
  run.d=primary.size[primary.axis]*12;run.h=primary.size[primary.vertical]*12;
 }
 // Scope is assigned in world coordinates; partitions get separate room-facing finishes.
 for(const m of surfaces('interior')){
  if(m.userData.designLevel===undefined)continue;
  const g=m.geometry, normal=g.attributes.normal, p=g.attributes.position, index=g.index;
  const faceGroups=(g.groups.length?g.groups:[{start:0,count:index?.count??p.count,materialIndex:0}]).flatMap(row=>Array.from({length:row.count/3},(_,i)=>({start:row.start+i*3,count:3,materialIndex:row.materialIndex})));
  const adjacent=rooms.filter(r=>r.level===m.userData.designLevel);
  const rows=[];
  for(const row of faceGroups){
   const counts=new Map();
   for(let i=row.start;i<row.start+row.count;i+=3){
    const ids=[i,i+1,i+2].map(k=>index?index.getX(k):k);
    const normalWorld=new T.Vector3().fromBufferAttribute(normal,ids[0]).transformDirection(m.matrixWorld);
    if(Math.abs(normalWorld.y)>.5)continue;
    const center=new T.Vector3();ids.forEach(j=>center.add(new T.Vector3().fromBufferAttribute(p,j)));center.multiplyScalar(1/3).applyMatrix4(m.matrixWorld);
    for(const offset of [.04,.15,.35,.65]){
     const probe=center.clone().addScaledVector(normalWorld,offset);
     const r=adjacent.find(r=>polygonContains(r.poly,probe.x,probe.z));
     if(r){counts.set(roomKey(r),(counts.get(roomKey(r))||0)+1);break;}
    }
   }
   rows.push({...row,scope:[...counts].sort((a,b)=>b[1]-a[1])[0]?.[0]});
  }
  // When an already-trimmed mesh has no groups, classify each triangle independently.
  // Conversion is lazy in the editor, so the original scene is unchanged before edits.
  m.userData.wallFaces=rows;
 }
 return {cabinets,appliances,patches};
}

export function cabinetGeometry(run,spec,layout){
 const wall=spec?.wallSpan??(layout?.flushTop?layout.wallSpan:null), span=wall?(wall[1]-wall[0])/(layout.end-layout.start):1;
 const dr=(spec?.d??run.d)/run.d,hr=(spec?.h??run.h)/run.h;
 const primary=run.origin||run.parts.find(p=>p.role==='body')||run.parts[0];
 const vertical=primary.vertical,base=primary.pos[vertical]-primary.size[vertical]/2;
 const islandTop=run.id==='0:island'&&run.parts.find(p=>p.role==='top');
 const islandWidth=islandTop&&spec?.w ? spec.w/(islandTop.size.x*12) : 1;
 for(const {m,axis,role,size,pos,scale} of run.parts){
  m.position.copy(pos);m.scale.copy(scale);
  m.position[axis]=primary.pos[axis]+(pos[axis]-primary.pos[axis])*dr;
  m.scale[axis]*=dr;
  if(run.backAnchored&&axis===primary.axis){
   // Keep the wall side fixed and translate the front by the actual cabinet-depth difference.
   const front=axis==='x'?-1:1, change=(spec?.d??run.d)/12-run.d/12;
   m.position[axis]=pos[axis]+front*change/2;
   m.scale[axis]=scale[axis]*(size[axis]+change)/size[axis];
  }
  if(islandWidth!==1){m.position.x=islandTop.pos.x+(pos.x-islandTop.pos.x)*islandWidth;m.scale.x*=islandWidth;}
  if(wall){const along=layout.axis;m.position[along]=wall[0]+(pos[along]-layout.start)*span;m.scale[along]*=span;}
  if(role==='top'||role==='linkedTop')m.position[vertical]=base+(pos[vertical]-base-size[vertical]/2)*hr+size[vertical]/2;
  else {m.position[vertical]=base+(pos[vertical]-base)*hr;m.scale[vertical]*=hr;}
 }
}

export function roomFloorPatch(parent,room,y){
 const shape=new T.Shape(room.poly.map(([x,z])=>new T.Vector2(x,-z)));
 const geo=new T.ShapeGeometry(shape);geo.rotateX(-Math.PI/2);
 const m=new T.Mesh(geo);m.name=`${room.name} floor finish`;m.position.y=y+.003;m.receiveShadow=true;parent.add(m);tag(m,'floors');m.userData.designLevel=room.level;m.userData.roomScope=roomKey(room);return m;
}
export function clearPatches(group){for(const m of [...group.children]){release(m);m.removeFromParent();}}

export function tileGuide(point,spec,normal){
 const w=spec.w/12,l=spec.l/12;
 const origin=point.clone();
 // Align the guide with the very same world-coordinate repeat used on the surface.
 const u=Math.abs(normal.z)>.5||Math.abs(normal.y)>.5?new T.Vector3(1,0,0):new T.Vector3(0,0,1);
 const v=Math.abs(normal.y)>.5?new T.Vector3(0,0,1):new T.Vector3(0,1,0);
 origin.addScaledVector(u,Math.floor(point.dot(u)/w)*w-point.dot(u));
 origin.addScaledVector(v,Math.floor(point.dot(v)/l)*l-point.dot(v));
 origin.addScaledVector(normal,.018);
 const at=(a,b)=>origin.clone().addScaledVector(u,a).addScaledVector(v,b);
 const tile=[at(0,0),at(w,0),at(w,l),at(0,l),at(0,0)];
 const ruler=[at(0,0),at(2,0)];
 const marks=Array.from({length:25},(_,i)=>[at(i/12,0),at(i/12,-(i%12===0?.18:i%3===0?.11:.055))]).flat();
 return {tile,ruler,marks};
}
