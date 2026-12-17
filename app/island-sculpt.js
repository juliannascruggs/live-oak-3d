import {fillWidths, LEGS_IN} from './cabinet-catalog.js';
import {bounds, preset, containsRect, validRing, rectRing, gap, families, IN} from './island-profile.js';
export {bounds, preset, containsRect, cleanStroke} from './island-profile.js';
export const materials={quartz:'#e9e3d8',marble:'#e7e9e9',granite:'#494843',soapstone:'#303632',porcelain:'#d7c6ac',wood:'#98724c'};
export const islandDefaults=()=>({v:1,family:'rounded',w:96*IN,d:42*IN,h:36*IN,radius:4*IN,thickness:1.5*IN,material:'quartz',overhang:12*IN,side:'posZ',seats:3,waterfall:'none',yaw:0});
export function cleanIsland(s){
 const num=(k,min,max)=>{if(!Number.isFinite(s[k])||s[k]<min-1e-7||s[k]>max+1e-7)throw Error(`Check the island ${k==='w'?'length':k==='d'?'depth':k==='h'?'height':k}.`);return s[k];};
 if(s?.v!==1||!families.includes(s.family)||!Object.hasOwn(materials,s.material)||!['none','left','right','both'].includes(s.waterfall)||!['posZ','negZ'].includes(s.side)||!Number.isInteger(s.seats))throw Error('Invalid island settings.');
 const out={v:1,family:s.family,w:num('w',450,7000),d:num('d',350,3500),h:num('h',650,1300),radius:num('radius',0,1750),thickness:num('thickness',12,150),material:s.material,overhang:num('overhang',0,900),side:s.side,seats:num('seats',0,12),waterfall:s.waterfall,yaw:num('yaw',-Math.PI,Math.PI)};
 if(s.family==='sketch'){
  if(!Array.isArray(s.ring)||s.ring.length>128||!validRing(s.ring)||s.ring.some(p=>p.some(x=>Math.abs(x)>4000)))throw Error('The island outline crosses itself or is invalid.');
  const b=bounds(s.ring);if(b.w<1||b.d<1)throw Error('The island outline is too small.');out.ring=s.ring.map(([x,z])=>[x,z]);
 }
 return out;
}
export function profile(s){if(s.family!=='sketch')return preset(s.family,s.w,s.d,s.radius);const b=bounds(s.ring);return s.ring.map(([x,z])=>[x*s.w/b.w,z*s.d/b.d]);}
const amount=String.raw`(?:\d+(?:\.\d+)?(?:\s+\d+\/\d+)?|\d+\/\d+|a|one|two|three|four|five|six)`;
const linear=String.raw`${amount}\s*(?:feet|foot|ft\b|'|inches|inch|in\b|"|mm\b|cm\b|m\b)(?:\s*${amount}\s*(?:inches|inch|in\b|"))?`;
const words={a:1,one:1,two:2,three:3,four:4,five:5,six:6};
function mm(raw){let sum=0;for(const [,n,u] of raw.matchAll(new RegExp(`(${amount})\\s*(feet|foot|ft\\b|'|inches|inch|in\\b|"|mm\\b|cm\\b|m\\b)`,'g'))){const x=n.split(/\s+/).reduce((a,v)=>{const [p,q=1]=v.split('/');return a+(words[v]??(+p/+q));},0);sum+=x*({mm:1,cm:10,m:1000,feet:304.8,foot:304.8,ft:304.8,"'":304.8}[u]??IN);}return Math.round(sum*10000)/10000;}
export function parseIsland(raw,base){
 let t=raw.toLowerCase().replace(/[’′]/g,"'").replace(/[“”″]/g,'"').replace(/(?<=\d)-(?=[a-z])/g,' '), edit={};
 const take=(re,fn)=>{t=t.replace(re,(...args)=>{fn(...args);return ' ';});};
 for(const [re,f] of [[/\brounded rectangle\b/,'rounded'],[/\b(?:round ended|stadium|racetrack|capsule|oval)\b/,'stadium'],[/\bkidney(?:[- ]shaped?)?\b/,'kidney'],[/\bc[- ]shap(?:e|ed)\b/,'c-shape'],[/\b(?:rectangular|rectangle|square[- ]cornered)\b/,'rectangle']])take(re,()=>edit.family=f);
 for(const [k,abs,plus,minus] of [['w','long|length','longer','shorter'],['d','deep|depth|wide|width','deeper|wider','shallower|narrower'],['h','high|tall|height','higher|taller','lower'],['thickness','thick|thickness','thicker','thinner'],['overhang','overhang','more overhang','less overhang'],['radius','radius|corner radius','larger radius','smaller radius']]){
  take(new RegExp(`\\b(${plus}|${minus}) by (${linear})`),(_,dir,v)=>edit[k]=Math.round((base[k]+(new RegExp(`^(?:${minus})$`).test(dir)?-1:1)*mm(v))*10000)/10000);
  take(new RegExp(`(${linear})\\s*(?:${abs})\\b`),(_,v)=>edit[k]=mm(v));
  take(new RegExp(`\\b(?:${abs})(?:\\s+(?:of|to))?\\s+(${linear})`),(_,v)=>edit[k]=mm(v));
 }
 take(/\b(?:make (?:it|this) )?rounder\b/,()=>{if(!['rounded','rectangle'].includes(base.family))return;edit.family='rounded';edit.radius=Math.min(base.radius+2*IN,Math.min(base.w,base.d)/2);});
 if(edit.radius!==undefined&&(edit.family??base.family)==='rectangle')edit.family='rounded';
 take(new RegExp(`\\b(?:seating for|seat count|seats?)\\s+(${amount})(?![\\d./])|\\b(${amount})\\s+seats?\\b`),(_,a,b)=>edit.seats=words[a??b]??Number(a??b));
 take(/\b(?:no|remove (?:the )?) waterfalls?(?: ends?)?\b/,()=>edit.waterfall='none');
 take(/\b(?:waterfalls? (?:on (?:the )?)?(?:left|right)(?: end)?|(?:left|right)(?: end)? waterfall)\b/,m=>edit.waterfall=m.includes('left')?'left':'right');
 take(/\b(?:(?:two|both) )?waterfalls?(?: (?:on )?both)?(?: ends?)?\b/,()=>edit.waterfall='both');
 take(/\b(?:(?:seats?|seating|overhang) )?(?:on (?:the )?)?(back|front|curved|seating) side\b|\b(?:seats?|seating|overhang) on (?:the )?(back|front)\b/,(_,a,b)=>edit.side=(a??b)==='front'?'negZ':'posZ');
 take(/\b(quartz|marble|granite|soapstone|porcelain|wood)\b/,(_,m)=>edit.material=m);
 if(t.replace(/\b(?:please|make|it|this|the|an?|and|with|shape|shaped|island|top|add|of|set|to|change|in)\b|[.,;!\s-]/g,'')||!Object.keys(edit).length)return {error:'Try “10 feet long”, “waterfall ends”, “seats on the back”, or adjust the fields below.'};
 try{return {spec:cleanIsland({...base,...edit})};}catch(e){return {error:e.message};}
}

export function clearance(ring,obstacles, wallMm=null){
 const best=Math.min(wallMm??Infinity,...obstacles.map(p=>gap(ring,p)));
 function measure(limit){return {limit,mm:Number.isFinite(best)?best:null,status:best===Infinity?'unknown':best<=1e-6?'collision':best+1e-6<limit?'review':'pass'};}
 return {work:measure(42*IN),walk:measure(36*IN)};
}

// Find disjoint usable spans along the intended frontage. Each whole depth strip
// is checked, including reveal, before laying out actual catalog SKUs.
function spans(b,accept){const xs=[];for(let x=b.a;x<b.c;x+=12)xs.push(x);xs.push(b.c);const runs=[];let start=null;
 for(let i=1;i<xs.length;i++){if(accept(xs[i-1],xs[i])){start??=xs[i-1];}else if(start!==null){runs.push([start,xs[i-1]]);start=null;}}if(start!==null)runs.push([start,b.c]);return runs;
}
export function compileIsland(input,catalog,{obstacles=[],wallMm=null}={}){
 const s=cleanIsland(input),ring=profile(s),b=bounds(ring),under=s.h-s.thickness,issues=[];
 const issue=(code,message)=>issues.push({code,message});
 const panels=[];const seamThickness=Math.min(38.1,s.thickness);
 for(const [sign,name] of [[-1,'left'],[1,'right']])if(s.waterfall==='both'||s.waterfall===name){
  const x=sign===-1?b.a:b.c,zs=ring.filter(p=>Math.abs(p[0]-x)<1e-5).map(p=>p[1]);const lo=Math.min(...zs),hi=Math.max(...zs);
  const rect=sign<0?[x,lo,x+seamThickness,hi]:[x-seamThickness,lo,x,hi];
  if(hi-lo>=250&&containsRect(ring,rect))panels.push({name,rect,height:under,thickness:seamThickness});
  else issue('curved-waterfall',`The ${name} end needs a straight edge for a flat waterfall. No panel added there.`);
 }
 const reveal=IN,front=s.side==='posZ'?b.b:b.dz,sign=s.side==='posZ'?1:-1;
 const boxes=catalog?.boxes.ikea.base.filter(o=>o.d===24&&o.h===30&&o.sku)??[],cabDepth=24*IN,legHeight=LEGS_IN*IN,cabinets=[];
 let run=null;
 if(under>=30*IN+legHeight-.001){
  const maxOffset=b.d-cabDepth-Math.max(reveal,s.overhang);
  const offsets=[];
  for(let off=maxOffset;off>reveal+1e-6;off-=12)offsets.push(off);
  if(maxOffset>=reveal-1e-6)offsets.push(reveal);
  for(const off of offsets){
   const from=front+sign*off,to=from+sign*cabDepth,z1=Math.min(from,to),z2=Math.max(from,to);
   const usable=spans(b,(a,c)=>containsRect(ring,[a,z1,c,z2],reveal)&&!panels.some(p=>a-reveal<p.rect[2]&&c+reveal>p.rect[0]&&z2>p.rect[1]&&z1<p.rect[3]));
   for(const [a,c] of usable){const pick=fillWidths(boxes.map(b=>b.w),(c-a)/IN).widths,total=pick.reduce((a,b)=>a+b,0)*IN;if(!total||run&&total<=run.total)continue;run={a,c,z1,z2,pick,total,offset:off};}
  }
 }
 if(run){let x=(run.a+run.c-run.total)/2;for(const w of run.pick){const sku=boxes.find(b=>b.w===w),next=x+w*IN;cabinets.push({...sku,rect:[x,run.z1,next,run.z2],legHeight});x=next;}}
 else issue('stock','No 24 in deep stock run fits at this height and overhang. Review the size or use a custom base.');
 if(run&&under>30*IN+legHeight+1)issue('riser','A custom riser is shown above the stock boxes; confirm assembly height and support.');
 if(run&&s.family!=='rectangle')issue('custom','Cabinet boxes are straight. Curved end panels or open shelves are custom — get a quote.');
 const rear=run?(sign>0?run.z2:run.z1):null,edge=sign>0?b.dz:b.b,knee=rear===null?null:Math.abs(edge-rear);
 let seatingWidth=0,seatCapacity=0;
 const targetKnee=(s.h<=32*IN?18:s.h>=41*IN?12:15)*IN;
 if(knee!==null&&knee>=targetKnee-1e-6){
  // Find usable runs by testing a complete depth strip, not just the length of the curved edge.
  const z1=Math.min(rear,rear+sign*targetKnee),z2=Math.max(rear,rear+sign*targetKnee);
  const bays=spans(b,(a,c)=>containsRect(ring,[a,z1,c,z2])&&!panels.some(p=>a<p.rect[2]&&c>p.rect[0]&&z2>p.rect[1]&&z1<p.rect[3]));
  seatingWidth=Math.max(0,...bays.map(([a,c])=>c-a));seatCapacity=Math.floor(seatingWidth/(24*IN));
  // Avoid undershooting the continuous rectangle ends by the 12 mm search step.
 }
 if(s.seats>seatCapacity)issue('seating',`Room for ${seatCapacity} of ${s.seats} requested seats in the measured continuous bay (${targetKnee/IN} in knee depth × 24 in per seat).`);
 if((knee??s.overhang)>10*IN)issue('support','Overhang exceeds 10 in: review brackets, substrate and anchorage with the fabricator.');
 if(s.w>126*IN||s.d>63*IN)issue('slab','Larger than the 126 × 63 in planning slab: verify usable stock or plan a supported seam.');
 if(s.thickness>38.1+.001)issue('thickness','Thick-look slab shown; confirm available stock or a mitered edge and check knee room.');
 const clear=clearance(ring,obstacles,wallMm);
 return {spec:s,ring,panels,cabinets,under,knee,seatingWidth,seatCapacity,targetKnee,issues,clear};
}
