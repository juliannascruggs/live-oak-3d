import * as T from 'three';
import plan from '../plan-data.js';
// Probe the real geometry, not the terrain helper used to build it.
export function check(root){
 root.updateMatrixWorld(true);
 const terrain=root.getObjectByName('Orange decomposed granite');
 const structure=root.getObjectByName('Ground floor').getObjectByName('Floor structure');
 const slab=root.getObjectByName('Carport slab');
 const ray=new T.Raycaster(), down=new T.Vector3(0,-1,0), up=down.clone().negate();
 const cast=(mesh,x,y,z,dir)=>{ray.set(new T.Vector3(x,y,z),dir);return ray.intersectObject(mesh,true)[0]?.point.y;};
 const outline=plan.floors[0].outline, facades=[];
 for(let i=0;i<outline.length;i++){
  const [x,z]=outline[i],[X,Z]=outline[(i+1)%outline.length], l=Math.hypot(X-x,Z-z), n=Math.max(2,Math.ceil(l));
  const a=[];
  const baseline=x=>x<=39+5/12?-5.5-Math.max(0,x+7/12)*10/40:-15.5-Math.min(40,x-39-5/12)*14/40;
  for(let k=0;k<n;k++){
   const t=(k+.5)/n, px=x+(X-x)*t,pz=z+(Z-z)*t;
   const grade=cast(terrain,px,5,pz,down);
   // Offset the underside ray 1/10 inch inward to avoid triangle seam ambiguity.
   const bottom=cast(structure,px+(Z-z)/l/120,-20,pz-(X-x)/l/120,up);
   if(grade===undefined||bottom===undefined)continue;
   a.push({x:px,z:pz,gradeIn:grade*12,baseErrorIn:Math.abs(grade*12-baseline(px)),gapIn:Math.max(0,(bottom-grade)*12)});
  }
  facades.push({edge:i+1,expected:n,samples:a});
 }
 const samples=facades.flatMap(f=>f.samples), maxGapIn=Math.max(0,...samples.map(s=>s.gapIn));
 const maxBaseErrorIn=Math.max(0,...samples.map(s=>s.baseErrorIn));
 const slabIn=new T.Box3().setFromObject(slab).max.y*12;
 return {pass:facades.every(f=>f.samples.length===f.expected)&&maxGapIn<=1&&maxBaseErrorIn<=2&&samples.every(s=>s.gradeIn<=.001)&&Math.abs(slabIn+24)<=.01,maxGapIn,maxBaseErrorIn,slabIn,facades};
}
