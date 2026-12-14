import {inches,colorValue} from './design-request.js';
import {polygonContains} from './design-surfaces.js';

const normalized=s=>s.toLowerCase().replace(/\bmaster\b/g,'primary').replace(/\bmain bedroom\b/g,'primary bedroom').replace(/[’']/g,"'").replace(/[^a-z0-9#.'″′ -]+/g,' ').replace(/\s+/g,' ').trim();
const has=(s,term)=>` ${s.replace(/[.!?]+/g,' ')} `.includes(` ${term} `);
const kind=/\b(cabinets?|cupboards?|built[- ]ins?|counters?|countertops?|islands?|vanit(?:y|ies)|desks?|tubs?|toilets?|sofas?|couches?|rugs?|tables?|chairs?|walls?|windows?|doors?|shelves|shelf|refrigerators?|fridges?|ovens?|ranges?|washers?|dryers?)\b/i;
const category=s=>s.replace(/cupboards?|built[- ]ins?/g,'cabinet').replace(/countertops?/g,'counter').replace(/vanities/g,'vanity').replace(/couches?|couch/g,'sofa').replace(/shelves/g,'shelf').replace(/refrigerators?/g,'fridge').replace(/s$/,'');
export function parseObjectEdit(raw,palette){
 if(/https?:\/\//i.test(raw)||/\b(?:don['’]t|do not|never|except|unless|without|instead of deleting)\b/i.test(raw)||/\b(?:and|then)\s+(?:remove|delete|paint|move|change)\b/i.test(raw))return null;
 const text=normalized(raw).replace(/\b(\d+)\.(?=\s|$)/g,'$1');
 const remove=/(?:^|\.\s+|^please )(?:please )?(?:delete|remove|get rid of|take out)\b/.test(text)||/^(?:can|could|would) you (?:please )?(?:delete|remove|get rid of|take out)\b/.test(text);
 const verb=text.match(/^(?:(?:can|could|would) you )?(?:please )?(move|shift|slide|make|set|paint|change|resize)\b/);
 if(!remove&&!verb)return null;
 const target=text.replace(/\b(?:under|below|beneath|through|next to|beside|left of|right of)\b.*/,'').match(kind)?.[1];
 if(!target)return null;
 const out={text,category:category(target)};
 if(remove)return {...out,kind:'delete'};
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

export function resolveObjectEdit(command,items,rooms,exterior,floorY){
 const text=command.text;
 const names=rooms.flatMap(r=>[r.name,...(r.aliases||[])]).map(normalized);
 const qualifiers=[...new Set([...names,'primary bedroom','primary bathroom','guest bedroom','upstairs','downstairs'])].sort((a,b)=>b.length-a.length);
 const room=qualifiers.find(n=>has(text,n));
 const floor=/\b(upstairs|upper floor|second floor)\b/.test(text)?1:/\b(downstairs|ground floor|first floor)\b/.test(text)?0:null;
 const named=items.filter(o=>o.categories.includes(command.category)&&has(text,normalized(o.name.split(' · ').at(-1))));
 const candidates=(named.length?named:items).filter(o=>{
  if(floor!==null&&floor!==o.level)return false;
  if(!o.categories.includes(command.category))return false;
  if(!room||room==='upstairs'||room==='downstairs')return true;
  const p=o.box.getCenter(o.box.min.clone());
  return has(normalized(o.name),room)||rooms.some(r=>r.level===o.level&&[r.name,...(r.aliases||[])].some(n=>normalized(n)===room)&&polygonContains(r.poly,p.x,p.z));
 });
 const score=o=>{
  const b=o.box,c=b.getCenter(b.min.clone());let score=0;
  if(/\b(?:through|poking|sticking|protrud\w*)\b/.test(text)){
   if(exterior[o.level]?.some(w=>w.intersectsBox(b)))score+=8;
  }
  if(/\bfloating\b/.test(text)&&b.min.y-floorY(o.level)>.2)score+=2;
  const spatial=text.match(/\b(under|below|beneath|next to|beside|left of|right of)\b[^.!]*?\b(windows?|doors?|island|counter|desk)\b/);
  if(spatial){const [,relation,ref]=spatial;
   const anchors=items.filter(w=>w!==o&&w.level===o.level&&w.categories.includes(category(ref)));
   let best=0;
   for(const w of anchors){const d=w.box.getCenter(b.min.clone()),near=Math.hypot(c.x-d.x,c.z-d.z);
    const alongX=(w.box.max.x-w.box.min.x)>(w.box.max.z-w.box.min.z),along=alongX?'x':'z',across=alongX?'z':'x';
    const aligned=b.min[along]<=w.box.max[along]+.25&&b.max[along]>=w.box.min[along]-.25;
    if(/under|below|beneath/.test(relation)&&aligned&&Math.abs(c[across]-d[across])<5&&b.min.y<w.box.min.y)best=Math.max(best,5);
    if(/next|beside/.test(relation)&&near<6)best=Math.max(best,4-near/3);
    if(/left|right/.test(relation)&&near<8&&Math.sign(c[along]-d[along])===(relation==='left of'?-1:1))best=Math.max(best,4-near/4);
   }score+=best;
  }
  return score;
 };
 if(candidates.length===1)return candidates;
 const ranked=candidates.map(o=>[o,score(o)]).sort((a,b)=>b[1]-a[1]);
 return ranked.filter(([,s])=>s>=ranked[0][1]-1.25).map(([o])=>o);
}
