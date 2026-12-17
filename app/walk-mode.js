import * as T from 'three';
import {polygonContains} from './fixture-placement.js';

export const eyeHeight=5.5;
const radius=.24, stepUp=.8, stepDown=.9;

// A wall piece is an oriented band, not its world-aligned bounding rectangle.
export function obstacle(mesh){
 const pos=mesh.geometry.attributes.position,v=new T.Vector3(),points=[];
 let low=Infinity,high=-Infinity;
 mesh.updateWorldMatrix(true,false);
 for(let i=0;i<pos.count;i++){
  v.fromBufferAttribute(pos,i).applyMatrix4(mesh.matrixWorld);points.push([v.x,v.z]);low=Math.min(low,v.y);high=Math.max(high,v.y);
 }
 const unique=[...new Map(points.map(p=>[p.map(n=>n.toFixed(5)).join(','),p])).values()].sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
 const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 const half=arr=>{const chain=[];for(const p of arr){while(chain.length>1&&cross(chain.at(-2),chain.at(-1),p)<1e-7)chain.pop();chain.push(p);}return chain.slice(0,-1);};
 const hull=[...half(unique),...half(unique.slice().reverse())];
 if(hull.length<3)return null;
 return {low,high,edges:hull.map(([x,z],i)=>{const [X,Z]=hull[(i+1)%hull.length],d=Math.hypot(X-x,Z-z);return [x,z,(Z-z)/d,(x-X)/d];})};
}

export function navigation({supports,solids,rooms,entries,datum}){
 const ray=new T.Raycaster(new T.Vector3(),new T.Vector3(0,-1,0),0,stepUp+stepDown+.004);
 const support=(x,z,y)=>{
  ray.ray.origin.set(x,y+stepUp+.002,z);
  return ray.intersectObjects(supports,false)[0]?.point.y;
 };
 const margin=(b,x,z)=>Math.max(...b.edges.map(([a,c,n,m])=>(x-a)*n+(z-c)*m));
 const blocks=(x,z,y)=>solids.filter(b=>b.low<y+4.9&&b.high>y+.18&&margin(b,x,z)<radius);
 function spawn(){
  const good=(x,z)=>Math.abs((support(x,z,datum)??Infinity)-datum)<.02&&!blocks(x,z,datum).length;
  const privateRoom=/bed|bath|closet|laundry|stair|powder|garage|carport|utility/i;
  const circulation=rooms.filter(r=>!privateRoom.test(r.name==='other'?`${r.labels??''}`:r.name));
  let fallback=null;
  for(const {x,z,nx,nz} of entries){
   for(const d of [3,4,2,5,1,6,8]){
    const a=x+nx*d,b=z+nz*d;
    if(!good(a,b)||rooms.length&&!circulation.some(r=>polygonContains(r.poly,a,b)))continue;
    const heading=Math.atan2(-nx,-nz);
    // A valid foothold alone doesn't make a useful entry. Check the
    // inward half-plane first so we don't start looking out the door.
    const pose=openHeading([a,datum,b,heading],true);
    if(pose[4]>=3.25)return pose;
    if(!fallback||pose[4]>fallback[4])fallback=pose;
   }
  }
  const box=poly=>[Math.min(...poly.map(p=>p[0])),Math.min(...poly.map(p=>p[1])),Math.max(...poly.map(p=>p[0])),Math.max(...poly.map(p=>p[1]))];
  const area=p=>Math.abs(p.reduce((s,[x,z],i)=>{const [a,b]=p[(i+1)%p.length];return s+x*b-z*a;},0));
  const ordered=[...circulation].sort((a,b)=>area(b.poly)-area(a.poly));
  for(const {poly} of ordered){
   const [a,b,c,d]=box(poly),mx=(a+c)/2,mz=(b+d)/2;
   function at(x,z){
    if(!polygonContains(poly,x,z)||!good(x,z))return null;
    const pose=openHeading([x,datum,z,0]);
    if(!fallback||pose[4]>fallback[4])fallback=pose;
    return pose[4]>=3.25?pose:null;
   }
   const middle=at(mx,mz);if(middle)return middle;
   for(let r=.5;r<=Math.max(c-a,d-b);r+=.5)for(let t=-r;t<=r;t+=.5)for(const [x,z] of [[mx+t,mz-r],[mx+t,mz+r],[mx-r,mz+t],[mx+r,mz+t]]){
    if(x<a||x>c||z<b||z>d)continue;
    const pose=at(x,z);if(pose)return pose;
   }
  }
  return fallback;
 }
 // Use the same swept movement as the controller: isolated support samples
 // can miss a thin blocker, a doorway seam, or a change in tread height.
 function clear(x,z,y,a){
  const dx=-Math.sin(a),dz=-Math.cos(a),p=new T.Vector3(x,y,z);
  let d=0;
  for(;d<30;d+=.25){
   advance(p,dx*.25,dz*.25);
   if(Math.hypot(p.x-x-dx*(d+.25),p.z-z-dz*(d+.25))>.05)break;
  }
  return d;
 }
 function openHeading(s,inward=false){const [x,y,z,a0]=s;let best=a0,bd=clear(x,z,y,a0);
  for(let i=inward?-5:1;i<=(inward?5:23);i++){if(!i)continue;const a=a0+i*Math.PI/12,d=clear(x,z,y,a);if(d>bd+.25){bd=d;best=a;}}
  return [x,y,z,best,bd];}
 function advance(p,dx,dz){
  function move(x,z){
   const length=Math.hypot(x-p.x,z-p.z)||1;
   // Adjacent measured treads can have a sub-millimetre seam. Probe just
   // beyond that seam in the direction of travel before stopping.
   const y=support(x,z,p.y)??support(x+.005*(x-p.x)/length,z+.005*(z-p.z)/length,p.y);if(y===undefined)return false;
   // If an edit or a riser leaves us overlapping a blocker, allow only
   // motion that stays level with or reduces that overlap, so we can escape.
   if(blocks(x,z,y).some(b=>!(b.low<p.y+4.9&&b.high>p.y+.18&&margin(b,x,z)>=margin(b,p.x,p.z)-1e-7)))return false;
   p.set(x,y,z);return true;
  }
  const n=Math.max(1,Math.ceil(Math.hypot(dx,dz)/.09));dx/=n;dz/=n;
  for(let i=0;i<n;i++){
   if(move(p.x+dx,p.z+dz))continue;
   // Project the intended step along the contacted wall, including diagonals.
   const b=blocks(p.x+dx,p.z+dz,p.y)[0];
   if(b){const [,,nx,nz]=b.edges.reduce((best,e)=>((p.x-e[0])*e[2]+(p.z-e[1])*e[3]>(p.x-best[0])*best[2]+(p.z-best[1])*best[3]?e:best));
    const inward=dx*nx+dz*nz;
    if(inward<0&&move(p.x+dx-inward*nx,p.z+dz-inward*nz))continue;
   }
   move(p.x+dx,p.z);move(p.x,p.z+dz);
  }
 }
 function drop(x,z,y,heading,settle=.12){
  const ground=support(x,z,y);
  if(ground===undefined||Math.abs(ground-y)>settle||blocks(x,z,ground).length)return null;
  return [x,ground,z,heading];
 }
 return {spawn,advance,clear,drop,openHeading};
}
