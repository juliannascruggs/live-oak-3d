import {catalogSearch} from './shop-catalog.js';
import {SHOP_API,floorEstimate,shopLines} from './shop-scene.js';
import {roomKey} from './design-surfaces.js';

const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const ft=new Intl.NumberFormat('en-US',{maximumFractionDigits:1});
const summary=e=>`${ft.format(e.area)} sq ft · ${Math.round(e.waste*100)}% waste → ${ft.format(e.orderArea)} sq ft · ${e.boxes} ${e.boxes===1?'case':'cases'} · ${usd.format(e.cost)} materials`;
const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text??''});
const link=(label,href)=>Object.assign(el('a',label),{href,target:'_blank',rel:'noopener noreferrer'});
const https=value=>{try {const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password?u.href:null;} catch{return null;}};
export function wireShop({$,rooms,design,tab,status,applyRange,applyFloor,scale}){
 const list=$('shop-results'), output=$('shop-action'), controls=$('shop-room-controls');
 let token=0,current=[],busy=false;
 function selectedRooms(){return [...$('shop-rooms').querySelectorAll('input:checked')].map(input=>rooms.find(r=>roomKey(r)===input.value));}
 function say(text){output.textContent=text;status(text.startsWith("Installed")?"Range replaced · see Shop for fit notes.":text.startsWith("Applied")?"Flooring applied · see Shop for material cost.":"Check Shop for details.");}
 function refresh(){
  const lines=shopLines(design(),rooms);
  $('shop-applied').hidden=!lines.length;
  $('shop-lines').replaceChildren(...lines.map(r=>el('li',`${r.product.brand} ${r.product.name}: ${r.rooms?`${r.rooms.join(', ')} · ${summary(r)}`:`${usd.format(r.cost)} MSRP`}`)));
  $('shop-scale').hidden=!lines.some(l=>l.rooms);
 }
 function update(){const selected=selectedRooms();for(const [i,p] of current.entries())if(p.kind==='floor'){
  const card=list.children[i];card.querySelector('.shop-quantity').textContent=selected.length?summary(floorEstimate(p,selected)):'Select rooms to estimate materials.';
  card.querySelector('button').disabled=!selected.length||busy;
 }}
 for(const room of rooms.filter(r=>!/^stairs?$/i.test(r.name))){
  const label=el('label');label.append(Object.assign(el('input'),{type:'checkbox',value:roomKey(room),onchange:update}),document.createTextNode(`${room.name} · ${room.level?`Floor ${room.level+1}`:'Ground floor'}`));$('shop-rooms').append(label);
 }
 function cards(rows){current=rows;controls.hidden=!rows.some(p=>p.kind==='floor');
  list.replaceChildren(...rows.map(p=>{
   const card=el('article');card.dataset.product=p.id??'';const images=(p.images??[]).map(https).filter(Boolean);
   if(images.length){const img=Object.assign(el('img'),{alt:`${p.brand??''} ${p.name}`,referrerPolicy:'no-referrer'});const sources=images.flatMap(u=>location.hostname==='127.0.0.1'||location.hostname==='localhost'?[`${SHOP_API}/photo?url=${encodeURIComponent(u)}`,u]:[u]);img.onerror=()=>{if(sources.length)img.src=sources.shift();else img.remove();};img.src=sources.shift();card.append(img);}
   card.append(el('h3',`${p.brand&&!p.name.startsWith(p.brand)?p.brand+' ':''}${p.name}`));
   const meta=el('small',[p.id,p.retailer,`Checked ${p.checked_at}`].filter(Boolean).join(' · '));card.append(meta);
   const dims=p.kind==='floor'?`${p.w}″ W × ${p.variableLength?'up to ':''}${p.l}″ L · ${p.h}″ thick · ${p.finish}`:p.w&&p.d&&p.h?`${p.w}″ W × ${p.d}″ D × ${p.h}″ H`:'';
   if(dims)card.append(el('div',dims));
   const price=Number.isFinite(p.price)?`${usd.format(p.price)}${p.unit==='sq ft'?' / sq ft':p.priceKind?' '+p.priceKind:''}`:'Price not verified';
   card.append(el('strong',p.kind==='floor'?`${price} · ${usd.format(p.casePrice)} / case`:price));
   const refs=el('div');if(https(p.url))refs.append(link(p.priceKind==='MSRP'?'Wolf pricing ↗':'Product source ↗',p.url));if(https(p.retailerUrl))refs.append(link('Abt ↗',p.retailerUrl));if(https(p.specUrl))refs.append(link('Specs ↗',p.specUrl));if(https(p.imageSource))refs.append(link('Photo ↗',p.imageSource));card.append(refs);
   if(p.kind==='range'||p.kind==='floor'){
    if(p.kind==='floor'){const q=el('div');q.className='shop-quantity';card.append(q);}
    const b=el('button',p.kind==='range'?'Replace range':'Apply to selected rooms');b.type='button';b.className='primary';
    b.onclick=async()=>{if(busy)return;busy=true;b.disabled=true;update();try{say(p.kind==='range'?applyRange(p):await applyFloor(p,selectedRooms()));refresh();}catch(e){say(e.message||'Could not apply this product.');}finally{busy=false;b.disabled=false;update();}};card.append(b);
   }else card.append(el('small','Reference only · fit, material and price must be verified before applying.'));
   return card;
  }));update();
 }
 async function search(text){
  if(busy)return;
  const q=text.trim().slice(0,1500), ticket=++token, known=catalogSearch(q);
  cards(known);output.textContent='';
  $('shop-found').textContent=known.length?`${known.length} ${q?'matches in the':'products in the'} verified catalog.`:'No verified catalog matches. Looking up retailer pages…';
  if(!q||known.length)return;
  try{
   const product=https(q),res=await fetch(`${SHOP_API}/${product?'product?url=':'search?q='}${encodeURIComponent(q)}`,{credentials:'omit',signal:AbortSignal.timeout(12000)});
   if(!res.ok)throw Error('Lookup failed');const data=await res.json();if(ticket!==token)return;
   const rows=(product?[data.product]:data.products??[]).filter(p=>p?.name&&https(p.url));cards(rows);
   $('shop-found').textContent=rows.length?`${rows.length} retailer references.`:'No product pages returned usable details. Try a model number or paste a product link.';
  }catch(e){if(ticket===token)$('shop-found').textContent='Live lookup is unavailable. Try “Wolf 36 inch dual fuel range” or “white oak flooring” in the verified catalog.';}
 }
 $('shop-form').onsubmit=e=>{e.preventDefault();search($('shop-query').value);};
 for(const b of $('shop-examples').querySelectorAll('button'))b.onclick=()=>open(b.dataset.query);
 $('shop-scale').onclick=()=>{const r=rooms.find(r=>design().scoped[`floors/${roomKey(r)}`]?.shopId);if(r)scale(r);};
 function open(text){tab('shop');$('shop-query').value=text;void search(text);}
 cards(catalogSearch(''));$('shop-found').textContent='Verified catalog · prices are snapshots, not quotes.';
 return {open,refresh};
}
export const shopIntent=text=>/^(?:\s*)(?:find|shop|search|show|buy|add|replace)\b/i.test(text)&&!text.includes('://')&&(/\bwolf\b.*\brange\b|\brange\b.*\bwolf\b/i.test(text)||/\b(?:white oak|wood|hardwood|wide plank)\b.*\b(?:floors?|flooring|planks?)\b/i.test(text));
