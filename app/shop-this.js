import {catalogSearch} from './shop-catalog.js';
import {calculate,money,RATES,totals} from './estimate.js';
import {drawFloorPattern} from './floor-pattern.js';

const shades={'HD-LWD7575-003':'#c8a986','HD-LWD7575-004':'#a9896c',NDIMGRA1224:'#575652','101019073':'#a5a39e'};
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format;
const number=new Intl.NumberFormat('en-US',{maximumFractionDigits:1}).format;
export const catalogFloor=p=>p?.kind==='floor'&&Object.hasOwn(shades,p.id);
export const floorOffer=p=>({price:p.casePrice,coverage:p.coverage,minCases:p.minCases??0,checked:p.checked_at});
export const catalogFloorURL=p=>p.url+'#designease-floor-swatch';
// Representative, generated swatches: no remote product imagery or loopback service.
export function catalogFloorTexture(p){
 const c=document.createElement('canvas');c.width=256;c.height=64;
 const ctx=c.getContext('2d');ctx.fillStyle=shades[p.id];ctx.fillRect(0,0,256,64);
 for(let y=0;y<64;y++){
  ctx.strokeStyle=y%3?'#ffffff15':'#211a171f';ctx.beginPath();ctx.moveTo(0,y);
  for(let x=0;x<=256;x+=4)ctx.lineTo(x,y+Math.sin(x/33+y*.28)*(p.tile?1:3));ctx.stroke();
 }
 return drawFloorPattern(c,{...p,grainCrop:[0,0,1,1]});
}
export function floorScenario(before,after){
 const a=totals(before),b=totals(after);
 return {before:a.total,after:b.total,delta:money(b.total-a.total),unknown:b.incomplete};
}
export function shopThisQuery(raw,hasFloor){
 const text=raw.trim().replace(/[.!?]+$/,'');
 if(/^shop (?:this|selected)(?: (?:room )?floor)?$/i.test(text))return '';
 if(!/^(?:find|shop|search|show)\b/i.test(text)||text.includes('://'))return null;
 if(!/\b(?:floors?|flooring|planks?|porcelain|hardwood)\b/i.test(text)&&!(hasFloor&&/\b(?:oak|tile|wood)\b/i.test(text)))return null;
 return text.replace(/^(?:find|shop|search|show)(?: me)?(?: for)?\s*/i,'').replace(/\bfor (?:this|the selected)(?: room)?(?: floor)?\b/gi,'').trim();
}
export function wireShopThis({$,target,stage,preview,commit,undo,revision,tax,boundary}){
 const panel=$('shop-this'),openButton=$('shop-this-open'),query=$('shop-this-query'),results=$('shop-this-results'),review=$('shop-this-review'),apply=$('shop-this-apply'),status=$('shop-this-status');
 let room, proposal, receipt, shown=false, launcher;
 const say=s=>{status.textContent=s;};
 const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
 function clear(){if(shown)preview(null);shown=false;proposal=null;review.hidden=true;results.hidden=false;}
 function close(focus=false){clear();if(room){boundary(null);views.setAttribute('aria-expanded','false');}room=null;receipt=null;panel.hidden=true;$('shop-this-undo').hidden=true;if(focus)(launcher?.getClientRects().length?launcher:openButton).focus({preventScroll:true});}
 function refresh(){const next=target();openButton.hidden=!next;if(room&&next?.id!==room.id)close();}
 function invalidate(){if(proposal){clear();say('The design changed. Preview the floor again.');} if(receipt&&receipt.token!==revision()){$('shop-this-undo').hidden=true;receipt=null;}}
 function search(){
  clear();say('');const q=query.value.trim();
  const ambiguous=/\b(installed|delivery|labor|stock)\b/i.test(q)||(/\$/.test(q)&&!/(?:\/|\bper\s+)\s*(?:sq\.?\s*ft\.?|square foot|case|box)\b/i.test(q));
  const options=ambiguous?[]:catalogSearch(q,{kind:'floor'}).filter(catalogFloor);
  results.replaceChildren(...options.map(p=>{
   const row=el('article',''), info=el('div',''), chip=el('span',''), name=el('strong',p.name);
   chip.className='shop-this-chip';chip.style.backgroundColor=shades[p.id];chip.setAttribute('aria-hidden','true');
   const order=calculate({qty:room.area,waste:10,coverage:p.coverage,minCases:p.minCases,price:p.casePrice,laborQty:0,rate:null},0);
   info.append(name,el('span',`${order.buyQty} ${order.buyQty===1?'case':'cases'} · ${usd(order.material)} materials`));
   const button=el('button','Preview');button.type='button';button.setAttribute('aria-label',`Preview ${p.name}`);button.onclick=()=>choose(p);
   row.append(chip,info,button);return row;
  }));
  if(!options.length)say(ambiguous?'Catalog filters use material price per sq ft or per case. Try “oak under $6/sq ft”.':'No catalog matches. Try white oak, porcelain, or clear your search.');
 }
 function choose(p){
  try{
   clear();const next=stage(room,p);if(!next)throw Error('This finish is already applied to the selected floor.');
   const {scenario:s,order}=next, signed=n=>`${n<0?'−':'+'}${usd(Math.abs(n))}`;
   proposal={...next,token:revision(),p};preview(proposal);shown=true;
   $('shop-this-name').textContent=p.name;
   $('shop-this-cost').textContent=`${order.buyQty} ${order.buyQty===1?'case':'cases'} × ${usd(order.price)} = ${usd(order.material)} materials · ${p.coverage} sq ft/case · 10% waste`;
   $('budget-shop-preview').textContent=`If applied ${usd(s.after)} · ${signed(s.delta)}${s.unknown?' priced only':''} · now ${usd(s.before)}, not applied`;
   $('shop-this-breakdown').textContent=`Change: ${signed(next.changes[0])} materials · ${p.tile?'labor not priced':`${signed(next.changes[1])} labor`} · ${signed(next.changes[2])} tax`;
   $('shop-this-assumptions').textContent=`${p.tile?'Installation not priced':`Installation benchmark ${usd(RATES.floor[3])}/sq ft`} · ${tax()}% materials tax. Room area shown rounded. Estimate accounts for shared cases and existing settings. Delivery and removal excluded. Representative finish. Applies to design only; no purchase.`;
   const link=$('shop-this-source');link.href=p.url;link.textContent=`${p.retailer} ↗ · Checked ${p.checked_at}`;
   $('shop-this-current').setAttribute('aria-pressed','false');$('shop-this-preview').setAttribute('aria-pressed','true');
   review.hidden=false;results.hidden=true;
   apply.textContent=next.incomplete?'Apply with price unknown':'Apply to floor';
   say('');$('shop-this-view-state').textContent='Preview · not applied';panel.parentElement.scrollTop=0;$('shop-this-name').focus({preventScroll:true});
  }catch(error){clear();say(error.message);}
 }
 function compare(show){if(!proposal||shown===show)return;preview(show?proposal:null);shown=show;$('shop-this-view-state').textContent=show?'Preview · not applied':'Current finish · preview ready';$('shop-this-current').setAttribute('aria-pressed',String(!show));$('shop-this-preview').setAttribute('aria-pressed',String(show));}
 $('shop-this-current').onclick=()=>compare(false);$('shop-this-preview').onclick=()=>compare(true);
 $('shop-this-discard').onclick=()=>{const id=proposal?.p.id;clear();say('Preview discarded.');const buttons=[...results.querySelectorAll('button')];(buttons.find(b=>b.getAttribute('aria-label')===`Preview ${catalogSearch(id??'',{kind:'floor'})[0]?.name}`)??query).focus();};
 const views=$('shop-view-controls');
 views.onclick=()=>views.setAttribute('aria-expanded',String(views.getAttribute('aria-expanded')!=='true'));
 $('shop-this-close').onclick=()=>close(true);
 $('shop-this-form').onsubmit=e=>{e.preventDefault();search();};query.addEventListener('input',search);
 apply.onclick=()=>{
  if(!proposal)return;
  const next=proposal;
  if(target()?.id!==room?.id||next.token!==revision()){clear();say('The selection or design changed. Preview again.');return;}
  clear();
  try{receipt=commit(next);search();panel.parentElement.scrollTop=0;say(`Applied ${next.p.name} to ${room.name}.`);$('shop-this-undo').hidden=false;$('shop-this-undo').focus({preventScroll:true});}
  catch(error){say(error.message);}
 };
 $('shop-this-undo').onclick=()=>{
  if(!receipt)return;
  if(undo(receipt)){receipt=null;$('shop-this-undo').hidden=true;search();panel.parentElement.scrollTop=0;say('Undid the floor change.');$('shop-this-close').focus({preventScroll:true});}
  else say('Could not undo here. Check browser storage or use History.');
 };
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();if(proposal)$('shop-this-discard').click();else close(true);}});
 function open(text='',opener=document.activeElement){
  const current=target();if(!current)return false;
  close();room=current;launcher=opener;panel.hidden=false;query.value=text;boundary(current);
  $('shop-this-target').textContent=`${room.name} · ${number(room.area)} sq ft`;
  search();panel.closest('.workspace').scrollTop=0;panel.parentElement.scrollTop=0;$('shop-this-heading').focus({preventScroll:true});return true;
 }
 return {open,close,refresh,invalidate};
}
