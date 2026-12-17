import * as T from 'three';
export function planGeometry(levels, floorY, blocked){
 return levels.map((level,i)=>{const walls=[],features=[];
  level.traverse(m=>{
   if(!m.isMesh)return;
   const d=m.userData, wall=d.wallSolid||d.kind==='wall';
   const furniture=d.cabinet||d.appliance||d.fixture||d.stairTread||d.stairLanding||d.kind==='stair'||d.openingId||d.doorLeaf;
   if(!wall&&!furniture)return;
   m.geometry.computeBoundingBox();const {min,max}=m.geometry.boundingBox;
   if(wall){
    const gen=d.kind==='wall', middle=min.clone().lerp(max,.5),a=m.localToWorld(middle.clone().setX(min.x)),b=m.localToWorld(middle.clone().setX(max.x));
    const box=new T.Box3().setFromObject(m,true), height=box.max.y-box.min.y;
    if(box.min.y>floorY(i)+4||box.max.y<floorY(i)+.08)return;
    walls.push({id:d.surfaceId,a:[a.x,a.z],b:[b.x,b.z],length:Math.hypot(b.x-a.x,b.z-a.z),depth:gen?max.y-min.y:max.z-min.z,height,cuttable:!!d.editableWall&&m.geometry.parameters?.width>0&&Math.abs(box.min.y-floorY(i))<.04,active:()=>!blocked(m)});
   }else{
    const box=new T.Box3().setFromObject(m,true), name=d.stairTread||d.stairLanding||d.kind==='stair'?'Stairs':d.openingId||d.doorLeaf?'Existing opening':m.name;
    if(box.max.y<floorY(i)+.1||name!=='Stairs'&&box.min.y>floorY(i)+5)return;
    features.push({name,upperStair:name==='Stairs'&&/Upper flight|Landing/i.test(m.name),opening:name==='Existing opening',bounds:[box.min.x,box.min.z,box.max.x,box.max.z],headroom:box.min.y-floorY(i),active:()=>!blocked(m)&&m.visible});
   }
  });return {walls,features};
 });
}
