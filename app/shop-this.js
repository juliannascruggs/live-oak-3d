import {catalogSearch,shopProduct} from './shop-catalog.js';
import {counterFit,counterEstimate} from './counter-shop.js';
import {calculate,money,RATES,totals} from './estimate.js';
import {drawFloorPattern} from './floor-pattern.js';

const shades={'HD-LWD7575-003':'#c8a986','HD-LWD7575-004':'#a9896c',NDIMGRA1224:'#575652','101019073':'#a5a39e'};
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format;
const signed=n=>`${n<0?'−':'+'}${usd(Math.abs(n))}`;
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
 return {before:a.total,after:b.total,delta:money(b.total-a.total),unknown:b.incomplete,beforeUnknown:a.incomplete};
}
export function shopThisQuery(raw,hasTarget,kind){
 const text=raw.trim().replace(/[.!?]+$/,'');
 if(/^shop (?:this|selected)(?: (?:room )?floor| countertop)?$/i.test(text))return '';
 if(!/^(?:find|shop|search|show)\b/i.test(text)||text.includes('://'))return null;
 if(!/\b(?:floors?|flooring|planks?|porcelain|hardwood|countertops?|worktops?)\b/i.test(text)&&!(hasTarget&&(kind==='counter'?/\b(?:quartz(?:ite)?|marble|butcher block)\b/i:/\b(?:oak|tile|wood)\b/i).test(text)))return null;
 return text.replace(/^(?:find|shop|search|show)(?: me)?(?: for)?\s*/i,'').replace(/\bfor (?:this|the selected)(?: room)?(?: floor| countertop)?\b/gi,'').trim();
}
export function wireShopThis({$,target,stage,preview,commit,undo,revision,tax,boundary,appliedProduct}){
 const panel=$('shop-this'),openButton=$('shop-this-open'),query=$('shop-this-query'),results=$('shop-this-results'),review=$('shop-this-review'),apply=$('shop-this-apply'),status=$('shop-this-status');
 const compareGroup=$('shop-this-compare'),details=$('shop-this-details'),compareSlot=$('shop-this-compare-slot'),modelLabel=$('shop-model-disclosure');
 const browse=$('shop-this-browse'), catalogHint=$('shop-this-catalog-hint'),closeButton=$('shop-this-close'),undoButton=$('shop-this-undo');
 let room, proposal, receipt, shown=false, launcher;
 function disclosure(){
  modelLabel.hidden=!(room&&(shown||appliedProduct(room)));
  $('shop-counter-scroll').hidden=!(counter()&&review.hidden&&browse.hidden&&results.childElementCount>0);
  modelLabel.textContent=counter()?'Representative color — not the exact stone':'Representative finish';
  if(counter()&&!modelLabel.hidden){
   const item=shown?proposal.p:catalogSearch('',{kind:'counter'}).find(p=>p.url===committed());
   if(item)modelLabel.append(el('span',`${shown?'Preview':'Applied'}: ${item.name}`));
  }
 }
 function committed(){return room&&appliedProduct(room);}
 function receiptText(){
  if(!counter()||!committed())return '';
  const url=committed(), p=catalogSearch('',{kind:'counter'}).find(p=>p.url===url);
  return p?`In estimate: ${p.name}${p.price==null?' · Quote needed':''}`:'';
 }
 const counter=()=>room?.kind==='counter',noun=()=>counter()?'countertop':'floor';
 const counterCost=(p,order)=>order.material==null?'Quote needed · not in subtotal':`${p.unit==='ea'?'1 piece':`${order.buyQty.toFixed(2)} sq ft`} × ${usd(order.price)}${p.unit==='ea'?' / piece':' / sq ft'} = ${usd(order.material)} before tax${p.installed?' · standard install included':' · install not priced'}`;
 const say=(s,scenario,options)=>{status.textContent=s;if(scenario)showPrice(status,scenario,options);};
 function showPrice(node,{after,delta,unknown},{undone=false,quote=false}={}){
  const lines=[];
  if(!undone)lines.push(quote&&delta===0?'Adds: quote needed':delta<0?`Saves ${signed(delta)}`:`Adds ${signed(delta)}`);
  lines.push(unknown&&after===0?'New total: nothing priced yet':`New total ${usd(after)}${unknown?' (priced items only)':''}`);
  node.append(...lines.map(line=>Object.assign(el('span',line),{className:'shop-price-line'})));
 }

 const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
 function clear(){browse.hidden=true;if(shown)preview(null);shown=false;proposal=null;review.hidden=true;results.hidden=false;setExit();disclosure();}
 function setExit(){closeButton.textContent=counter()&&!review.hidden?'Close & discard preview':'Close shop';if(!counter())closeButton.textContent='Close';}
 function close(focus=false){clear();if(room){boundary(null);views.setAttribute('aria-expanded','false');}room=null;receipt=null;panel.hidden=true;undoButton.hidden=true;disclosure();$('shop-applied-label').hidden=true;if(focus)(launcher?.getClientRects().length?launcher:openButton).focus({preventScroll:true});}
 function refresh(){const next=target();openButton.hidden=!next;if(room&&next?.id!==room.id)close();}
 function invalidate(){if(proposal){clear();say('The design changed. Preview again.');} if(receipt&&receipt.token!==revision()){$('shop-this-undo').hidden=true;receipt=null;}}
 function search(){
  clear();say(receiptText());const q=query.value.trim();
  const ambiguous=/\b(installed|delivery|labor|stock)\b/i.test(q)||(/\$/.test(q)&&!/(?:\/|\bper\s+)\s*(?:sq\.?\s*ft\.?|square foot|case|box)\b/i.test(q));
  const options=ambiguous?[]:counter()?catalogSearch(q,{kind:'counter'}).filter(p=>!q.includes('$')||p.unit==='sq ft'&&Number.isFinite(p.price)):catalogSearch(q,{kind:'floor'}).filter(catalogFloor);
  results.replaceChildren(...options.map(p=>{
   const row=el('article',''), info=el('div',''), chip=el('span',''), name=el('strong',p.name);
   chip.className='shop-this-chip';chip.style.backgroundColor=counter()?p.color:shades[p.id];chip.setAttribute('aria-hidden','true');
   const order=calculate(counter()?counterEstimate(p,room):{qty:room.area,waste:10,coverage:p.coverage,minCases:p.minCases,price:p.casePrice,laborQty:0,rate:null},0);
   const fits=!counter()||counterFit(p,room);
   info.append(name,el('span',fits?(counter()?counterCost(p,order):`${order.buyQty} ${order.buyQty===1?'case':'cases'} · ${usd(order.material)} materials`):'Piece does not fit modeled dimensions'));
   const button=el('button',counter()&&committed()===p.url?'Applied':'Preview');button.type='button';button.disabled=!fits||button.textContent==='Applied';button.setAttribute('aria-label',`${button.textContent} ${p.name}`);button.onclick=()=>choose(p);
   row.append(chip,info,button);return row;
  }));
  disclosure();
  if(!options.length)say(counter()?(ambiguous?'Use a listed price per sq ft, e.g. “quartz under $80/sq ft”.':'No catalog matches. Try quartz, marble or clear your search.'):ambiguous?'Catalog filters use material price per sq ft or per case. Try “oak under $6/sq ft”.':'No catalog matches. Try white oak, porcelain, or clear your search.');
 }
 function choose(p){
  try{
   clear();if(counter()&&!counterFit(p,room))return;const next=stage(room,p);if(!next)throw Error(`This finish is already applied to the selected ${noun()}.`);
   const {scenario:s,order}=next;
   proposal={...next,token:revision(),p};preview(proposal);shown=true;
   $('shop-this-name').textContent=p.name;
   $('shop-this-cost').textContent=counter()?counterCost(p,order):`${order.buyQty} ${order.buyQty===1?'case':'cases'} × ${usd(order.price)} = ${usd(order.material)} materials · ${p.coverage} sq ft/case · 10% waste`;
   const price=$('budget-shop-preview');price.replaceChildren();showPrice(price,s,{quote:order.material==null});
   $('shop-this-breakdown').textContent=counter()?(order.material==null?'Get a quote from the supplier. No purchase.':`${usd(order.material)} listed cost + ${usd(order.salesTax)} estimated tax${order.labor?' + '+usd(order.labor)+' labor':''}. No purchase.`):`Change: ${signed(next.changes[0])} materials · ${p.tile?'labor not priced':`${signed(next.changes[1])} labor`} · ${signed(next.changes[2])} tax`;
   $('shop-this-assumptions').textContent=counter()?`${tax()}% estimated tax on listed price. Modeled top only, not waterfall ends. Confirm cutouts, seams, support, delivery and extras with the fabricator. No builder allowance in this estimate.`:`${p.tile?'Installation not priced':`Installation benchmark ${usd(RATES.floor[3])}/sq ft`} · ${tax()}% materials tax. Room area shown rounded. Estimate accounts for shared cases and existing settings. Delivery and removal excluded. Representative finish. Applies to design only; no purchase.`;
   const link=$('shop-this-source');link.href=p.url;link.textContent=`${p.retailer} ↗ · Checked ${p.checked_at}`;
   $('shop-this-current').setAttribute('aria-pressed','false');$('shop-this-preview').setAttribute('aria-pressed','true');
   review.hidden=false;results.hidden=true;setExit();disclosure();
   apply.textContent=next.incomplete?'Apply with price unknown':counter()?'Apply to estimate':`Apply to ${noun()}`;
   say('');$('shop-this-view-state').textContent='Not applied yet';$('shop-this-specs').open=false;panel.parentElement.scrollTop=0;$('shop-this-name').focus({preventScroll:true});
  }catch(error){clear();say(error.message);}
 }
 function compare(show){if(!proposal||shown===show)return;preview(show?proposal:null);shown=show;disclosure();$('shop-this-view-state').textContent=show?('Not applied yet'):'Viewing current finish · not applied yet';$('shop-this-current').setAttribute('aria-pressed',String(!show));$('shop-this-preview').setAttribute('aria-pressed',String(show));}
 $('shop-this-current').onclick=()=>compare(false);$('shop-this-preview').onclick=()=>compare(true);
 $('shop-this-discard').onclick=()=>{const id=proposal?.p.id;clear();say(receiptText()||'Preview discarded.');const buttons=[...results.querySelectorAll('button')];(buttons.find(b=>b.getAttribute('aria-label')===`Preview ${shopProduct(id)?.name}`)??query).focus();};
 const views=$('shop-view-controls');
 views.onclick=()=>views.setAttribute('aria-expanded',String(views.getAttribute('aria-expanded')!=='true'));
 browse.onclick=()=>{search();query.focus({preventScroll:true});};
 $('shop-this-close').onclick=()=>close(true);
 $('shop-this-form').onsubmit=e=>{e.preventDefault();search();};query.addEventListener('input',search);
 apply.onclick=()=>{
  if(!proposal)return;
  const next=proposal;
  if(target()?.id!==room?.id||next.token!==revision()){clear();say('The selection or design changed. Preview again.');return;}
  clear();
  try{receipt={...commit(next),product:next.p.id,scenario:next.scenario};search();panel.parentElement.scrollTop=0;say(`Applied: ${next.p.name}${next.incomplete?' · pricing incomplete':''}`,next.scenario,{quote:next.order.material==null});$('shop-this-undo').hidden=false;if(counter()){browse.hidden=false;results.hidden=true;disclosure();}$('shop-this-undo').focus({preventScroll:true});}
  catch(error){say(error.message);}
 };
 $('shop-this-undo').onclick=()=>{
  if(!receipt)return;
  const restored={after:receipt.scenario.before,unknown:receipt.scenario.beforeUnknown};
  if(undo(receipt)){receipt=null;$('shop-this-undo').hidden=true;search();panel.parentElement.scrollTop=0;say(`Undid the ${noun()} change.`,restored,{undone:true});$('shop-this-close').focus({preventScroll:true});}
  else say('Could not undo here. Check browser storage or use History.');
 };
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();if(proposal)$('shop-this-discard').click();else close(true);}});
 function open(text='',opener=document.activeElement){
  const current=target();if(!current)return false;
  close();room=current;launcher=opener;panel.hidden=false;query.value=text;boundary(current);
  panel.dataset.kind=noun();
  $('shop-applied-label').hidden=!counter();
  const actions=$('shop-this-review-actions'), breakdown=panel.querySelector('.shop-this-breakdown');
  const cost=$('shop-this-cost'), reason=$('shop-this-breakdown'), disclosure=$('shop-this-specs');
  if(counter()){
   compareSlot.append(compareGroup);$('shop-this-form').before(status.parentElement);
   actions.prepend(apply);breakdown.before(actions);actions.before(reason);
   details.prepend(cost);disclosure.append(details);disclosure.hidden=false;
  }else{
   disclosure.before(details);disclosure.hidden=true;details.before(compareGroup);results.before(status.parentElement);
   breakdown.append(reason,cost);breakdown.before(apply);breakdown.parentElement.after(actions);
  }
  catalogHint.textContent=counter()?'Preview first, then apply to your estimate.':'Catalog snapshots · preview on the model';
  $('shop-this-current').textContent=counter()?'View current':'Current';
  $('shop-this-preview').textContent=counter()?'View preview':'Preview';
  $('shop-this-heading').textContent=`Shop this ${noun()}`;
  $('shop-this-undo').textContent=`Undo ${noun()} change`;
  query.placeholder=counter()?'e.g. white quartz':'e.g. white oak';
  $('shop-this-current').parentElement.setAttribute('aria-label',`Compare ${noun()} finish`);
  $('shop-this-target').textContent=`${room.name} · ${counter()?room.area.toFixed(2):number(room.area)} sq ft`;
  const dims=$('shop-this-dimensions');dims.hidden=!counter();if(counter())dims.textContent=`${number(room.length)}″ × ${number(room.depth)}″ · top only`;
  search();panel.closest('.workspace').scrollTop=0;panel.parentElement.scrollTop=0;$('shop-this-heading').focus({preventScroll:true});return true;
 }
 return {open,close,refresh,invalidate};
}
