import {colorValue} from './design-request.js';
import {money,totals} from './estimate.js';

const colors={coral:'#ff7f50',gold:'#ffd700',purple:'#8051b8',pink:'#ea8eb4'};
const color=s=>Object.hasOwn(colors,s)?colors[s]:/^#[\da-f]{6}$|^(white|black|navy|blue|green|red|cream|gray|grey|beige|brown|sage|walnut)$/.test(s)?colorValue(s):null;
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
export function interpretPointTalk(text,palette,bloom=false){
 const raw=text.toLowerCase().trim().replace(/[.!?]+$/,'');
 const paint=raw.match(/^(?:make|paint|recolou?r|change|finish) (?:this|that|these|them|it|the bloom)(?: (?:in|to|with))? (.+)$/);
 if(bloom){
  const names=paint?.[1].split(/\s+and\s+|,\s*/);
  if(names?.length<=4&&names.every(color))return {kind:'bloom',names,colors:names.map(color)};
  throw Error('Try “make it coral and cream” to recolor this Bloom idea.');
 }
 if(paint){
  const name=paint[1], key=Object.keys(palette).find(k=>k!=='custom'&&(palette[k][0].toLowerCase()===name||k===name&&k!=='white'));
  if(key&&!raw.startsWith('paint '))return {kind:'finish',finish:key,label:palette[key][0]};
  if(color(name))return {kind:'finish',color:color(name),label:name[0].toUpperCase()+name.slice(1)};
  if(key)return {kind:'finish',finish:key,label:palette[key][0]};
 }
 if(/^(remove|delete) (this|it|that|these|them|the selection)$/.test(raw))return {kind:'delete',label:'Remove'};
 const move=raw.match(/^move (?:this|it|these|them|that) (\d+(?:\.\d+)?)\s*(feet|foot|ft|inches|inch|in|′|″) (left|right|forward|back|up|down)$/);
 if(move){const inches=+move[1]*(/feet|foot|ft|′/.test(move[2])?12:1);if(inches>0&&inches<=600)return {kind:'move',inches,dir:move[3],label:`Move ${inches} in ${move[3]}`};}
 throw Error('Try “make this walnut”, “paint these sage”, “move it 2 feet left”, or “remove this”.');
}

export function pointTalkCost(before,after,affected=[]){
 const prior=new Map(before.map(row=>[row.id,row]));
 const missing=after.filter(row=>row.incomplete&&(affected.includes(row.id)||JSON.stringify(row)!==JSON.stringify(prior.get(row.id)))).length;
 const total=totals(after).total, delta=money(total-totals(before).total);
 const signed=`${delta>0?'+':delta<0?'−':''}${usd.format(Math.abs(delta))}`;
 if(missing)return `Price unknown — ${missing} ${missing===1?'item':'items'} not priced${delta?` · ${signed} known change`:''}`;
 return `${signed} · ${after.some(row=>row.incomplete)?'known total':'total'} ${usd.format(total)} after apply`;
}

export function wirePointTalk({$,palette,selection,removeSubject,clearSelection,highlight,frameSelection,plan,preview,commit,revision,undo,estimate,bloom}){
 const panel=$('point-talk'), input=$('pt-input'), mic=$('pt-mic'), feedback=$('pt-status'), targets=$('pt-targets');
 const entry=document.querySelector('nav [data-tab="ace"]'), compare=$('pt-compare'), review=$('pt-review'), previewButton=$('pt-preview');
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 let subject=[], bloomMode=false, proposal=null, receipt=null, voice=null, previousEntryState;
 mic.hidden=!Speech;
 const say=t=>feedback.textContent=t;
 const key=s=>JSON.stringify(s);
 const current=()=>bloomMode?bloom.subject():selection();
 function stopVoice(){const active=voice;voice=null;mic.textContent='Speak';if(active){active.onresult=active.onerror=active.onend=null;try{active.abort();}catch{}}}
 function cancel(){if(!proposal)return;proposal=null;preview(null);review.hidden=true;previewButton.disabled=!subject.length;}
 function paintTargets(){$('pt-clear').hidden=bloomMode||subject.length<2;targets.replaceChildren(...subject.map(s=>{
  const chip=document.createElement(bloomMode?'span':'button'), name=document.createElement('span');chip.className='pt-chip';name.textContent=s.name;chip.append(name);
  if(!bloomMode){
   chip.type='button';chip.setAttribute('aria-label',`Remove ${s.name} from selection`);
   const cross=document.createElement('b');cross.textContent='×';cross.setAttribute('aria-hidden','true');chip.append(cross);
   const flash=()=>highlight(s.id,chip.matches(':hover,:focus'));
   for(const event of ['pointerenter','pointerleave','focus','blur'])chip.addEventListener(event,flash);
   chip.onclick=()=>{removeSubject(s.id);(targets.querySelector('button')||$('pt-close')).focus({preventScroll:true});};
  }
  return chip;
 }));}
 function refresh(){if(panel.hidden)return;const next=current();if(key(next)===key(subject))return;
  cancel();stopVoice();subject=next;input.value='';paintTargets();say(next.length?'':'Select something in the 3D view to start.');previewButton.disabled=!next.length;mic.disabled=!next.length;
 }
 function open(useBloom=false){
  if(!panel.hidden&&bloomMode===useBloom)return;
  cancel();stopVoice();bloomMode=useBloom;subject=current();input.value='';paintTargets();
  if(panel.hidden)previousEntryState=entry.getAttribute('aria-pressed');
  panel.hidden=false;entry.setAttribute('aria-pressed','true');receipt=null;$('pt-undo').hidden=true;previewButton.disabled=!subject.length;mic.disabled=!subject.length;
  say(subject.length?'':'Select something in the 3D view to start.');
  if(!useBloom){$('selection-tools').scrollIntoView({block:'start'});frameSelection();}
  if(!matchMedia('(pointer:coarse)').matches)input.focus({preventScroll:true});
 }
 function close(){if(panel.hidden)return;cancel();stopVoice();panel.hidden=true;entry.setAttribute('aria-pressed',previousEntryState);document.body.style.removeProperty('--pt-height');}
 function setCompare(before){compare.setAttribute('aria-pressed',String(before));compare.textContent=before?'Show after':'Show before';compare.setAttribute('aria-label',compare.textContent);}
 compare.onclick=()=>{
  if(!proposal?.staged.bloom)return;
  const before=compare.getAttribute('aria-pressed')==='false';
  try{preview(before?null:proposal.staged);setCompare(before);}catch(error){cancel();say(error.message);}
 };
 input.addEventListener('input',()=>{cancel();say('');});
 $('pt-form').onsubmit=e=>{e.preventDefault();refresh();stopVoice();if(proposal||!subject.length||!input.value.trim())return;
  try{const request=interpretPointTalk(input.value,palette,bloomMode), staged=plan(request,subject);
   proposal={staged,revision:revision(),subject:key(subject)};
   $('pt-summary').textContent=staged.summary;
   $('pt-cost').textContent=staged.bloom?'Colours only · not part of the design budget':pointTalkCost(estimate(),estimate(staged.state),staged.costIds);
   compare.hidden=!staged.bloom;setCompare(false);
   preview(staged);review.hidden=false;previewButton.disabled=true;say('');$('pt-apply').focus({preventScroll:true});
  }catch(error){cancel();say(error.message);}
 };
 $('pt-cancel').onclick=()=>{cancel();say('Preview discarded.');previewButton.focus({preventScroll:true});};
 $('pt-apply').onclick=()=>{const p=proposal;if(!p)return;cancel();stopVoice();
  if(p.revision!==revision()||p.subject!==key(current())){refresh();say('The selection or design changed. Preview it again.');return;}
  try{receipt=commit(p.staged);subject=current();paintTargets();input.value='';$('pt-undo').hidden=false;previewButton.disabled=!subject.length;mic.disabled=!subject.length;say(`Applied${receipt.saved===false?' · Browser save unavailable':''}`);$('pt-undo').focus({preventScroll:true});}
  catch(error){say(error.message);}
 };
 $('pt-undo').onclick=()=>{cancel();stopVoice();const ok=receipt&&undo(receipt);$('pt-undo').hidden=true;receipt=null;refresh();say(ok?'Undid the change.':'The design has changed. Use History for earlier edits.');};
 $('pt-clear').onclick=()=>{clearSelection();$('pt-close').focus({preventScroll:true});};
 $('pt-close').onclick=()=>{close();const button=$(bloomMode?'bl-tell-ace':'point-talk-open');(button.getClientRects().length?button:entry).focus({preventScroll:true});};
 mic.onclick=()=>{
  if(voice){try{voice.stop();}catch{stopVoice();}return;}
  cancel();
  const id=key(subject), r=new Speech();voice=r;r.lang='en-US';r.interimResults=false;r.continuous=false;
  let heard=false;
  r.onresult=e=>{if(voice!==r||id!==key(current()))return;const transcript=e.results[e.resultIndex??0]?.[0]?.transcript?.trim();if(!transcript)return;heard=true;input.value=transcript.slice(0,input.maxLength);say('Review what we heard, then preview.');};
  r.onerror=()=>{if(voice!==r)return;stopVoice();say('Could not hear you. Check microphone permission or type the edit.');};
  r.onend=()=>{if(voice!==r)return;stopVoice();if(!heard)say('No words heard. Try again or type the edit.');};
  try{r.start();mic.textContent='Stop';say('Listening…');}catch{stopVoice();say('Microphone unavailable. Type the edit instead.');}
 };
 document.addEventListener('pointerdown',e=>{if(!panel.hidden&&!panel.contains(e.target)){cancel();stopVoice();}},true);
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();if(proposal)$('pt-cancel').click();else $('pt-close').click();}});
 const viewport=window.visualViewport;
 viewport?.addEventListener('resize',()=>{const focused=panel.contains(document.activeElement);document.body.style.setProperty('--pt-height',!panel.hidden&&focused&&viewport.scale===1?`${viewport.height}px`:'100dvh');});
 panel.addEventListener('focusout',()=>queueMicrotask(()=>{if(!panel.contains(document.activeElement))document.body.style.removeProperty('--pt-height');}));
 return {open,close,refresh,cancel};
}
