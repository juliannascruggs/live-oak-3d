import {siteContext,treeDistance,responseFor} from "./lot-context.js";
import {terrainHeight} from './site-terrain.js';
import {foundationStations} from './graded-terrain.js';

import {siteLed} from './site-led.js';

function finishConcept(h,{terrain,fits,lot,context}){
 const response=responseFor(h,context);
 const design=siteLed(h,{terrain,fits,inside:ring=>ring.every(p=>inside(p,lot))&&ring.every((p,i)=>lot.every((a,j)=>segmentDist(p,ring[(i+1)%ring.length],a,lot[(j+1)%lot.length])>.25)),clear:(ring,r)=>treeDistance(ring,context.trees)>=r,response});
 return {...h,...houseCost(h),response,...design};
}

import {houseCost} from './house-comparison.js';
const families=[
 {kind:'stack',name:'Stack House',note:'A single rising roof crowns a tall glazed bay. A limestone wall leads to the recessed door under the upper story.',w:34,d:47,stories:2,roofHeight:22,levels:[[0,0,34,47,0,10],[2,1,31,43,10,9.15]]},
 {kind:'court',name:'Courtyard L',note:'A limestone bar screens the street. Its roof rises toward the garden, where tall glazing opens onto a shaded outdoor room.',w:43,d:39,stories:1,roofHeight:14,levels:[[0,0,43,18,0,10],[0,18,18,21,0,10]]},
 {kind:'porch',name:'Porch House',note:'An off-center ridge shelters a deep porch. Plaster walls frame a quiet timber entry beneath the long side of the roof.',w:32,d:56,stories:1,roofHeight:15,levels:[[0,9,32,47,0,10]]},
];
const hill={kind:'hill',name:'Hill Country Modern',note:'A low limestone pavilion and a set-back cedar wing frame a planted arrival court beneath a thin roof.',w:42,d:43,stories:1,roofHeight:12.8,levels:[]};
function hillPlan(w,d){return {courtX:w*.41,courtWidth:w*.33,courtDepth:Math.min(16,d*.37)};}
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
function placement(site){
 const {lot,terrain,address}=site;
 const empty=null;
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
 return {terrain,lot,address,front,u,n,world,fits,context,estimated,bounds,span,area2};
}
export function proposeHouses(site){
 const layout=placement(site);
 if(!layout)return {houses:[],cells:[],estimated:true};
 const {terrain,lot,u,n,world,fits,context,estimated,bounds,span,area2}=layout;
 const [xmin,xmax,ymin,ymax]=bounds,step=Math.max(2,span/44),cells=[];
 for(let x=xmin;x+step<=xmax;x+=step)for(let y=ymin;y+step<=ymax;y+=step){
  const ring=rect(step,step).map(([a,b])=>world(x+a,y+b));
  if(fits(ring))cells.push(ring);
 }
 const houses=[];
 for(const def of [...families,hill]){
  let found;
  for(const [sx,sy] of [[1,1],[.9,.9],[.8,.8],[.7,.7],[.62,.62],[.8,.5],[.7,.43],[.62,.38],[.58,.33],[.54,.29]]){
   const w=def.w*sx,d=def.d*sy;
   const shape=def.kind==='court'?[[0,0],[w,0],[w,18*sy],[18*sx,18*sy],[18*sx,d],[0,d]]:rect(w,d);
   if(w<17||d<16)continue; // Keep a credible door, landing, and habitable window bays.
   const recess=Math.min(w*.40,def.kind==='stack'?10:8.6),entryDepth=def.kind==='stack'?5.75:4.65;
   const courtShade=def.kind==='court'?Math.min(5,18*sy*.28):0;
   const plan=def.kind==='hill'?hillPlan(w,d):null;
   if(plan&&(plan.courtWidth<9||plan.courtDepth<9))continue;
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
    const sqft=Math.round(def.levels.reduce((sum,[,,a,b])=>sum+a*b,0)*sx*sy-(def.kind==='porch'?0:recess*entryDepth)-(w-18*sx)*courtShade);
    found={...def,...plan,sx,sy,recess,entryDepth,courtShade,base,grade,height,outline,u,n,origin:world(x,y),sqft:plan?Math.round(area-plan.courtWidth*plan.courtDepth-(w-plan.courtX-plan.courtWidth)*plan.courtDepth*.33):sqft,footprint:Math.round(area),coverage};score=distance;
   }
   if(found)break;
  }
  if(found)houses.push(found);
 }
 const candidate=houses.find(h=>h.kind==='hill');
 const standard=houses.filter(h=>h.kind!=='hill');
 const options=candidate&&!estimated?[candidate,...standard.filter(h=>h.kind!=='porch').reverse()]:context.trees.length||context.street.paths.length||standard.length===3?standard:[];
 return {houses:options.map(h=>finishConcept(h,layout)),cells,estimated};
}

// Bounded local commands. Never interpret an unmatched fragment as permission to edit.
export function refineHouse(site,h,text,point){
 const say=String(text).trim().toLowerCase().replace(/[.!?]+$/,'');
 const no=error=>({error});
 const help='I can change the roof, number of stories, width, entry, porch, garage, or house position. Try one change at a time.';
 const layout=placement(site);if(!layout||!h)return no('Choose a proposed house first.');
 const {fits,terrain,context,area2}=layout;
 let next={...h},label,match,move=false,resize=false;
 if(/^(?:(?:make (?:this|it|the roof)|give (?:it|this house)) (?:a )?(?:flat(?: roof)?|flat-roofed)|(?:use|add) a flat roof|flat roof)$/.test(say)){
  next.flatRoof=true;label='Flat roof';
 }else if((match=say.match(/^(?:make (?:it|this|the house) |(?:use|switch to) )?(one|two|1|2)[ -]stor(?:y|ies)$/))){
  if(h.kind==='hill')return no('This courtyard study is designed as a single story.');
  if(h.kind==='kinney-split')return no('Try changing stories on Stack House or Courtyard L. This split-level study has fixed floor levels.');
  next.stories=/two|2/.test(match[1])?2:1;label=next.stories===2?'Two stories':'One story';
 }else if((match=say.match(/^(?:move|pull|shift)(?: (?:the house|house|it|this))? (back|forward|left|right) (\d+(?:\.\d+)?) (?:ft|foot|feet)$/))){
  const [,dir,num]=match;const axis=/back|forward/.test(dir)?h.n:h.u;
  if(+num<=0||+num>100)return no('Use a distance between 0 and 100 feet.');
  next.origin=h.origin.map((v,i)=>v+axis[i]*+num*(/back|right/.test(dir)?1:-1));move=true;label=`Move ${num} ft ${dir}`;
 }else if(/^(?:move|place|put) (?:the house|it|this) here$/.test(say)){
  if(!point)return no('Tap the spot on the lot first, then try “move the house here.”');
  next.origin=point.map((v,i)=>v-h.u[i]*h.w*h.sx/2-h.n[i]*h.d*h.sy/2);move=true;label='Move to selected spot';
 }else if((match=say.match(/^(?:make (?:it|this|the house) )?(\d+(?:\.\d+)?) (?:ft|foot|feet) (wider|narrower)$/))){
  const width=h.w*h.sx+Number(match[1])*(match[2]==='wider'?1:-1);
  if(width<17||width>65||+match[1]<=0)return no('Keep the concept between 17 and 65 feet wide.');
  next.sx=width/h.w;resize=true;label=`House ${match[1]} ft ${match[2]}`;
 }else if((match=say.match(/^move (?:the )?(?:front )?(?:entry|door) (?:to the )?(left|right)$/))){
  if(h.kind==='kinney-split')return no('The entry is tied to the split-level walk. Try changing the entry on Stack House, Courtyard L, or Porch House.');
  next.entryShift=match[1]==='left'?-1:1;label=`Entry to the ${match[1]}`;
 }else if(/^(?:make (?:the )?porch (?:bigger|deeper)|bigger porch|deepen (?:the )?porch)$/.test(say)){
  if(h.kind!=='porch')return no('Choose Porch House to make its covered porch deeper.');
  next.porchDepth=Math.min(h.d*h.sy*.45,(h.porchDepth??9*h.sy)+3);label='Deeper covered porch';
 }else if(/^(?:add (?:a )?(?:one-car )?garage|remove (?:the )?garage)$/.test(say)){
  next.garage=say.startsWith('add');label=next.garage?'Add a one-car garage':'Remove the garage';
  }else if(/^(?:deeper overhang|(?:make )?(?:the )?overhang deeper)$/.test(say)){
  if(!h.shadeCanopy)return no('There is no sun-facing overhang to deepen on this concept.');
  next.overhangDepth=Math.min(7,h.shadeCanopy.depth+1.5);label='Deeper overhang';
 }else if(h.kind==='hill'&&/^remove (?:the )?(?:court|courtyard) planting$/.test(say)){
  next.courtPlantingOff=true;label='Remove the court planting';
 }else if(/^remove (?:the )?terrace$/.test(say)){
  if(!h.terrace?.length)return no('This concept has no terrace to remove.');
  next.terraceOff=true;label='Remove the terrace';
 }else return no(help);
 if(h.kind==='kinney-split'&&(move||resize))return no('This split-level study is fitted to this slope. Choose Stack House or Courtyard L to move or resize a house.');
 if(JSON.stringify(next)===JSON.stringify(h))return no('This concept already has that change.');
 const W=next.w*next.sx,D=next.d*next.sy,world=([x,y])=>next.origin.map((v,i)=>v+x*h.u[i]+y*h.n[i]);
 if(h.kind!=='kinney-split'){
  const court=h.kind==='court', L=18*next.sx,B=18*next.sy,e=1;
  next.outline=(court?[[0,0],[W,0],[W,B],[L,B],[L,D],[0,D]]:rect(W,D)).map(world);
  next.roofOutline=(court?[[-e,-e],[W+e,-e],[W+e,B+e],[L+e,B+e],[L+e,D+e],[-e,D+e]]:[[-e,-e],[W+e,-e],[W+e,D+e],[-e,D+e]]).map(world);
  if(!fits(next.roofOutline)||treeDistance(next.roofOutline,context.trees)<6)return no('That placement crosses the estimated setback or mapped tree clearance. Try a smaller move or size.');
  try{next.grade=foundationStations(terrain,next.outline,terrainHeight);}catch{return no('There is not enough measured ground at that spot.');}
  next.base=Math.max(...next.grade.map(p=>p[2]))+.12;
  const upper=h.kind==='stack'?31*43*next.sx*next.sy:(W-5)*(Math.min(D,court?B:D)-4);
  const footprint=court?W*B+L*(D-B):W*D;
  next.recess=Math.min(W*.4,h.kind==='stack'?10:8.6);
  const porch=h.kind==='porch'?(next.porchDepth??9*next.sy):0;
  if(h.kind==='hill'){
   Object.assign(next,hillPlan(W,D));
   if(next.courtWidth<9||next.courtDepth<9)return no('Keep at least 9 feet clear across the arrival court.');
   next.sqft=Math.round(footprint-next.courtWidth*next.courtDepth-(W-next.courtX-next.courtWidth)*next.courtDepth*.33);
  }else next.sqft=Math.round(footprint-(porch?W*porch:next.recess*next.entryDepth)-(W-L)*next.courtShade+(next.stories===2?upper:0));
  next.footprint=Math.round(footprint);next.coverage=footprint/(Math.abs(area2)/2);
  const roof=h.kind==='hill'?(next.flatRoof?12.21:12.55):next.flatRoof?(next.stories===2?19.65:10.3):h.kind==='stack'?(next.stories===1?10.24:22):(next.roofHeight+(next.stories===2?6:0));
  next.height=next.base-Math.min(...next.grade.map(p=>p[2]))+roof;
 }else{
  next.footprint=h.footprint;next.coverage=next.footprint/(Math.abs(area2)/2);
 }
 if(h.kind==='kinney-split'&&next.flatRoof){
  next.height=h.rear.floor+h.wallHeight+.3-Math.min(...h.grade.map(p=>p[2]));
 }
 if(next.garage){
  const x=W+1, outer=[[-1,-1],[13,-1],[13,23],[-1,23]].map(([a,b])=>world([x+a,b]));
  if(!fits(outer)||treeDistance(outer,context.trees)<6)return no('A one-car garage does not fit here under the estimated setbacks and mapped tree clearance.');
  let grade;try{grade=foundationStations(terrain,rect(12,22).map(([a,b])=>world([x+a,b])),terrainHeight);}catch{return no('There is not enough measured ground for a garage there.');}
  const zs=grade.map(p=>p[2]);if(Math.max(...zs)-Math.min(...zs)>3)return no('This spot is too steep for the garage concept.');
  next.garageGrade=grade;next.garageBase=Math.max(...zs)+.12;next.footprint+=264;next.coverage=next.footprint/(Math.abs(area2)/2);
 }else{delete next.garageBase;delete next.garageGrade;}
 if(next.coverage>.4||next.height>32)return no('That change exceeds the concept’s 40% lot coverage or 32 ft height assumption.');
 const house=finishConcept(next,layout);
 if(label==='Deeper overhang'&&!(house.shadeCanopy?.depth>h.shadeCanopy.depth))return no('A deeper overhang does not fit within the estimated setbacks and mapped tree clearance.');
 return {label,house};
}
