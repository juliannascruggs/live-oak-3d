import {siteContext,treeDistance,responseFor} from "./lot-context.js";
import {terrainHeight} from './site-terrain.js';
import {foundationStations} from './graded-terrain.js';

import {kinneySplit} from './kinney-split.js';

export const HOUSE_RATE=[300,500];
const families=[
 {kind:'stack',name:'Stack House',note:'A compact two-story home: warm timber above limestone, with a broad shed roof and a sheltered entry.',w:29,d:34,stories:2,roofHeight:22,levels:[[0,0,29,34,0,10],[2,3,25,27,10,10]]},
 {kind:'court',name:'Courtyard L',note:'Low limestone and stucco wings open through tall windows onto a sheltered garden court.',w:43,d:39,stories:1,roofHeight:13.7,levels:[[0,0,43,18,0,10],[0,18,18,21,0,10]]},
 {kind:'porch',name:'Porch House',note:'A standing-seam gable and a deep timber porch give this single-story home a shaded street frontage.',w:32,d:56,stories:1,roofHeight:15,levels:[[0,9,32,47,0,10]]},
];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1];
const cross=(a,b)=>a[0]*b[1]-a[1]*b[0];
const dist=(p,a,b)=>{const v=sub(b,a),t=Math.max(0,Math.min(1,dot(sub(p,a),v)/dot(v,v)));return Math.hypot(p[0]-a[0]-t*v[0],p[1]-a[1]-t*v[1]);};
function inside(p,lot){
 let ok=false;
 for(let i=0,j=lot.length-1;i<lot.length;j=i++){
  const [x,y]=lot[i],[u,v]=lot[j];
  if((y>p[1])!==(v>p[1])&&p[0]<(u-x)*(p[1]-y)/(v-y)+x)ok=!ok;
 }
 return ok;
}
function segmentDist(a,b,c,d){
 const r=sub(b,a),s=sub(d,c),den=cross(r,s);
 if(Math.abs(den)>1e-9){const q=sub(c,a),t=cross(q,s)/den,u=cross(q,r)/den;if(t>=0&&t<=1&&u>=0&&u<=1)return 0;}
 return Math.min(dist(a,c,d),dist(b,c,d),dist(c,a,b),dist(d,a,b));
}
const rect=(w,d)=>[[0,0],[w,0],[w,d],[0,d]];
export function proposeHouses(site){
 const {lot,terrain,address}=site;
 const empty={houses:[],cells:[],estimated:true};
 if(!Array.isArray(lot)||lot.length<3||lot.length>500||!terrain?.vertices?.length)return empty;
 const area2=lot.reduce((s,p,i)=>s+cross(p,lot[(i+1)%lot.length]),0);
 if(!Number.isFinite(area2)||Math.abs(area2)<1)return empty;
 const edges=lot.map((a,i)=>{
  const b=lot[(i+1)%lot.length],v=sub(b,a),len=Math.hypot(...v);
  return {a,b,len,u:v.map(x=>x/len),n:[-v[1]/len*Math.sign(area2),v[0]/len*Math.sign(area2)],y:(a[1]+b[1])/2};
 }).filter(e=>e.len>.001);
 if(edges.length<3)return empty;
 const context=siteContext(site),streetPoint=context.street.point;
 const estimated=!streetPoint;
 const midY=lot.reduce((s,p)=>s+p[1],0)/lot.length;
 const facing=edges.filter(e=>e.len>=10&&e.n[1]>.45&&e.y<=midY);
 const front=(estimated?(facing.length?facing:edges).slice().sort((a,b)=>b.len-a.len||a.y-b.y):edges.filter(e=>e.len>=1).sort((a,b)=>dist(streetPoint,a.a,a.b)-dist(streetPoint,b.a,b.b)))[0];
 if(!front)return empty;
 const depth=Math.max(...lot.map(p=>dot(sub(p,front.a),front.n)));
 for(const e of edges){
  const similar=dot(e.n,front.n),along=dot(sub(e.a,front.a),front.n);
  e.setback=e===front||(similar>.85&&Math.abs(along)<6)?25:similar<-.7&&along>depth*.55?10:5;
 }
 const u=[front.n[1],-front.n[0]],n=front.n;
 const ax=lot.map(p=>dot(p,u)),ay=lot.map(p=>dot(p,n));
 const bounds=[Math.min(...ax),Math.max(...ax),Math.min(...ay),Math.max(...ay)];
 const span=Math.max(bounds[1]-bounds[0],bounds[3]-bounds[2]);
 if(!Number.isFinite(span)||span>2000)return empty;
 const world=(x,y)=>[u[0]*x+n[0]*y,u[1]*x+n[1]*y];
 const fits=poly=>poly.every(p=>inside(p,lot))&&edges.every(e=>poly.every((a,i)=>segmentDist(a,poly[(i+1)%poly.length],e.a,e.b)>=e.setback+.4));
 const [xmin,xmax,ymin,ymax]=bounds,step=Math.max(2,span/44),cells=[];
 for(let x=xmin;x+step<=xmax;x+=step)for(let y=ymin;y+step<=ymax;y+=step){
  const ring=rect(step,step).map(([a,b])=>world(x+a,y+b));
  if(fits(ring))cells.push(ring);
 }
 const houses=[];
 for(const def of families){
  let found;
  for(const [sx,sy] of [[1,1],[.9,.9],[.8,.8],[.7,.7],[.62,.62],[.8,.5],[.7,.43],[.62,.38],[.58,.33],[.54,.29]]){
   const w=def.w*sx,d=def.d*sy;
   const shape=def.kind==='court'?[[0,0],[w,0],[w,18*sy],[18*sx,18*sy],[18*sx,d],[0,d]]:rect(w,d);
   const area=def.kind==='court'?sx*sy*(43*18+18*21):w*d;
   const coverage=area/(Math.abs(area2)/2);if(coverage>.4)continue;
   let score=Infinity;
   for(let x=xmin;x+w<=xmax;x+=step/2)for(let y=ymin;y+d<=ymax;y+=step/2){
    const distance=Math.hypot(x+w/2-(xmin+xmax)/2,y+d/2-(ymin+ymax)/2);
    if(distance>=score)continue;
    const outline=shape.map(([a,b])=>world(x+a,y+b));
    // The roof projects up to one foot beyond each wall. Check the
    // expanded outline too, without charging eaves as conditioned area.
    const e=1;
    const roofOutline=(def.kind==='court'?[[-e,-e],[w+e,-e],[w+e,18*sy+e],[18*sx+e,18*sy+e],[18*sx+e,d+e],[-e,d+e]]:[[-e,-e],[w+e,-e],[w+e,d+e],[-e,d+e]]).map(([a,b])=>world(x+a,y+b));
    if(!fits(outline)||!fits(roofOutline)||treeDistance(roofOutline,context.trees)<6)continue;
    let grade;try{grade=foundationStations(terrain,outline,terrainHeight);}catch{continue;}
    const top=Math.max(...grade.map(p=>p[2])),bottom=Math.min(...grade.map(p=>p[2]));
    const base=top+.12,height=base-bottom+def.roofHeight;
    if(height>32)continue;
    const sqft=Math.round(def.levels.reduce((sum,[,,a,b])=>sum+a*b,0)*sx*sy);
    const range=[Math.floor(sqft*HOUSE_RATE[0]/5000)*5000,Math.ceil(sqft*HOUSE_RATE[1]/5000)*5000];
    found={...def,sx,sy,base,grade,height,outline,u,n,origin:world(x,y),range,sqft,footprint:Math.round(area),coverage};score=distance;
   }
   if(found)break;
  }
  if(found)houses.push(found);
 }
 let split=null;
 if(!estimated){try{split=kinneySplit({site:{lot,terrain,streetPoint,address},front,u,n,world,fits,inside,area:Math.abs(area2)/2});}catch{/* Keep ordinary concepts if pilot data is incomplete. */}}
 if(split&&treeDistance(split.outline,context.trees)<8)split=null;
 const options=split?[split,...houses.filter(h=>h.kind!=='porch').reverse()]:context.trees.length||context.street.paths.length?houses:houses.length===3?houses:[];
 return {houses:options.map(h=>({...h,response:responseFor(h,context)})),cells,estimated};
}
