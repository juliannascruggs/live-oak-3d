import * as T from 'three';
import {terrainHeight} from './site-terrain.js';
import {direction,nearest,seasonalSun} from './lot-context.js';

// East, north, elevation in the same local feet as the lot (parent converts Z-up).
export function makeContext(c,site){
 const group=new T.Group(),dem=site.terrain;
 const z=p=>terrainHeight(dem,...p);
 const mat=(color,extra={})=>new T.MeshStandardMaterial({color,roughness:1,...extra});
 const neighbor=mat('#c0b8ad'),unknown=mat('#d0c4ae'),road=mat('#414953',{side:T.DoubleSide}),walk=mat('#dbceb5',{side:T.DoubleSide}),edgeMark=mat('#aca18c',{side:T.DoubleSide});
 const tree=mat('#47755b',{roughness:1}),trunk=mat('#475746');
 const add=(geometry,material,role)=>{const m=new T.Mesh(geometry,material);m.userData.role=role;group.add(m);return m;};
 const counts={buildings:0,trees:0,street:0,pavement:0};
 for(const {ring,height} of c.buildings){
  const ground=ring.map(z).filter(Number.isFinite);if(!ground.length)continue;
  const shape=new T.Shape(ring.map(p=>new T.Vector2(...p)));
  const base=Math.min(...ground),m=add(new T.ExtrudeGeometry(shape,{depth:(height??12)+Math.max(...ground)-base,bevelEnabled:false}),height?neighbor:unknown,'mapped-building');
  m.position.z=base;m.receiveShadow=true;counts.buildings++;
 }
 for(const p of c.trees){
  const ground=z(p);if(ground===null)continue;
  const post=add(new T.CylinderGeometry(.28,.38,6,8),trunk,'recorded-tree');post.rotation.x=Math.PI/2;post.position.set(...p,ground+3);
  // All crown lobes remain at the mapped public-tree location; no inferred private trees.
  const crown=new T.InstancedMesh(new T.IcosahedronGeometry(1,2),tree,7);
  const lobe=new T.Object3D(), shade=new T.Color();crown.userData.role='tree-symbol';
  for(let i=0;i<7;i++){
   const a=i*2.39996+p[0]*.13, r=i===0?0:2.05+(i%3)*.24;
   lobe.position.set(p[0]+Math.cos(a)*r,p[1]+Math.sin(a)*r,ground+(i===0?9.25:7.2+(i%3)*.52));
   lobe.scale.set(2.68+(i%3)*.20,2.39,1.45+(i%4)*.17);lobe.rotation.z=a;lobe.updateMatrix();
   crown.setMatrixAt(i,lobe.matrix);crown.setColorAt(i,shade.set(i%2?'#b8ae86':'#d7ddae'));
  }
  crown.computeBoundingSphere();group.add(crown);counts.trees++;
 }
 function ribbon(a,b,material,role){
  let prior=null;const verts=[];
  const cross=Math.max(1,Math.ceil(Math.max(...a.map((p,i)=>Math.hypot(p[0]-b[i][0],p[1]-b[i][1])))/.75));
  for(let i=0,n=Math.max(1,Math.ceil(Math.hypot(a[1][0]-a[0][0],a[1][1]-a[0][1])/.75));i<=n;i++){
   const lerp=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
   const row=Array.from({length:cross+1},(_,k)=>{const xy=lerp(lerp(...a,i/n),lerp(...b,i/n),k/cross),h=z(xy);return h===null?null:[...xy,h+(role==='mapped-pavement'?.10:.16)];});
   for(let k=1;prior&&k<=cross;k++){const a=prior[k-1],b=prior[k],c=row[k-1],d=row[k];if(a&&b&&c&&d)verts.push(...a,...b,...c,...c,...b,...d);}
   prior=row;
  }
  if(!verts.length)return false;
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(verts,3));geo.computeVertexNormals();add(geo,material,role).receiveShadow=true;return true;
 }
 for(const path of c.street.paths)for(let i=1;i<path.length;i++){
  const a=path[i-1],b=path[i],dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy);if(length<.1)continue;
  // Project each short piece to the matched centerline; reject corner fragments that
  // are not approximately parallel to it. Never invent an opposite curb or sidewalk.
  for(let j=0,n=Math.ceil(length/3);j<n;j++){
   const ends=[j/n,(j+1)/n].map(t=>[a[0]+dx*t,a[1]+dy*t]);
   if(c.street.mode==='edge'){
    const ns=ends.map(p=>nearest(p,c.street.centerline));
    if(ns.some(x=>!x.point||x.distance<2||x.distance>48)||Math.hypot(ns[1].point[0]-ns[0].point[0],ns[1].point[1]-ns[0].point[1])<.6)continue;
    const offsets=ends.map((p,k)=>p.map((v,l)=>v+(v-ns[k].point[l])/ns[k].distance*3));
    if(ribbon(ends,ns.map(x=>x.point),road,'mapped-pavement')){counts.street++;counts.pavement++;}
    const rim=ends.map((p,k)=>p.map((v,l)=>v+(offsets[k][l]-v)*.12));
    ribbon(ends,rim,edgeMark,'mapped-street-edge');
    ribbon(rim,offsets,walk,'schematic-edge-band');
   }else if(j%2===0){
    if(ribbon(ends,ends.map(([x,y])=>[x-dy/length,y+dx/length]),road,'mapped-centerline'))counts.street++;
   }
  }
 }
 // Add an unambiguous frontage dot even when the DEM clips the street itself.
 if(!counts.street&&c.street.point){const h=z(c.street.point);if(h!==null){const p=add(new T.SphereGeometry(.75,10,6),road,'frontage-point');p.position.set(...c.street.point,h+.5);counts.street++;}}
 return {group,counts};
}
export function placeStudySun(light,center,span,c,season){
 const sun=seasonalSun(c.sun,season);if(!sun||sun.altitude<=0)return null;
 const [e,n]=direction(sun.gridAzimuth),h=T.MathUtils.degToRad(sun.altitude);
 light.position.copy(center).addScaledVector(new T.Vector3(e*Math.cos(h),Math.sin(h),-n*Math.cos(h)),span);
 return sun;
}
