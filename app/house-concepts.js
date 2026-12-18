import {proposalPlan,editProposalPlan} from './proposal-plan.js';
import {siteContext,treeDistance,responseFor} from "./lot-context.js";
import {terrainHeight} from './site-terrain.js';
import {foundationStations} from './graded-terrain.js';

import {programArea} from './buyer-program.js';
import {projectBudget,streetReference,arrival} from './project-budget.js';
import {nearest} from './lot-context.js';
import {siteLed} from './site-led.js';
import {interpretPointWords,resizeOpening,featureRing,featureArea} from './point-words.js';

function finishConcept(h,{terrain,fits,lot,context},program){
 const response=responseFor(h,context);
 const design=siteLed(h,{terrain,fits,inside:ring=>ring.every(p=>inside(p,lot))&&ring.every((p,i)=>lot.every((a,j)=>segmentDist(p,ring[(i+1)%ring.length],a,lot[(j+1)%lot.length])>.25)),clear:(ring,r)=>treeDistance(ring,context.trees)>=r,response});
 const plan=proposalPlan(h,program);
 return {...h,sqft:Math.round(plan.gross),plan,rooms:{beds:plan.beds,baths:plan.baths,partial:plan.partial},...houseCost({...h,sqft:Math.round(plan.gross)}),response,...design};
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
function placement(site,rules){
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
  const midpoint=e.a.map((v,i)=>(v+e.b[i])/2);
  const sideStreet=(rules?.streetPaths??[]).some(path=>{
   const crossLot=nearest(midpoint,[path]);
   return crossLot.distance<45&&crossLot.point&&dot(sub(crossLot.point,midpoint),e.n)<-5&&[.2,.8].every(t=>nearest(e.a.map((v,i)=>v+t*(e.b[i]-v)),[path]).distance<48);
  });
  e.setback=e===front||(similar>.85&&Math.abs(along)<6)?(rules?.front??25):sideStreet?rules.street:similar<-.7&&along>depth*.55?(rules?.rear??10):(rules?.side??5);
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
export function proposeHouses(site,{rules,program}={}){
 const layout=placement(site,rules);
 if(!layout)return {houses:[],cells:[],estimated:true};
 const {terrain,lot,u,n,world,fits,context,estimated,bounds,span,area2}=layout;
 const [xmin,xmax,ymin,ymax]=bounds,step=Math.max(2,span/44),cells=[];
 for(let x=xmin;x+step<=xmax;x+=step)for(let y=ymin;y+step<=ymax;y+=step){
  const ring=rect(step,step).map(([a,b])=>world(x+a,y+b));
  if(fits(ring))cells.push(ring);
 }
 const houses=[];
 const sizes=[[1,1],[.9,.9],[.8,.8],[.7,.7],[.62,.62],[.8,.5],[.7,.43],[.62,.38],[.58,.33],[.54,.29]];
 const defs=[...families,hill];
 if(program){
  defs.push({...families[0],name:'Single-level Stack',stories:1,roofHeight:10.24,levels:families[0].levels.slice(0,1)});
  for(const def of [families[1],families[2]])defs.push({...def,name:`Two-story ${def.name}`,stories:2,roofHeight:19.5});
 }
 for(const def of defs){
  let found,best=null;
  for(const [sx,sy] of (program?[[1.3,1.3],[1.15,1.15],[1,1.15],[1.15,1],...sizes,[.85,.72],[.7,.88],[.75,.62],[.65,.76]]:sizes)){
   const w=def.w*sx,d=def.d*sy;
   const shape=def.kind==='court'?[[0,0],[w,0],[w,18*sy],[18*sx,18*sy],[18*sx,d],[0,d]]:rect(w,d);
   if(w<17||d<16||(program&&def.kind==='court'&&18*sy<9))continue; // Keep a credible door, landing, and habitable window bays.
   const recess=Math.min(w*.40,def.kind==='stack'?10:8.6),entryDepth=def.kind==='stack'?5.75:4.65;
   const courtShade=def.kind==='court'?Math.min(5,18*sy*.28):0;
   const plan=def.kind==='hill'?hillPlan(w,d):null;
   if(plan&&(plan.courtWidth<9||plan.courtDepth<9))continue;
   const area=def.kind==='court'?sx*sy*(43*18+18*21):w*d;
   const coverage=area/(Math.abs(area2)/2);if(coverage>(rules?.coverage??.4))continue;
   found=null;let score=Infinity;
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
    if(height+.15>(rules?.height??32))continue;
    const upper=def.stories===2&&def.kind!=='stack'?(w-5)*(Math.min(d,def.kind==='court'?18*sy:d)-4):0;
    const sqft=Math.round(def.levels.reduce((sum,[,,a,b])=>sum+a*b,0)*sx*sy-(def.kind==='porch'?0:recess*entryDepth)-(w-18*sx)*courtShade+upper);
    const raw={...def,...plan,sx,sy,recess,entryDepth,courtShade,base,grade,height,outline,roofOutline,u,n,origin:world(x,y),sqft:plan?Math.round(area-plan.courtWidth*plan.courtDepth-(w-plan.courtX-plan.courtWidth)*plan.courtDepth*.33):sqft,footprint:Math.round(area),coverage,...(program?{finish:program.finish}:{})};
    if(rules&&!screenSite(site,raw,rules))continue;
    found=raw;score=distance;
   }
   if(!found)continue;
   if(!program)break;
   let h=finishConcept(found,layout,program);
   if(rules&&program.garage){const trial=refineHouse(site,h,'add a garage',null,{rules,program});if(trial.house)h=trial.house;}
   if(rules){
    let metrics=screenSite(site,h,rules);
    if(!metrics){h={...h,shadeCanopy:null,terrace:[]};metrics=screenSite(site,h,rules);}
    if(!metrics)continue;
    h.metrics=metrics;
   }

   const total=projectBudget(site,h,{program}).total;
   const delta=program.cap!==null&&program.land!==null?Math.max(0,total.likely-program.cap):0;
   const styleFit=program.style==='any'||program.style===def.kind||program.style==='modern'&&['stack','hill'].includes(def.kind);
   const fit=Math.abs(h.sqft-programArea(program))*1.45+delta/540
      +(program.stories&&h.stories!==program.stories?620:0)+(program.garage&&!h.garage?700:0)+(styleFit?0:240)
      +(program.beds-h.rooms.beds)*550+(program.baths-h.rooms.baths)*270;
   if(!best||fit<best.fit)best={h,fit};
  }
  if(program){if(best)houses.push(best);}else if(found)houses.push(found);
 }
 if(program)return {houses:houses.sort((a,b)=>a.fit-b.fit).slice(0,3).map(o=>o.h),cells,estimated};
 const candidate=houses.find(h=>h.kind==='hill');
 const standard=houses.filter(h=>h.kind!=='hill');
 const options=candidate&&!estimated?[candidate,...standard.filter(h=>h.kind!=='porch').reverse()]:context.trees.length||context.street.paths.length||standard.length===3?standard:[];
 return {houses:options.map(h=>finishConcept(h,layout)),cells,estimated};
}

// Bounded local commands. Never interpret an unmatched fragment as permission to edit.
// Conservative early screen: include the entire roof projection, access paving and terraces;
// count the full first-floor mass, upper floor and garage without FAR exemptions.
function ringArea(r){return Math.abs(r.reduce((s,p,i)=>s+cross(p,r[(i+1)%r.length]),0))/2;}
function screenSite(site,h,r){
 const area=site.lot_area_sqft;
 const roof=ringArea(h.roofOutline??h.outline)+(h.garage?14*24:0)+(h.shadeCanopy?h.shadeCanopy.w*h.shadeCanopy.d:0);
 const street=streetReference(site),reach=street?nearest(arrival(h).point,street.paths).distance:null;
 if(!Number.isFinite(reach))return null;
 const paving=(h.features??[]).reduce((sum,f)=>sum+featureArea(f),0)+12*reach+(h.terrace??[]).reduce((s,t)=>s+t.w*t.d,0);
 const W=h.w*h.sx,D=h.d*h.sy;
 const upper=h.stories===2?(h.kind==='stack'?31*43*h.sx*h.sy:(W-5)*(Math.min(D,h.kind==='court'?18*h.sy:D)-4)):0;
 const gross=ringArea(h.outline)+upper+(h.garage?264:0);
 if(h.height+.15>r.height||roof>area*r.coverage||(roof+paving)>area*r.impervious||(r.gross!==null&&gross>r.gross))return null;
 return {roof,impervious:roof+paving,gross};
}
function featureFit(h,f,layout,site){
 const {fits,terrain,context}=layout, ring=featureRing(h,f);
 if(!fits(ring))return 'That footprint crosses the estimated setback or lot boundary. Try a smaller size or another spot.';
 if(treeDistance(ring,context.trees)<6)return 'That spot is too close to a mapped tree.';
 const world=([x,y])=>h.origin.map((v,i)=>v+x*h.u[i]+y*h.n[i]);
 const localRing=({x,y,w,d})=>rect(w,d).map(([a,b])=>world([x+a,y+b]));
 const blocked=[h.roofOutline??h.outline,...(h.terrace??[]).map(localRing),...(h.shadeCanopy?[localRing(h.shadeCanopy)]:[]),...(h.garage?[localRing({x:h.w*h.sx,y:-1,w:14,d:24})]:[]),...(h.features??[]).filter(o=>o.id!==f.id).map(o=>featureRing(h,o))];
 const overlaps=(a,b)=>a.some(p=>inside(p,b))||b.some(p=>inside(p,a))||a.some((p,i)=>b.some((q,j)=>segmentDist(p,a[(i+1)%a.length],q,b[(j+1)%b.length])<.5));
 if(blocked.some(b=>overlaps(ring,b)))return 'That footprint would overlap the house, terrace, garage, canopy or another outdoor feature.';
 // Reserve the conceptual driveway corridor to the mapped street.
 const entry=arrival(h).point, street=streetReference(site), end=street&&nearest(entry,street.paths).point;
 if(end&&ring.some((p,i)=>segmentDist(p,ring[(i+1)%ring.length],entry,end)<6)||end&&inside(end,ring))return 'That spot overlaps the estimated arrival or driveway.';
 let stations;try{stations=foundationStations(terrain,ring,terrainHeight);}catch{return 'Not enough measured ground for this footprint.';}
 const xs=ring.map(p=>p[0]),ys=ring.map(p=>p[1]),loX=Math.min(...xs),hiX=Math.max(...xs),loY=Math.min(...ys),hiY=Math.max(...ys);
 const zs=[...stations.map(p=>p[2]),...terrain.vertices.filter(p=>p[0]>=loX&&p[0]<=hiX&&p[1]>=loY&&p[1]<=hiY&&inside(p,ring)).map(p=>p[2])];
 if(!zs.every(Number.isFinite))return 'Not enough measured ground for this footprint.';
 const top=Math.max(...zs),low=Math.min(...zs);
 if(top-low>1.5)return 'That spot is too steep for this level outdoor feature. Try a flatter spot.';
 return {top:top+.18};
}
export const nearbyPoolRadius=25;
const poolOffsets=Array.from({length:625},(_,i)=>[(i%25-12)*2,(Math.floor(i/25)-12)*2]).map(([x,y])=>({x,y,distance:Math.hypot(x,y)})).filter(o=>o.distance<=nearbyPoolRadius).sort((a,b)=>a.distance-b.distance);
function poolPlacement(site,h,layout,feature,rules,fixedSize,exactOnly=false){
 const [x,y]=feature.point, [ux,uy]=h.u,[nx,ny]=h.n;
 const check=f=>{
  const fit=featureFit(h,f,layout,site);if(typeof fit==='string')return {error:fit};
  const house={...h,features:[...(h.features??[]),{...f,...fit}]};
  if(rules){const metrics=screenSite(site,house,rules);if(!metrics)return {error:'That change exceeds the lot’s early impervious cover or building limits.'};house.metrics=metrics;}
  return {house};
 };
 const exact=check(feature);if(exact.house)return exact;
 const sizes=[[feature.width,feature.depth],...fixedSize?[]:[[11,22],[10,20],[8,14]]];
 // Prefer a near fit while keeping the requested size when placements are close.
 const candidates=sizes.flatMap(([width,depth],i)=>(exactOnly?[{x:0,y:0,distance:0}]:poolOffsets).map(o=>({width,depth,o,rank:o.distance===0?i-10:o.distance+i*3}))).sort((a,b)=>a.rank-b.rank);
 for(const {width,depth,o} of candidates)for(const turned of [false,true]){
  if(!turned&&!o.distance&&width===feature.width&&depth===feature.depth)continue;
  const f={...feature,width,depth,point:[x+ux*o.x+nx*o.y,y+uy*o.x+ny*o.y],...(turned?{turned}: {})};
  const result=check(f);if(result.house)return {...result,adjustment:{distance:o.distance,turned,resized:width!==feature.width||depth!==feature.depth,point:f.point}};
 }
 if(exactOnly)return exact;
 const [a,b,c,d]=layout.bounds,step=Math.max(4,layout.span/28),centers=[];
 for(let u=a+step/2;u<b;u+=step)for(let n=c+step/2;n<d;n+=step){const p=layout.world(u,n),distance=Math.hypot(p[0]-x,p[1]-y);if(distance>nearbyPoolRadius)centers.push({point:p,distance});}
 centers.sort((a,b)=>a.distance-b.distance);
 const alternatives=[];
 for(const {point} of centers){
  if(alternatives.some(f=>Math.hypot(f.point[0]-point[0],f.point[1]-point[1])<12))continue;
  let found;
  for(const [width,depth] of sizes){for(const turned of [false,true]){const f={...feature,width,depth,point,...(turned?{turned}: {})};const result=check(f);if(result.house){found={...f,...result};break;}}if(found)break;}
  if(found)alternatives.push(found);if(alternatives.length===2)break;
 }
 return {...exact,alternatives};
}
// A cue is a suggestion, not a fit guarantee for an arbitrary user tap.
export function poolTapCheck(site,h,rules){
 const layout=placement(site,rules);
 return point=>{
  if(!layout)return null;
  const feature={id:'cue:pool',feature:'pool',width:12,depth:24,point};
  const result=poolPlacement(site,h,layout,feature,rules,false,true);
  return result.house?.features.at(-1)??null;
 };
}
export function refineHouse(site,h,text,point,{rules,program,target}={}){
 const say=String(text).trim().toLowerCase().replace(/[.!?]+$/,'');
 const no=error=>({error});
 const help='I can change the roof, stories, width, entry, porch, garage or house position. Tap a lot spot for a pool, patio or deck, or tap a window to enlarge it. Try one change at a time.';
 const layout=placement(site,rules);if(!layout||!h)return no('Choose a proposed house first.');
 const {fits,terrain,context,area2}=layout;
 if(target?.kind==='room')return editProposalPlan(h,text,target,program);
 const parsed=interpretPointWords(say,target??(point?{kind:'lot',point}:null));
 if(parsed?.error)return no(parsed.error);
 if(parsed?.op){
  const op=parsed.op;let house={...h},label,adjustment;
  if(op.type==='add_feature'){
   const existing=h.features??[],id=`feature:${Math.max(0,...existing.map(f=>Number(f.id.split(':').at(-1))||0))+1}`;
   const feature={id,feature:op.feature,width:op.width,depth:op.depth,point:op.point};
   if(op.feature==='pool'){
    const result=poolPlacement(site,h,layout,feature,rules,parsed.fixedSize);
    const poolLabel=f=>`${f.width} × ${f.depth} ft pool`;
    const fitNote='Concept fit checked; survey, utilities and permits still needed.';
    if(!result.house)return {...result,alternatives:result.alternatives.map(({house,width,depth,point,turned})=>({house,label:poolLabel({width,depth}),op,fitNote,point,turned}))};
    ({house,adjustment}=result);label=poolLabel(house.features.at(-1));
   }else{
    const fit=featureFit(h,feature,layout,site);if(typeof fit==='string')return no(fit);
    house.features=[...existing,{...feature,...fit}];label=`${op.width} × ${op.depth} ft ${op.feature==='deck'?'freestanding garden deck':op.feature}`;
   }
  }else if(op.type==='remove'){
   const f=h.features?.find(f=>f.id===op.id);if(!f)return no('That feature is no longer selected. Tap it again.');
   const remaining=h.features.filter(f=>f.id!==op.id);if(remaining.length)house.features=remaining;else delete house.features;label=`Remove ${f.feature}`;
  }else if(op.type==='resize'){
   const edit=resizeOpening(target?.opening,op);if(edit.error)return edit;
   house.openingEdits={...h.openingEdits,[op.id]:edit};label=`Window ${edit.width.toFixed(1)} × ${edit.height.toFixed(1)} ft`;
  }
  if(rules){const metrics=screenSite(site,house,rules);if(!metrics)return no('That change exceeds the lot’s early impervious cover or building limits.');house.metrics=metrics;}
  return {house,label,op,adjustment,fitNote:op.type==='resize'?'Opening clearance checked in model; structural review needed.':op.type==='add_feature'?'Concept fit checked; survey, utilities and permits still needed.':''};
 }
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
 if(h.planEdits&&(resize||next.stories!==h.stories||next.porchDepth!==h.porchDepth))return no('Undo the room plan edits before changing the envelope.');
 if(Object.keys(h.openingEdits??{}).length&&(resize||next.stories!==h.stories||next.entryShift!==h.entryShift||next.porchDepth!==h.porchDepth||move))return no('Undo the window edits before changing house placement, width, stories, entry or porch; those changes can alter opening clearances.');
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
 if(!rules&&(next.coverage>.4||next.height>32))return no('That change exceeds the concept’s 40% lot coverage or 32 ft height assumption.');
 const house=finishConcept(next,layout,program);
 if(label==='Deeper overhang'&&!(house.shadeCanopy?.depth>h.shadeCanopy.depth))return no('A deeper overhang does not fit within the estimated setbacks and mapped tree clearance.');
 if(rules){const metrics=screenSite(site,house,rules);if(!metrics)return no('That change exceeds this lot’s early height, floor area, building cover or impervious cover screen.');house.metrics=metrics;}
 for(const f of house.features??[]){const fit=featureFit(house,f,layout,site);if(typeof fit==='string')return no(fit);}

 return {label,house};
}
