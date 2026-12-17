import {inside,station} from './plan-area.js';

const roomType=String.raw`open (?:space|area|plan)|(?:half |full )?bath(?:room)?s?|powder rooms?|(?:walk-in |coat )?closets?|pantr(?:y|ies)|(?:primary |guest )?bedrooms?|kitchens?|hall(?:ways?)?|corridors?|(?:laundry|mud|living|dining|utility|storage|family|guest) rooms?|(?:mudroom|laundry|foyer|entry|office|storage|study|landing)s?`;
const subject=String.raw`(?:this(?: (?:room|space|area))?|these(?: (?:rooms|spaces|areas))?|it|they|(?:this |these |the )(?:${roomType}))`;
const predicate=String.raw`(?:that(?:'s| is)|it(?:'s| is)|they(?:'re| are)|these are|this is)`;
const category=String.raw`(?:an? |the )?(${roomType})`;
const oldCategory=String.raw`(?:an? |the )?(${roomType})`;
const re=s=>new RegExp(`^${s}$`);
const negate=re(String.raw`${subject} (?:(?:is|are) not|isn't|aren't) ${oldCategory}[,. ]+${predicate} ${category}`);
const rename=re(String.raw`(?:rename|relabel|label|call) ${subject}(?: (?:as|to))? ${category}`);
const change=re(String.raw`(?:make|change|correct|reclassify) ${subject}(?: (?:into|to|as))? ${category}`);
const describe=re(String.raw`${predicate} ${category}`);
const plural=new Map(Object.entries({closets:'closet',pantries:'pantry',bathrooms:'bathroom',baths:'bath',hallways:'hallway',corridors:'corridor',bedrooms:'bedroom',kitchens:'kitchen',rooms:'room',mudrooms:'mudroom',foyers:'foyer',entries:'entry',offices:'office'}));
function canonical(s){return s.split(' ').map(w=>plural.get(w)??w).join(' ').replace(/^(?:open area|open plan)$/,'open space').replace(/^bath$/,'bathroom');}
const openRequest=re(String.raw`(?:(?:make|leave) ${subject} (?:just )?open|${subject} (?:(?:is|are) (?:incorrect|wrong) and )?(?:should (?:just )?be|(?:is|are) supposed to be) (?:just )?open(?: (?:space|area|plan))?)`);
const removeClosets=re(String.raw`(?:remove|delete) (?:these|this|the) (?:walk-in |coat )?closets?`);
export function roomCorrectionIntent(input){
 const text=input.toLowerCase().replace(/[’‘]/g,"'").replace(/\s+/g,' ').trim().replace(/^please[ ,]+/,'').replace(/[,;.! ]+(?:please )?fix (?:it|this)[.!? ]*$/,'').replace(/[.!? ]+$/,'');
 if(openRequest.test(text)||removeClosets.test(text))return {kind:'open',label:'open space',from:removeClosets.test(text)?'closet':null};
 const correction=text.match(negate);
 const positive=correction?null:text.match(rename)??text.match(change)??text.match(describe);
 if(correction||positive){const label=canonical(correction?.[2]??positive[1]);return {kind:label==='open space'&&!text.match(rename)?'open':'label',label,from:correction&&canonical(correction[1])};}
 if(/^(?:this|these|it|they) (?:should be|should all be|are) (?:one|a single) (?:room|space)$|^merge (?:these|the (?:selected|painted)) (?:rooms|spaces|areas)(?: into one(?: room| space)?)?$/.test(text))return {kind:'merge',label:'open space'};
 const absent=text.match(/^(?:there(?:'s| is) no |(?:remove|delete) (?:this |the )?)(wall|partition|door)(?: here)?$/);
 if(absent)return {kind:absent[1]==='door'?'door':'wall'};
 return null;
}
export const roomId=r=>`room:${r.level}:${r.id}`;
const hiddenName=/^(?:open (?:space|area|plan)|other|unlabeled|area|halls?|hallways?|corridors?|landings?)$/i;
export function planRoomName(name){
 const text=name.trim();
 return hiddenName.test(text)?'':text.toLowerCase()==='stair'?'stairs':text;
}
const footprint=r=>Math.abs(r.poly.reduce((s,[x,z],i)=>{const [a,b]=r.poly[(i+1)%r.poly.length];return s+x*b-z*a;},0));
const sameType=(a,b)=>canonical(a)===b||(b==='closet'&&/\bcloset\b/.test(a));
function selectedRooms(area,rooms,from){
 // A grazing brush or neighboring room edge is not an instruction to change that room.
 return rooms.filter(r=>(!from||sameType(r.name,from))&&(area.rooms.some(s=>roomId(s)===roomId(r))||area.strokes.some(s=>s.points.some(p=>inside(p,r.poly)))));
}
function distance(p,w){const s=Math.max(0,Math.min(w.length,station(p,w)));return Math.hypot(...w.a.map((v,i)=>v+(w.b[i]-v)*s/w.length-p[i]));}
const blocked='I didn’t remove anything. That boundary isn’t confirmed as a removable interior partition.';
export function planRoomCorrection(intent,{area,rooms,walls,reviewed=[],nameOf=r=>r.name,isDeleted=()=>false}){
 const erase=ids=>[...new Set(ids)].filter(id=>!isDeleted(id)).map(target=>({kind:'delete',target}));
 const eligible=walls.filter(w=>w.correction?.length&&!w.protected);
 const enclosure=w=>[...w.correction,...(w.doors??[])];
 if(intent.kind==='wall'||intent.kind==='door'){
  const touched=walls.filter(w=>w.active()).map(w=>({w,d:distance(area.anchor,w)})).filter(({d})=>d<=.65).sort((a,b)=>a.d-b.d);
  const hit=touched[0];
  if(!hit||touched.slice(1).some(t=>t.d-hit.d<.2&&(!hit.w.assembly||t.w.assembly!==hit.w.assembly)))throw Error('Mark one wall or door more closely. Nothing changed.');
  const ops=eligible.includes(hit.w)?erase(intent.kind==='door'?hit.w.doors??[]:enclosure(hit.w)):[];
  if(!ops.length)throw Error(blocked);
  return {ops,label:intent.kind==='door'?'Removed the marked door':'Removed the marked partition'};
 }
 const reviewedIds=new Set([...reviewed.flatMap(r=>r.rooms),...eligible.flatMap(w=>w.opens??[])]);
 let targets=selectedRooms(area,rooms,intent.from);
 if(intent.kind==='open'&&!intent.from&&area.strokes.length&&targets.some(r=>reviewedIds.has(roomId(r)))){
  // Broad ink over circulation can graze a kitchen, stair or other neighboring floor.
  // Explicitly tapped rooms still require a review; never silently skip those.
  targets=targets.filter(r=>reviewedIds.has(roomId(r))||area.rooms.some(s=>roomId(s)===roomId(r)));
 }
 if(!targets.length)throw Error(intent.from?`Paint or tap the ${intent.from} you want to correct. Nothing changed.`:'Paint inside or tap the room you want to correct. Nothing changed.');
 const ids=new Set(targets.map(roomId));
 const approved=reviewed.filter(r=>r.rooms.every(id=>ids.has(id)));
 const open=intent.kind!=='label';
 let labelTargets=targets;
 let removals=[];
 if(open){
  const matched=new Set(approved.flatMap(r=>r.rooms));
  if(intent.kind==='merge'){
   // Only merge through a known common partition; separate open areas are not one room.
   const links=eligible.filter(w=>w.rooms?.length===2&&w.rooms.every(id=>ids.has(id)));
   const connected=new Set([roomId(targets[0])]);
   for(let i=0;i<targets.length;i++)for(const w of links)if(w.rooms.some(id=>connected.has(id)))w.rooms.forEach(id=>connected.add(id));
   if(targets.some(r=>/^stairs?$/.test(r.name))||targets.length<2||connected.size!==targets.length)throw Error('Mark adjoining rooms that share a removable partition. Nothing changed.');
   const largest=targets.reduce((a,b)=>footprint(b)>footprint(a)?b:a);
   labelTargets=targets.filter(r=>r!==largest);
   removals=erase(links.flatMap(enclosure));
  }else{
   // Unreviewed geometry can only be changed through explicitly attributed partitions.
   const owned=eligible.filter(w=>w.opens?.length&&w.opens.every(id=>ids.has(id)));
   owned.flatMap(w=>w.opens).forEach(id=>matched.add(id));
   if(targets.some(r=>!matched.has(roomId(r))))throw Error('I can’t confirm which partitions belong to the marked area. Nothing changed. Mark a reviewed enclosure; structural and unverified walls stay in place.');
   removals=erase([...approved.flatMap(r=>r.remove),...owned.flatMap(enclosure)]);
  }
 }
 const nextName=intent.kind==='label'?intent.label:'open space'; // Internal marker; never printed as a plan label.
 const labels=labelTargets.filter(r=>nameOf(r)!==nextName).map(r=>({kind:'room-label',target:roomId(r),label:nextName}));
 const ops=[...labels,...removals];
 if(!ops.length)throw Error('That correction is already applied.');
 const count=targets.length, title=planRoomName(nextName);
 return {ops,label:intent.kind==='merge'?'Merged the marked rooms':open?`Opened ${count===1?'1 area':`${count} areas`}`:title?`Relabeled ${count===1?'1 room':`${count} rooms`} · ${title[0].toUpperCase()+title.slice(1)}`:'Removed the room label'};
}
