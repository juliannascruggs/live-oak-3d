import {terrainHeight} from './site-terrain.js';
import {foundationStations} from './graded-terrain.js';

// Architecture in local feet; test the full roof plan and the public-GIS
// parcel separately. Ground stations follow the original triangle surface.
export function siteLed(h,{terrain,fits,inside,clear,response}){
 const W=h.w*h.sx,D=h.d*h.sy, split=h.kind==='kinney-split',court=h.kind==='court',porch=h.kind==='porch';
 const world=(x,y)=>h.origin.map((v,i)=>v+x*h.u[i]+y*h.n[i]);
 const local=([x,y,z])=>{const e=x-h.origin[0],n=y-h.origin[1];return [e*h.u[0]+n*h.u[1],e*h.n[0]+n*h.n[1],z-h.base];};
 const ring=(x,y,w,d)=>[[x,y],[x+w,y],[x+w,y+d],[x,y+d]].map(p=>world(...p));
 const stations=(outline)=>{try{const s=foundationStations(terrain,outline,terrainHeight);return s.every(p=>Number.isFinite(p[2]))?s.map(local):null;}catch{return null;}};
 const top=(x,y,w,d)=>{
  const s=stations(ring(x,y,w,d));if(!s)return Infinity;
  // An interior point can be the high point even if all four edges are low.
  let z=Math.max(...s.map(p=>p[2]));
  for(const p of terrain.vertices){const [a,b,c]=local(p);if(a>x&&a<x+w&&b>y&&b<y+d){if(!Number.isFinite(c))return Infinity;z=Math.max(z,c);}}
  return z;
 };
 const L=18*h.sx,B=18*h.sy;
 const door=h.kind==='hill'?h.courtX+h.courtWidth*(h.entryShift===-1?.30:h.entryShift===1?.70:.47):split?h.door.x:porch?W*(h.entryShift===-1?.47:h.entryShift===1?.70:.62):h.recess*(h.entryShift===-1?.40:h.entryShift===1?.66:.53);
 const front=split?h.landing.start:0;
 // A low terrace is an outdoor level, never conditioned floor area. Split's
 // approach is protected, so its seat terrace sits BESIDE, not on, the walk.
 let beds=[];
 if(court){
  const back=B-h.courtShade;
  const run=D-back-.55;
  if(run>=9){const x=L+.34,w=W-L-.95;const y=back+.15;
   beds=[[x,y,w,6.3,.145],[x,y+6.3,w,run-6.3,Math.max(-.95,top(x,y+6.3,w,run-6.3)+.12)]];
  }
 }else if(split){
  const side=door-h.width/2-.55;
  beds=[[side-8,front-6,8,6,Math.max(-1.45,top(side-8,front-6,8,6)+.14)]];
 }else{
  const w=h.kind==='hill'?Math.min(12,h.courtX-.45):Math.min(12,W-door+2.4),x=h.kind==='hill'?.2:Math.max(0,door-2.4);
  const rise=top(x,-6,w,6);
  beds=[[x,-6,w,6,Math.max(-1.75,rise+.14)]];
 }
 const terrace=h.terraceOff?[]:beds.flatMap(([x,y,w,d,z])=>{
  if(w<4||d<2.6||!Number.isFinite(z))return [];
  const outline=ring(x,y,w,d), grade=stations(outline);
  const low=top(x,y,w,d);
  if(!grade||z<low+.035||z>Math.min(...grade.map(p=>p[2]))+2.8||!inside(outline)||!clear(outline,4))return [];
  return [{x,y,w,d,z,grade}];
 });
 // W/S is resolved by the existing modeled afternoon sun in the lot frame.
 // No sun metadata => no claim about a weather-facing add-on. The fixed entry
 // roofs and court soffit still provide shelter.
 let shadeCanopy=null;
 const face=response.shade;
 if(face){
  const y0=split?h.rear.a:0, back=court?B-h.courtShade:D;
  const profiles={back:[court?L+.45:W*.14,back,court?W-L-.95:W*.72,1],front:[W*.49,0,W*.45,-1],right:[Math.max(y0+1,porch?h.porchDepth??9*h.sy:1),W,Math.min((court?back:D)-y0-2,20),1],left:[Math.max(y0+1,porch?h.porchDepth??9*h.sy:1),0,Math.min(D-y0-2,20),-1]};
  // Avoid claiming shade on the already-recessed front of a porch or the
  // split's short gable where the arrival canopy is the actual shelter.
  if(!(face==='front'&&(split||porch))){
   const [a,b,length,sign]=profiles[face], side=face==='left'||face==='right';
   const requested=h.overhangDepth??(court&&face==='back'?h.courtShade+.55:3.5);
   for(let depth=requested;length>=6&&depth>=2.5;depth-=.5){
    const x=side?Math.min(b,b+sign*depth):a, y=side?a:Math.min(b,b+sign*depth);
    const w=side?depth:length,d=side?length:depth;
    const outline=ring(x,y,w,d);
    if(fits(outline)&&clear(outline,6)){
     shadeCanopy={x,y,w,d,depth,face,z:split?h.rear.floor-h.base+8.15:8.85};break;
    }
   }
  }
 }
 return {terrace,shadeCanopy};
}
