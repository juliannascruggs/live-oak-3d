import {parseBloom} from './bloom-language.js';
import {colorValue} from './design-request.js';
import {money,totals} from './estimate.js';

const colors={coral:'#ff7f50',gold:'#ffd700',purple:'#8051b8',pink:'#ea8eb4'};
const color=s=>Object.hasOwn(colors,s)?colors[s]:/^#[\da-f]{6}$|^(white|black|navy|blue|green|red|cream|gray|grey|beige|brown|sage|walnut)$/.test(s)?colorValue(s):null;
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
export function interpretPointTalk(text,palette,bloom=false){
 const raw=text.toLowerCase().trim().replace(/[.!?]+$/,'');
 const paint=raw.match(/^(?:make|paint|recolou?r|change|finish) (?:this|that|these|them|it|the bloom)(?: (?:in|to|with))? (.+)$/);
 if(bloom)return {kind:'bloom',ops:parseBloom(text)};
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
 if(missing)return `This change: price unknown (${missing} ${missing===1?'item':'items'})${delta?` · ${signed} known change`:''}`;
 return `This change: ${signed}`;
}

export function wirePointTalk({$,palette,selection,removeSubject,clearSelection,highlight,highlightPoint,frameSelection,planVoice,shopText,plan,preview,commit,revision,undo,estimate,bloom}){
 const panel=$('point-talk'), input=$('pt-input'), mic=$('pt-mic'), feedback=$('pt-message'), confirmation=$('pt-status'), targets=$('pt-targets');
 const entry=document.querySelector('nav [data-tab="ace"]'), compare=$('pt-compare'), review=$('pt-review'), previewButton=$('pt-preview');
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 const apply=$('pt-apply'), badge=$('pt-view-state');
 const tools=[...$('selected-panel').querySelectorAll('button')];
 const nav=[...document.querySelectorAll('nav button')];
 const sidebar=$('pt-sidebar'), historyList=$('pt-sidebar-history'), records=[];
 let subject=[], bloomMode=false, proposal=null, receipt=null, voice=null, previousNav, previousScroll, launcher, showingBefore=false;
 let lit=null, labelTimer=0, labelFrame=0;
 function clearSpotlight(){clearTimeout(labelTimer);cancelAnimationFrame(labelFrame);highlight(null);lit=null;}
 function spotlight(s){
  clearSpotlight();lit=s.key??s.id;highlight(lit);labelTimer=setTimeout(clearSpotlight,1500);
 }
 function paintSidebar(){
  $('pt-sidebar-title').textContent=bloomMode?'Bloom changes':'Design changes';
  $('pt-sidebar-empty').textContent=bloomMode?'Saved idea changes appear here.':'Design changes you apply appear here.';
  $('pt-sidebar-empty').hidden=records.length>0;
  historyList.replaceChildren(...records.map(r=>{const li=document.createElement('li');li.textContent=`${r.request} — ${r.undone?'Undone':r.bloom?'Idea updated':'Applied'}`;return li;}));
 }

 mic.hidden=!Speech;
 const say=t=>feedback.textContent=t;
 const key=s=>JSON.stringify(s);
 const current=()=>bloomMode?bloom.subject():selection();
 function stopVoice(){const active=voice;voice=null;mic.textContent='Dictate';if(active){active.onresult=active.onerror=active.onend=null;try{active.abort();}catch{}}}
 function paintReview(){
  const pending=!!proposal, dirty=pending&&input.value.trim()!==proposal.request;
  review.hidden=badge.hidden=!pending;
  badge.textContent=pending?'Unapplied preview':'';
  $('pt-draft-hint').textContent=pending&&!dirty?'Preview is up to date. Edit the request to update.':!pending&&!input.value.trim()&&subject.length?(bloomMode?'Try “blush pink fading to ivory” or “warmer lights”. You can also use keyboard dictation.':'Type or dictate a change to enable Preview. It won’t save the edit.'):'';
  previewButton.textContent=pending?'Update preview':'Preview';
  previewButton.disabled=!subject.length||!input.value.trim()||pending&&!dirty;
  confirmation.hidden=$('pt-undo').hidden=pending||!receipt;
  confirmation.textContent=receipt?.message??'';
  const savedBloom=!pending&&!!receipt?.bloom;
  const detail=$('pt-status-detail'), next=$('pt-status-next');
  detail.hidden=next.hidden=!savedBloom;
  detail.textContent=savedBloom?'Saved to this variation only. The house and estimate are unchanged.':'';
  next.textContent='Back to Bloom keeps this change.';
  $('pt-back').hidden=!savedBloom;
  $('pt-selection-title').textContent=bloomMode?'Bloom idea preview':'Selection';
  for(const cross of targets.querySelectorAll('.pt-remove')){
   const label=`Deselect ${cross.dataset.name}${pending?' (discards preview)':''}`;
   cross.setAttribute('aria-label',label);cross.title=label;cross.textContent=pending?'Deselect & clear request':'Deselect';
  }
  input.placeholder=bloomMode?'e.g. blush pink fading to ivory':'e.g. make this marble';
  apply.textContent=bloomMode?'Apply to Bloom':'Apply change';
  $('pt-undo').textContent=bloomMode?'Undo Bloom change':'Undo this change';
  apply.disabled=!!dirty;
  $('pt-close').hidden=pending||savedBloom;
  $('pt-close').textContent=bloomMode?'Back to Bloom':'Close panel';
  $('pt-close-detail').textContent=bloomMode?'Keeps applied changes and returns to Bloom.':'Keeps applied changes and selection; clears any unsent request.';
  $('pt-form').hidden=!!receipt?.bloom&&!pending;
  $('pt-form').querySelector('label').textContent=bloomMode?'What should change?':'Describe a change';
  $('pt-clear').hidden=pending||bloomMode||subject.length<2;
  for(const button of tools)if(button.id!=='rotate')button.disabled=pending;
  compare.setAttribute('aria-pressed',String(!showingBefore));
  $('pt-before').setAttribute('aria-pressed',String(showingBefore));
  $('pt-before').setAttribute('aria-label',bloomMode?'Original Bloom':'Before');
  compare.setAttribute('aria-label',bloomMode?'Preview Bloom':'Preview');
 }
 function cancel(){if(!proposal)return;proposal=null;showingBefore=false;preview(null);paintReview();}
 function paintTargets(){
  clearSpotlight();
  targets.replaceChildren(...subject.map(s=>{
   const chip=document.createElement('span');chip.className='pt-chip';
   if(s.tooltip)chip.title=s.tooltip;
   const name=document.createElement(bloomMode?'span':'button');name.textContent=s.name;chip.append(name);
   if(!bloomMode){
    name.type='button';name.className='pt-locate';name.setAttribute('aria-label',`Locate ${s.name} in the 3D view`);name.onclick=()=>spotlight(s);
    const cross=document.createElement('button');cross.type='button';cross.className='pt-remove';cross.textContent='Deselect';cross.dataset.name=s.name;chip.append(cross);
    chip.addEventListener('pointerenter',e=>{if(e.pointerType!=='touch')spotlight(s);});
    chip.addEventListener('pointerleave',()=>{if(lit===(s.key??s.id)&&!chip.contains(document.activeElement))clearSpotlight();});
    chip.addEventListener('focusin',()=>spotlight(s));
    chip.addEventListener('focusout',e=>{if(lit===s.id&&!chip.contains(e.relatedTarget)&&!chip.matches(':hover'))clearSpotlight();});
    cross.onclick=()=>{const discarded=!!proposal;removeSubject(s);if(discarded)say(subject.length?'Preview discarded.':'Preview discarded. Select something in the 3D view to start.');(targets.querySelector('.pt-locate')||$('pt-close')).focus({preventScroll:true});};
   }
   return chip;
  }));paintSidebar();paintReview();
 }
 function refresh(){if(panel.hidden)return;const next=current();if(key(next)===key(subject))return;
  cancel();stopVoice();subject=next;input.value='';paintTargets();say(next.length?'':'Select something in the 3D view to start.');mic.disabled=!next.length;
 }
 function open(useBloom=false, opener=document.activeElement){
  if(!panel.hidden&&bloomMode===useBloom)return;
  cancel();stopVoice();bloomMode=useBloom;panel.dataset.mode=useBloom?'bloom':'object';receipt=null;subject=current();input.value='';paintTargets();
  bloom.setReview(useBloom);$('pt-bloom-unplaced').hidden=!useBloom;
  if(panel.hidden){previousNav=nav.map(b=>b.getAttribute('aria-pressed'));previousScroll=sidebar.parentElement.scrollTop;launcher=opener;}
  panel.hidden=sidebar.hidden=false;nav.forEach(b=>b.setAttribute('aria-pressed',String(b===entry)));entry.setAttribute('aria-expanded','true');sidebar.parentElement.scrollTop=0;
  mic.disabled=!subject.length;
  say(subject.length?'':'Select something in the 3D view to start.');
  if(!useBloom){panel.scrollIntoView({block:'nearest'});}
  if(!matchMedia('(pointer:coarse)').matches)input.focus({preventScroll:true});
 }
 function close(restoreFocus=false){
  if(panel.hidden)return;
  cancel();stopVoice();clearSpotlight();bloom.setReview(false);$('pt-bloom-unplaced').hidden=true;panel.hidden=sidebar.hidden=true;
  nav.forEach((b,i)=>b.setAttribute('aria-pressed',previousNav[i]));entry.setAttribute('aria-expanded','false');
  sidebar.parentElement.scrollTop=previousScroll;document.body.style.removeProperty('--pt-height');
  if(restoreFocus)(launcher?.getClientRects().length?launcher:entry).focus({preventScroll:true});
 }
 function compareView(before){
  if(!proposal||showingBefore===before)return;
  try{showingBefore=before;preview(before?null:proposal.staged);paintReview();}catch(error){cancel();say(error.message);}
 }
 $('pt-before').onclick=()=>compareView(true);compare.onclick=()=>compareView(false);
 input.addEventListener('input',()=>{paintReview();say(proposal&&apply.disabled?(input.value.trim()?'Select Update preview before applying.':'Enter a request to update the preview.'):'');});
 $('pt-form').onsubmit=e=>{e.preventDefault();if(!proposal)refresh();stopVoice();const requestText=input.value.trim();if(!subject.length||!requestText||requestText===proposal?.request)return;
  const local=!bloomMode&&shopText?.(requestText);if(local){if(local!==true)say(local);return;}
  try{const request=interpretPointTalk(requestText,palette,bloomMode);
   const old=proposal,before=showingBefore;
   if(old&&!before)preview(null);
   let staged;
   try{staged=plan(request,subject);}catch(error){if(old&&!before)preview(old.staged);throw error;}
   $('pt-summary').textContent=staged.summary;
   if(staged.bloom){
    const [idea,...changes]=staged.changes, list=document.createElement('ul');
    for(const change of changes){const li=document.createElement('li');li.textContent=change;list.append(li);}
    $('pt-summary').replaceChildren(idea,list);
   }
   const cost=staged.bloom?'Only this variation changes. Not included in the estimate.':pointTalkCost(estimate(),estimate(staged.state),staged.costIds);
   $('pt-cost').textContent=cost.replace(/^This change: price unknown \(([^)]+)\)/,(_,n)=>`Price unknown${n==='1 item'?'':` (${n})`} — you can apply this edit; unpriced items aren’t in the estimate.`);
   const result=staged.bloom?'Bloom change applied.':request.kind==='finish'?`Applied: ${subject.map(s=>s.name).join(', ')} → ${request.label}`:`Applied: ${staged.summary}`;
   proposal={staged,revision:revision(),subject:key(subject),request:requestText,result};showingBefore=false;
   preview(staged);paintReview();say('');apply.focus({preventScroll:true});
  }catch(error){say(error.message);}
 };
 $('pt-cancel').onclick=()=>{cancel();say('Preview discarded. Your request is still editable.');previewButton.focus({preventScroll:true});};
 apply.onclick=()=>{const p=proposal;if(!p||apply.disabled)return;cancel();stopVoice();
  if(p.revision!==revision()||p.subject!==key(current())){refresh();say('The selection or design changed. Preview it again.');return;}
  try{receipt=commit(p.staged);receipt.record={request:p.request,undone:false,bloom:p.staged.bloom};receipt.message=p.result+(receipt.saved===false?' · Browser save unavailable':'');records.unshift(receipt.record);subject=current();input.value='';paintTargets();mic.disabled=!subject.length;say('');$(p.staged.bloom?'pt-back':'pt-undo').focus({preventScroll:true});}
  catch(error){say(error.message);}
 };
 $('pt-undo').onclick=()=>{cancel();stopVoice();const ok=receipt&&undo(receipt);if(ok)receipt.record.undone=true;receipt=null;refresh();paintSidebar();paintReview();say(ok?'Undid the change.':'The design has changed. Use History for earlier edits.');$('pt-close').focus({preventScroll:true});};
 $('pt-clear').onclick=()=>{clearSelection();$('pt-close').focus({preventScroll:true});};
 $('pt-close').onclick=$('pt-back').onclick=()=>close(true);
 mic.onclick=()=>{
  if(planVoice?.())return;
  if(voice){try{voice.stop();}catch{stopVoice();}return;}
  cancel();
  const id=key(subject), r=new Speech();voice=r;r.lang='en-US';r.interimResults=false;r.continuous=false;
  let heard=false;
  r.onresult=e=>{if(voice!==r||id!==key(current()))return;const transcript=e.results[e.resultIndex??0]?.[0]?.transcript?.trim();if(!transcript)return;heard=true;input.value=transcript.slice(0,input.maxLength);paintReview();say('Review what we heard, then preview.');};
  r.onerror=()=>{if(voice!==r)return;stopVoice();say('Could not hear you. Check microphone permission or type the edit.');};
  r.onend=()=>{if(voice!==r)return;stopVoice();if(!heard)say('No words heard. Try again or type the edit.');};
  try{r.start();mic.textContent='Stop';say('Listening…');}catch{stopVoice();say('Microphone unavailable. Type the edit instead.');}
 };
 document.addEventListener('pointerdown',e=>{if(!panel.hidden&&!panel.contains(e.target)){stopVoice();}},true);
 panel.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();if(proposal)$('pt-cancel').click();else close(true);}});
 const viewport=window.visualViewport;
 viewport?.addEventListener('resize',()=>{const focused=panel.contains(document.activeElement);document.body.style.setProperty('--pt-height',!panel.hidden&&focused&&viewport.scale===1?`${viewport.height}px`:'100dvh');});
 panel.addEventListener('focusout',()=>queueMicrotask(()=>{if(!panel.contains(document.activeElement))document.body.style.removeProperty('--pt-height');}));
 return {open,close,refresh,cancel};
}
