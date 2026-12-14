import {catalogSearch} from './shop-catalog.js';
import {SHOP_API,floorEstimate,polygonArea} from './shop-scene.js';
import {floorPattern,floorPatternOptions,floorRepeat} from './floor-pattern.js';
import {roomKey} from './design-surfaces.js';

const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const ft=n=>n.toLocaleString('en-US',{maximumFractionDigits:1});
const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text??''});
const titles={staggered:'Staggered',straight:'Straight',grid:'Straight grid',herringbone:'Herringbone',chevron:'Chevron'};
const https=value=>{try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password?u.href:null;}catch{return null;}};
const name=r=>r.name.replace(/^./,c=>c.toUpperCase());
export function wireFloorStudio({$,canvas,scene,rooms,enabled,available,pick,preview,record,apply,undo,status}){
 const panel=$('floor-studio'), input=$('floor-query'), result=$('floor-results'), reply=$('floor-reply'), pattern=$('floor-pattern');
 const byKey=new Map(rooms.filter(r=>!/^stairs?\b/i.test(r.name)).map(r=>[roomKey(r),r]));
 let selection=[], marks=[], gesture=null, add=false, busy=false, ticket=0, results=[], preferred='staggered';
 const selectRooms=()=>selection.map(key=>byKey.get(key)).filter(available);
 const tell=text=>{reply.textContent=text;};
 const label=r=>`${name(r)} · ${r.level?`Floor ${r.level+1}`:'Ground floor'}`;
 function view(){
  for(const m of marks){m.geometry.dispose();m.material.dispose();m.removeFromParent();}marks=[];
  if(!panel.hidden&&enabled())for(const room of selectRooms()){
   const m=preview(`floor:${roomKey(room)}`);if(!m)continue;
   m.material.color.set('#32a8a1');m.material.opacity=.24;m.userData.floorSelection=true;marks.push(m);scene.add(m);
  }
 }
 function render(){
  const selected=selectRooms(), canEdit=panel.hidden||enabled();
  $('floor-selection').textContent=selected.length?`${selected.length} ${selected.length===1?'room':'rooms'} · ${ft(selected.reduce((sum,r)=>sum+polygonArea(r.poly),0))} sq ft`:'Select one or more room floors.';
  $('floor-selected-rooms').replaceChildren(...selected.map(r=>el('li',`${label(r)} · ${ft(polygonArea(r.poly))} sq ft`)));
  for(const option of $('floor-room-list').options)if(option.value)option.disabled=!available(byKey.get(option.value));
  for(const button of $('floor-levels').children)button.disabled=busy||![...byKey.values()].some(r=>r.level===+button.dataset.level&&available(r));
  $('floor-add').setAttribute('aria-pressed',String(add));$('floor-clear').disabled=!selection.length||busy;
  $('floor-room-list').disabled=busy||!Array.from($('floor-room-list').options).some(o=>o.value&&!o.disabled);
  $('floor-send').disabled=busy;pattern.disabled=busy;
  for(const [i,p] of results.entries())if(p.kind==='floor'){
   const card=result.children[i], layout=floorPattern(p,preferred);
   const e=floorEstimate(p,selected,layout);
   card.querySelector('.floor-takeoff').textContent=selected.length?`${ft(e.area)} sq ft · ${Math.round(e.waste*100)}% waste · ${e.boxes} ${e.boxes===1?'case':'cases'} · ${usd.format(e.cost)} materials${p.minCases?` (${p.minCases}-case seller minimum)`:""}`:'Select floors for a materials estimate.';
   const r=floorRepeat(p,layout);
   card.querySelector('.floor-layout').textContent=titles[layout]+(r.cut?` · Design preview assumes ${ft(r.cut)}″ cuts. Confirm installation with the supplier.`:p.variableLength?' · Preview uses maximum plank length.':p.tile?' · Grout shown for visualization; confirm tile and joint dimensions before ordering.':'');
   card.querySelector('button').disabled=busy||!selected.length||!canEdit;
  }
  view();
 }
 function setSelection(keys,log=true){
  const next=[...new Set(keys)].filter(key=>byKey.has(key));
  if(log&&JSON.stringify(selection)!==JSON.stringify(next)){
   selection=next;
   record(next.length===1?`Selected ${name(byKey.get(next[0]))} floor`:next.length?`Selected ${next.length} room floors`:'Cleared floor selection');
  }else selection=next;
  render();
 }
 function toggle(key,multi){if(!busy)setSelection(multi?(selection.includes(key)?selection.filter(k=>k!==key):[...selection,key]):[key]);}
 canvas.addEventListener('pointerdown',e=>{if(panel.hidden||!enabled()||busy||e.button!==0)return;if(!e.isPrimary){gesture=null;return;}gesture=[e.pointerId,e.clientX,e.clientY];},true);
 const cancel=()=>{gesture=null;};
 canvas.addEventListener('pointercancel',cancel,true);
 canvas.addEventListener('pointermove',e=>{if(gesture?.[0]===e.pointerId&&Math.hypot(e.clientX-gesture[1],e.clientY-gesture[2])>6)cancel();},true);
 canvas.addEventListener('pointerup',e=>{
  if(gesture?.[0]!==e.pointerId)return;
  const [,x,y]=gesture;cancel();if(panel.hidden||!enabled()||busy||Math.hypot(e.clientX-x,e.clientY-y)>6)return;
  const room=pick(e);if(room&&available(room)&&byKey.has(roomKey(room)))toggle(roomKey(room),add||e.shiftKey);
 },true);
 for(const r of byKey.values())$('floor-room-list').append(new Option(label(r),roomKey(r)));
 $('floor-room-list').onchange=e=>{const key=e.target.value;e.target.value='';if(key)toggle(key,true);};
 for(const level of new Set([...byKey.values()].map(r=>r.level))){
  const b=el('button',level?`All floor ${level+1}`:'All ground floor');b.type='button';b.dataset.level=level;
  b.onclick=()=>setSelection([...(add?selection:[]),...[...byKey.values()].filter(r=>r.level===level&&available(r)).map(roomKey)]);$('floor-levels').append(b);
 }
 $('floor-add').onclick=()=>{add=!add;render();};$('floor-clear').onclick=()=>setSelection([]);
 $('floor-undo').onclick=()=>{if(undo()){tell('Floor edit undone.');status('Floor edit undone.');}else tell('That edit is no longer the latest change. Open History to revisit it.');$('floor-undo').hidden=true;};
 function cards(rows){
  results=rows;
  const layouts=[...new Set(rows.filter(p=>p.kind==='floor').flatMap(floorPatternOptions))];
  pattern.replaceChildren(...layouts.map(key=>new Option(titles[key],key)));
  if(layouts.length&&!layouts.includes(preferred))preferred=layouts[0];
  pattern.value=preferred;$('floor-pattern-label').hidden=!layouts.length;
  result.replaceChildren(...rows.map(p=>{
   const card=el('article'), image=https(p.images?.[0]);
   if(image)card.append(Object.assign(el('img'),{src:image,alt:'',loading:'lazy',referrerPolicy:'no-referrer',onerror:e=>e.target.remove()}));
   card.append(el('h3',`${p.brand&&!p.name.startsWith(p.brand)?p.brand+' ':''}${p.name}`),el('small',[p.id,p.retailer,p.checked_at&&`Checked ${p.checked_at}`].filter(Boolean).join(' · ')));
   const src=https(p.url);if(src)card.append(Object.assign(el('a','Product source ↗'),{href:src,target:'_blank',rel:'noopener noreferrer'}));
   if(p.kind!=='floor'){
    card.append(el('p','Reference only · Dimensions, coverage, price and finish image need verification before applying.'));return card;
   }
   card.append(el('p',`${p.nominal?"Nominal ":""}${p.w}″ × ${p.variableLength?'up to ':''}${p.l}″ · ${p.coverage} sq ft/case · ${usd.format(p.price)}/sq ft · ${usd.format(p.casePrice)}/case`));
   const desc=el('small');desc.className='floor-layout';const qty=el('p');qty.className='floor-takeoff';
   const b=el('button','Apply to selected floors');b.type='button';b.className='primary';
   b.onclick=async()=>{
    if(busy||!enabled())return;
    const targets=selectRooms();busy=true;render();tell('Loading the product finish…');
    try{const message=await apply(p,targets,floorPattern(p,preferred));tell(message);$('floor-undo').hidden=false;status('Floor finish applied · Undo in Floor finishes or History.');}
    catch(e){tell(e.message||'Could not apply this finish.');}
    finally{busy=false;render();}
   };
   card.append(desc,qty,b);return card;
  }));render();
 }
 pattern.onchange=()=>{preferred=pattern.value;render();};
 $('floor-form').onsubmit=async e=>{
  e.preventDefault();const q=input.value.trim();if(!q||busy)return;
  const current=++ticket;const layout=q.match(/\b(herringbone|chevron|straight|staggered|grid)\b/i)?.[1].toLowerCase();if(layout&&!https(q))preferred=layout;
  const query=https(q)?q:q.replace(/\b(?:herringbone|chevron|straight|staggered|grid)(?:\s+lay(?:out)?)?\b/gi,'').trim();
  const rows=catalogSearch(query,{kind:'floor'}).filter(p=>!layout||floorPatternOptions(p).includes(layout));
  $('floor-last-query').textContent=q;cards(rows);
  if(rows.length){input.value='';tell(`${rows.length} matching ${rows.length===1?'product':'products'}. Prices are snapshots, not quotes.`);return;}
  tell('Looking up retailer pages…');
  try{
   const src=https(q), request=src?`product?url=${encodeURIComponent(src)}`:`search?q=${encodeURIComponent(q.slice(0,180))}`;
   const response=await fetch(`${SHOP_API}/${request}`,{credentials:'omit',signal:AbortSignal.timeout(10000)});
   if(!response.ok)throw Error();const data=await response.json();if(ticket!==current)return;
   const found=(src?[data.product]:data.products??[]).filter(p=>p?.name&&https(p.url)&&/\b(flooring|floor tile|hardwood|plank|porcelain)\b/i.test(p.name)&&!/\b(sample|swatch|trim|moulding|molding)\b/i.test(p.name));
   cards(found.map(p=>({...p,kind:'reference'})));if(input.value.trim()===q)input.value='';
   tell(found.length?'Retailer references found. No verified products match all of those details.':'No matches. Try white oak plank, concrete-look porcelain or a product link.');
  }catch{if(ticket===current)tell('No verified match. Live retailer lookup is unavailable. Try white oak plank or concrete look porcelain.');}
 };
 cards(catalogSearch('',{kind:'floor'}));
 return {view,render,selection:()=>selection.slice(),restore:keys=>setSelection(keys,false),valid:key=>byKey.has(key)};
}
