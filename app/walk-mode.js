import * as T from 'three';
import {polygonContains} from './design-surfaces.js';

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
  const circulation=rooms.filter(r=>!/bed|bath|closet|laundry|stair|powder|garage|utility/i.test(r.name));
  for(const {x,z,nx,nz} of entries){
   for(const d of [4,3,5,2,6,1,8]){
    const a=x+nx*d,b=z+nz*d;
    if(good(a,b)&&(!rooms.length||circulation.some(r=>polygonContains(r.poly,a,b))))return [a,datum,b,Math.atan2(-nx,-nz)];
   }
  }
  const box=poly=>[Math.min(...poly.map(p=>p[0])),Math.min(...poly.map(p=>p[1])),Math.max(...poly.map(p=>p[0])),Math.max(...poly.map(p=>p[1]))];
  const area=p=>Math.abs(p.reduce((s,[x,z],i)=>{const [a,b]=p[(i+1)%p.length];return s+x*b-z*a;},0));
  const ordered=[...circulation].sort((a,b)=>area(b.poly)-area(a.poly));
  for(const {poly} of ordered){
   const [a,b,c,d]=box(poly),mx=(a+c)/2,mz=(b+d)/2;
   if(good(mx,mz)&&polygonContains(poly,mx,mz))return [mx,datum,mz,0];
   for(let r=.5;r<Math.max(c-a,d-b);r+=.5)for(let x=Math.max(a,mx-r);x<=Math.min(c,mx+r);x+=.5)for(const z of [mz-r,mz+r]){
    if(polygonContains(poly,x,z)&&good(x,z))return [x,datum,z,0];
   }
  }
  return null;
 }
 // Face the most open direction from a start point (prefer the entry heading on ties)
 // so the first W press walks into the house instead of into a wall.
 function clear(x,z,y,a){let d=0;for(;d<30;d+=.25){const X=x-Math.sin(a)*d,Z=z-Math.cos(a)*d;if(support(X,Z,y)===undefined||blocks(X,Z,y).length)break;}return d;}
 function openHeading(s){if(!s)return s;const [x,y,z,a0]=s;let best=a0,bd=clear(x,z,y,a0);
  for(let i=0;i<24;i++){const a=a0+i*Math.PI/12,d=clear(x,z,y,a);if(d>bd+1.5){bd=d;best=a;}}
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
 return {spawn:()=>openHeading(spawn()),advance,clear};
}
