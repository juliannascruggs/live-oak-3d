import * as T from 'three';

// Project the current model, independent of the 3D camera's story toggle.
export function planGeometry(levels, floorY, {edited=[],placed=[],review=()=>{}}={}){
 const out=levels.map(()=>({walls:[],features:[]})), replacements=new Set();
 const active=()=>true;
 const partitionDoors=levels.map(()=>new Map());
 levels.forEach((level,i)=>level.traverse(m=>{
  const {partitionDoor,surfaceId}=m.userData;
  if(partitionDoor&&surfaceId){const ids=partitionDoors[i].get(partitionDoor)??[];ids.push(surfaceId);partitionDoors[i].set(partitionDoor,ids);}
 }));
 function walk(n,visit){if(!n.visible)return;if(n.isMesh)visit(n);for(const c of n.children)walk(c,visit);}
 function project(i,m,source=m,row){
  const d=source?.userData??{}, id=row?.id??d.surfaceId;
  const wall=row?.wall??(d.wallSolid||d.kind==='wall');
  const stair=d.stairTread||d.stairLanding||d.kind==='stair';
  const opening=d.openingId||d.doorLeaf||['door','glass','threshold'].includes(d.kind);
  if(!wall&&!row&&!stair&&!opening&&!d.cabinet&&!d.appliance&&!d.fixture&&d.kind!=='fixture')return;
  const box=new T.Box3().setFromObject(m,true), y=floorY(i),height=box.max.y-box.min.y;
  if(box.isEmpty())return;
  if(wall){
   if(box.min.y>y+4||box.max.y<y+.08)return;
   let min,max;
   if(row?.planOpenings){const s=row.wallSize;max=new T.Vector3(s.width/2,s.height/2,s.depth/2);min=max.clone().negate();}
   else{m.geometry.computeBoundingBox();({min,max}=m.geometry.boundingBox);}
   const verticalZ=row?.vertical==='z'||d.kind==='wall', mid=min.clone().lerp(max,.5);
   const a=m.localToWorld(mid.clone().setX(min.x)),b=m.localToWorld(mid.clone().setX(max.x));
   const side=m.localToWorld(mid.clone().setComponent(verticalZ?1:2,verticalZ?max.y:max.z)),center=m.localToWorld(mid);
   const length=Math.hypot(b.x-a.x,b.z-a.z);if(length<=.001)return;
   const w={id,assembly:d.wall??source?.parent?.name,modelPartition:d.editableWall&&source?.parent?.userData.renderWall?source.parent.name:null,
    a:[a.x,a.z],b:[b.x,b.z],length,depth:2*Math.hypot(side.x-center.x,side.z-center.z),height,
    cuttable:!!(row?.editableWall??d.editableWall)&&!!(row?.wallSize||m.geometry?.parameters?.width)&&Math.abs(box.min.y-y)<.04,
    openings:(row?.planOpenings??[]).map(o=>({...o,station:o.station*length/(max.x-min.x),w:o.w*length/(max.x-min.x)})),active};
   review(w);
   if(w.correction?.length){w.doors=partitionDoors[i].get(w.modelPartition?.slice('Partition '.length))??[];}
   out[i].walls.push(w);
  }else{
   if(!stair&&(box.max.y<y+.08||box.min.y>y+5))return;
   const name=stair?'Stairs':opening?'Existing opening':row?.name??m.name;
   out[i].features.push({id,name,upperStair:name==='Stairs'&&/Upper flight|Landing/i.test(m.name),opening:!!opening,
    bounds:[box.min.x,box.min.z,box.max.x,box.max.z],headroom:box.min.y-y,active});
  }
 }
 levels.forEach((level,i)=>{for(const child of level.children)walk(child,m=>{
  project(i,m);
  // The stair belongs to the lower group, but connects both floor plans.
  if(i===0&&levels[1]&&m.parent.name==='Two-flight stair'&&/Upper flight|Landing/.test(m.name))project(1,m);
 });});
 for(const row of edited){
  if(!out[row.level]||row.room||row.ceiling)continue;
  replacements.add(row.id);
  const g=row.display;
  if(!g.children.some(n=>n.visible))continue;
  if(row.wall){const m=row.planOpenings?g:g.children.find(n=>n.isMesh&&n.visible);if(m)project(row.level,m,row.m,row);}
  else project(row.level,g,row.m,row);
 }
 for(const {id,name,level,node} of placed){
  if(!out[level]||replacements.has(id))continue;
  const box=new T.Box3();if(node.isMesh)box.union(new T.Box3().setFromObject(node,true));
  else for(const child of node.children)walk(child,m=>box.union(new T.Box3().setFromObject(m,true)));
  if(box.isEmpty())continue;
  out[level].features.push({id,name,bounds:[box.min.x,box.min.z,box.max.x,box.max.z],headroom:box.min.y-floorY(level),active});
 }
 return out;
}
