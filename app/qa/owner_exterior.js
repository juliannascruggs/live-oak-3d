// Spatial checks for the facts in site photos 1–4 and BRIEF-v4. All
// dimensions are scene feet; photo counts/relationships are not survey data.
import * as T from 'three';
import {siteLayout} from '../site-data.js';
export function check(root){
 root.updateMatrixWorld(true);
 const {minX,maxX,minZ,maxZ}=siteLayout.carport;
 const meshes=[];root.traverseVisible(m=>{if(m.isMesh)meshes.push(m);});
 const bounds=m=>new T.Box3().setFromObject(m);
 const named=n=>meshes.filter(m=>m.name===n);
 const one=n=>named(n)[0];
 const box=(x,y,z,X,Y,Z)=>new T.Box3(new T.Vector3(x,y,z),new T.Vector3(X,Y,Z));
 const bay=box(minX+.02,-1.95,minZ+.02,maxX-.02,8,maxZ-.02);
 const fence=meshes.filter(m=>/fence|slat|chain-link/i.test(m.name)||m.parent.name==='Chain-link mesh');
 const fenceInBay=fence.filter(m=>bounds(m).intersectsBox(bay)).map(m=>m.name);
 const rocks=meshes.filter(m=>m.parent.name==='Rock garden behind carport'&&bounds(m).max.y<0&&bounds(m).getCenter(new T.Vector3()).z<minZ);
 const continuation=fence.some(m=>{const b=bounds(m);return b.max.x<minX&&b.max.x>minX-3&&b.max.z<minZ;});
 const wall=one('Gray carport wall'), post=one('Northwest corner support');
 // Project local major axis into geographic north (survey registration N30°E).
 const north=new T.Vector3(Math.sqrt(3)/2,0,-.5);
 const bearing=wall?Math.acos(Math.min(1,Math.abs(new T.Vector3(1,0,0).transformDirection(wall.matrixWorld).dot(north))))*180/Math.PI:null;
 const pb=post&&bounds(post), slab=one('Carport slab'), canopy=one('Separate carport canopy');
 const sb=slab&&bounds(slab), cb=canopy&&bounds(canopy);
 const postInCorner=!!(pb&&sb&&cb&&pb.max.x-pb.min.x<1&&pb.max.z-pb.min.z<1&&Math.abs(pb.max.x-maxX)<.5&&Math.abs(pb.min.z-minZ)<.5&&Math.abs(pb.min.y-sb.max.y)<.25&&Math.abs(pb.max.y-cb.min.y)<1.2);
 const glazing=meshes.filter(m=>m.name==='Glazing');
 const entryGlass=glazing.find(m=>m.parent.name.startsWith('entry ·')&&m.parent.userData.facade==='Bouldin');
 const eb=entryGlass&&bounds(entryGlass), step=one('Black entry step');
 const route=[...named('Stepped concrete walk'),...named('Entry walkway landing')].map(bounds).sort((a,b)=>b.max.x-a.max.x);
 const pathZ=1.8, pathEnd=eb?.getCenter(new T.Vector3()).x;
 const routeClear=!!(sb&&route.length>=2&&pathEnd!=null&&route[0].max.x>=sb.min.x-.05&&route.at(-1).min.x<=pathEnd&&route.every((b,i)=>b.min.z<=pathZ-1.4&&b.max.z>=pathZ+1.4&&(!i||(b.max.x>=route[i-1].min.x-.05&&b.max.y>route[i-1].max.y&&b.max.y-route[i-1].max.y<=.67)))&&step&&Math.abs(bounds(step).max.y-route.at(-1).max.y)<=.25);
 const pathBlockers=pathEnd==null?['missing entry']:meshes.filter(m=>{
  const b=bounds(m);return b.intersectsBox(box(pathEnd,0,.7,minX-.02,6,2.9))&&b.max.y-b.min.y>2;
 }).map(m=>m.name);
 const windows=glazing.filter(m=>/^(window|stacked) ·/.test(m.parent.name)&&m.parent.userData.facade==='Bouldin').map(bounds);
 // Looking from Bouldin (+Z), decreasing X is left. A window must
 // be in the same wall and wholly left, not merely count as another opening.
 const sideWindow=eb&&windows.find(b=>b.max.x<eb.min.x&&eb.min.x-b.max.x<11&&Math.abs(b.max.z-eb.max.z)<.28&&b.max.y>6);
 const sconces=named('Black wall sconce').map(bounds).filter(b=>eb&&b.max.z>=-.1&&b.min.y>4&&b.max.y<9&&Math.min(Math.abs(b.max.x-eb.min.x),Math.abs(b.min.x-eb.max.x))<9);
 const upper=root.getObjectByName('Upper floor');
 const dark=meshes.filter(m=>m.userData.wallSolid&&m.material.name==='black wood'&&m.parent.name==='Facade 3'&&m.parent.parent===upper).map(bounds);
 const frontBands=n=>named(n).map(bounds).filter(b=>dark.some(d=>Math.min(d.max.x,b.max.x)-Math.max(d.min.x,b.min.x)>2&&b.max.z>d.max.z+.03));
 const top=frontBands('Upper projecting soffit'), lower=frontBands('Overhang edge');
 // Project band vertices onto each measured façade's outward normal.
 // Compare along the run (not just at a corner shared with another face).
 const projectingWhiteEdges=[];
 for(const facade of upper.children.filter(g=>g.children.some(m=>m.userData.wallSolid&&m.material.name==='white stucco'))){
  const solids=facade.children.filter(m=>m.userData.wallSolid);
  const length=Math.max(...solids.map(m=>m.position.x+m.geometry.parameters.width/2));
  for(const m of meshes.filter(m=>m.userData.upperEdge||/Continuous white roof fascia|Miter cap|Overhang edge/.test(m.name))){
   const a=m.geometry.attributes.position, v=new T.Vector3(), span=new T.Box3();
   for(let i=0;i<a.count;i++)span.expandByPoint(facade.worldToLocal(v.fromBufferAttribute(a,i).applyMatrix4(m.matrixWorld)));
   // Perpendicular returns can legitimately cross the infinite plane; test
   // members on this plane and legacy caps with only a short normal span.
   if((m.userData.facadeIndex===Number(facade.name.split(' ').at(-1))||span.max.z-span.min.z<1)&&
      span.min.z<=1/12 && span.max.z>1/12+1e-5 && Math.min(length,span.max.x)-Math.max(0,span.min.x)>1/12)
    projectingWhiteEdges.push({facade:facade.name,member:m.name,projectionIn:Math.round(span.max.z*120)/10});
  }
 }
 const patio=windows.find(b=>b.max.x>=14&&b.max.x<17&&b.min.x>12&&b.max.y>5);
 const fasciaAt=(n,b)=>b&&named(n).map(bounds).some(f=>f.max.y>b.max.y&&f.min.x<b.max.x&&f.max.x>b.min.x&&f.max.z>b.max.z+1);
 const mass=one('Projecting white stucco fireplace'), masonry=one('Gray masonry behind fireplace'), wood=one('Wood siding band below upper stucco');
 const localZ=(m,facade)=>{const v=m.position.clone(), attr=m.geometry.attributes.position;let depth=-Infinity;for(let i=0;i<attr.count;i++)depth=Math.max(depth,facade.worldToLocal(v.fromBufferAttribute(attr,i).applyMatrix4(m.matrixWorld)).z);return depth;};
 const slider=glazing.filter(m=>m.parent.name.startsWith('slider ·')&&m.parent.userData.facade==='Live Oak end');
 const slidersFlush=slider.length===2&&slider.every(m=>{const g=m.parent.parent;const frames=m.parent.children.filter(f=>/frame/i.test(f.name));return g.children.some(f=>f.userData.wallSolid&&f.material.name==='gray block')&&frames.length>=4&&frames.every(f=>Math.abs(localZ(f,g))<=.02);});
 const projection=!!(mass&&masonry&&mass.material.name==='white stucco'&&masonry.material.name==='gray block'&&mass.parent===masonry.parent&&localZ(mass,mass.parent)-localZ(masonry,mass.parent)>.25&&mass.geometry.parameters.width<masonry.geometry.parameters.width);
 const floorBounds=n=>bounds(root.getObjectByName(n).getObjectByName('Floor slab'));
 const g=floorBounds('Ground floor'), u=floorBounds('Upper floor');
 const overhang=u.max.z-g.max.z;
 return {
  flushUpperStucco:{pass:!projectingWhiteEdges.length,projectingWhiteEdges},
  carportFence:{pass:!fenceInBay.length&&!!rocks.length&&continuation,fenceInBay,rocks:rocks.length,continuation},
  carportBearing:{pass:bearing!=null&&bearing<5&&wall.material.name==='gray block'&&wall.geometry.parameters.width>3*wall.geometry.parameters.depth,bearing},
  carportCornerPost:{pass:postInCorner},
  entryNoPost:{pass:!pathBlockers.length,pathBlockers},
  gradedRoute:{pass:routeClear,heights:route.map(b=>b.max.y)},
  // Photos (site_img4/6, MLS 001/002): solid wall + sconce immediately left of the door; the owner's
  // 'window left of the front door' is the tall window at the LEFT END of the blue cladding (R35).
  windowLeftOfEntry:{pass:!!sideWindow&&!!eb&&eb.min.x-bounds(sideWindow).max.x>6},
  twoFrontLedges:{pass:top.length>0&&lower.length>0&&Math.min(...top.map(b=>b.min.y))-Math.max(...lower.map(b=>b.max.y))>5},
  entrySconces:{pass:sconces.length>=1&&sconces.length<=2&&named('Black wall sconce').length===4,count:sconces.length,frontageCount:named('Black wall sconce').length},
  photo3WindowsCanopies:{pass:!!(sideWindow&&patio&&fasciaAt('Patio window canopy',patio)&&fasciaAt('Entry canopy',eb))},
  facadeFinishZones:{pass:projection&&wood?.material.name==='black wood'&&bounds(wood).max.y<u.max.y&&meshes.some(m=>m.userData.wallSolid&&m.material.name==='white stucco'&&m.parent.name==='Facade 5'&&m.parent.parent.name==='Ground floor')},
  cantileverAndFlush:{pass:overhang>=1&&slidersFlush&&projection,overhang,slidersFlush,projection}
 };
}
