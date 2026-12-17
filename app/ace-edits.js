import {inches,colorValue} from './design-request.js';
import {polygonContains} from './fixture-placement.js';

const normalized=s=>s.toLowerCase().replace(/\bmaster\b/g,'primary').replace(/\bmain bedroom\b/g,'primary bedroom').replace(/[’']/g,"'").replace(/[^a-z0-9#.'″′ -]+/g,' ').replace(/\s+/g,' ').trim();
const has=(s,term)=>` ${s.replace(/[.!?]+/g,' ')} `.includes(` ${term} `);
const kind=/\b(cabinets?|cupboards?|built[- ]ins?|counters?|countertops?|islands?|vanit(?:y|ies)|desks?|tubs?|toilets?|sofas?|couches?|rugs?|tables?|chairs?|walls?|windows?|doors?|shelves|shelf|benches|bench|dressers?|refrigerators?|fridges?|ovens?|ranges?|washers?|dryers?)\b/i;
const category=s=>s.replace(/cupboards?|built[- ]ins?/g,'cabinet').replace(/countertops?/g,'counter').replace(/vanities/g,'vanity').replace(/couches?|couch/g,'sofa').replace(/shelves/g,'shelf').replace(/benches/g,'bench').replace(/refrigerators?/g,'fridge').replace(/s$/,'');
export function parseRotation(raw){
 const m=raw.trim().toLowerCase().replace(/[.!?]+$/,'').match(/^(?:(?:can|could|would) you )?(?:please )?(?:rotate|turn|spin)(?: (.*?))?(?: (?:by )?(-?\d+(?:\.\d+)?)\s*(?:degrees?|°)?)?(?: (clockwise|counterclockwise|anticlockwise))?$/);
 if(!m)return null;
 const noun=m[1]??'', degrees=(m[2]==null?90:Number(m[2]))*(m[3]&&m[3]!=='clockwise'?-1:1);
 return Math.abs(degrees)>0&&Math.abs(degrees)<=360?{kind:'rotate',noun,degrees}:null;
}
export function parseObjectEdit(raw,palette){
 if(/https?:\/\//i.test(raw)||/\b(?:don['’]t|do not|never|except|unless|without|instead of deleting)\b/i.test(raw)||/\b(?:and|then)\s+(?:remove|delete|paint|move|change)\b/i.test(raw))return null;
 const text=normalized(raw).replace(/\b(\d+)\.(?=\s|$)/g,'$1');
 const rotation=parseRotation(raw), targetKind=rotation?.noun.match(kind)?.[1];
 if(targetKind)return {...rotation,text,category:category(targetKind)};
 const remove=/(?:^|\.\s+|^please )(?:please )?(?:delete|remove|get rid of|take out)\b/.test(text)||/^(?:can|could|would) you (?:please )?(?:delete|remove|get rid of|take out)\b/.test(text);
 const verb=text.match(/^(?:(?:can|could|would) you )?(?:please )?(move|shift|slide|make|set|paint|change|resize)\b/);
 const describe=!remove&&!verb&&/^the .+ is (?:under|below|beneath)\b/.test(text);
 if(!remove&&!verb&&!describe)return null;
 const target=text.replace(/\b(?:under|below|beneath|through|next to|beside|left of|right of)\b.*/,'').match(kind)?.[1];
 if(!target)return null;
 const out={text,category:category(target)};
 if(remove||describe)return {...out,kind:remove?'delete':'describe'};
 const amount='(\\d+(?:\\.\\d+)?)\\s*(inches?|in\\.?|feet|ft|foot|["″′])?';
 if(['move','shift','slide'].includes(verb[1])){
  const m=text.match(new RegExp(`${amount}\\s+(?:to the )?(north|south|east|west|up|down)\\b`));
  if(!m)return null;
  const n=inches(m[1],m[2]==='foot'?'ft':m[2]||'in');if(!(n>=1&&n<=600))return null;
  return {...out,kind:'move',delta:{north:[0,0,-n],south:[0,0,n],east:[n,0,0],west:[-n,0,0],up:[0,n,0],down:[0,-n,0]}[m[3]]};
 }
 if(out.category!=='cabinet'&&out.category!=='island'&&out.category!=='vanity')return null;
 const m=text.match(new RegExp(`${amount}\\s+(deep|tall|high|deeper|taller|shorter|shallower)\\b`));
 if(m){const n=inches(m[1],m[2]==='foot'?'ft':m[2]||'in');if(!(n>=1&&n<=600))return null;
  return {...out,kind:'cabinet',dim:/deep|shallow/.test(m[3])?'d':'h',size:n,relative:/er$/.test(m[3]),sign:/shorter|shallower/.test(m[3])?-1:1};}
 const shade=text.match(/(?:\s|^)(#[a-f0-9]{6}|[a-z]+)[.!]?$/)?.[1];
 const finish=shade&&Object.keys(palette).find(k=>k!=='custom'&&(k===shade||normalized(palette[k][0])===shade));
 const color=shade&&colorValue(shade);
 return finish||color?{...out,kind:'cabinet',finish,color}:null;
}

// Bearing of scene +X clockwise from north; scene +Z is 90° clockwise.
export function compassSide(nx,nz,bearing=90){
 const a=bearing*Math.PI/180,n=nx*Math.cos(a)-nz*Math.sin(a),e=nx*Math.sin(a)+nz*Math.cos(a);
 return Math.abs(n)>Math.abs(e)?(n>0?'north':'south'):(e>0?'east':'west');
}

export function resolveObjectEdit(command,items,rooms,exterior,floorY){
 const text=command.text;
 const names=rooms.flatMap(r=>[r.name,...(r.aliases||[])]).map(normalized);
 const qualifiers=[...new Set([...names,'primary bedroom','primary bathroom','guest bedroom','upstairs','downstairs'])].sort((a,b)=>b.length-a.length);
 const room=qualifiers.find(n=>has(text,n));
 const floor=/\b(upstairs|upper floor|second floor)\b/.test(text)?1:/\b(downstairs|ground floor|first floor)\b/.test(text)?0:null;
 const side=text.match(/\b(north|south|east|west)(?:[- ]facing)? (?:wall|window)\b/)?.[1];
 const pierce=/\b(?:through|poking|sticking|protrud\w*)\b/.test(text);
 const spatial=text.match(/\b(under|below|beneath|next to|beside|left of|right of)\b[^.!]*?\b(windows?|doors?|island|counter|desk)\b/);
 const floating=/\bfloating\b/.test(text);
 const contextual=side||pierce||spatial||floating;
 const boxy=['cabinet','desk','vanity','counter','island','bench','shelf','dresser'];
 const matchRoom=(o,p)=>!room||room==='upstairs'||room==='downstairs'||has(normalized(o.name),room)||rooms.some(r=>r.level===o.level&&[r.name,...(r.aliases||[])].some(n=>normalized(n)===room)&&polygonContains(r.poly,p.x,p.z));
 const ranked=[];
 for(const o of items){
  const b=o.box,c=b.getCenter(b.min.clone()), exact=o.categories.includes(command.category);
  if(floor!==null&&floor!==o.level||!matchRoom(o,c))continue;
  if(!exact&&(!contextual||!['delete','describe','move'].includes(command.kind)||command.category!=='cabinet'||!o.categories.some(k=>boxy.includes(k))))continue;
  const walls=(exterior[o.level]||[]).filter(w=>!side||w.side===side);
  const overlap=w=>['x','y','z'].every(k=>Math.min(b.max[k],w.max[k])-Math.max(b.min[k],w.min[k])>1/48);
  const distance=w=>Math.hypot(...['x','z'].map(k=>Math.max(0,b.min[k]-w.max[k],w.min[k]-b.max[k])));
  const hit=pierce&&walls.some(overlap), nearSide=side&&walls.some(w=>distance(w)<1.5);
  let relationScore=0;
  if(spatial){const [,relation,ref]=spatial;
   for(const w of items.filter(w=>w!==o&&w.level===o.level&&w.categories.includes(category(ref))&&(!side||w.side===side))){
    const d=w.box.getCenter(b.min.clone()),near=Math.hypot(c.x-d.x,c.z-d.z);
    const along=(w.box.max.x-w.box.min.x)>(w.box.max.z-w.box.min.z)?'x':'z',across=along==='x'?'z':'x';
    const aligned=b.min[along]<=w.box.max[along]+.25&&b.max[along]>=w.box.min[along]-.25;
    if(/under|below|beneath/.test(relation)&&aligned&&Math.abs(c[across]-d[across])<5&&b.max.y<=w.box.min.y+.25)relationScore=Math.max(relationScore,7-Math.abs(c[across]-d[across])/2);
    if(/next|beside/.test(relation)&&near<6)relationScore=Math.max(relationScore,5-near/3);
    if(/left|right/.test(relation)&&near<8&&Math.sign(c[along]-d[along])===(relation==='left of'?-1:1))relationScore=Math.max(relationScore,5-near/4);
   }
  }
  if(side&&!(nearSide||relationScore)||spatial&&!relationScore&&!hit||pierce&&!hit&&!relationScore||floating&&!pierce&&!spatial&&b.min.y-floorY(o.level)<=.2)continue;
  const literal=has(text,normalized(o.name.split(' · ').at(-1)));
  ranked.push([o,(hit?12:0)+(nearSide?4:0)+relationScore+(floating&&b.min.y-floorY(o.level)>.2?2:0)+(exact?.5:0)+(literal?(contextual?.4:3):0)]);
 }
 ranked.sort((a,b)=>b[1]-a[1]);
 return ranked.filter(([,s])=>s>=ranked[0][1]-1.25).map(([o])=>o);
}
