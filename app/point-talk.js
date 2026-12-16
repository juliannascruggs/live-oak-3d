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

export function wirePointTalk({$,palette,selection,clearSelection,plan,preview,commit,revision,undo,estimate,bloom}){
 const panel=$('point-talk'), input=$('pt-input'), mic=$('pt-mic'), feedback=$('pt-status'), targets=$('pt-targets');
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 let subject=[], bloomMode=false, proposal=null, receipt=null, voice=null;
 mic.hidden=!Speech;
 const say=t=>feedback.textContent=t;
 const key=s=>JSON.stringify(s);
 const current=()=>bloomMode?bloom.subject():selection();
 function stopVoice(){const active=voice;voice=null;mic.textContent='Speak';if(active){active.onresult=active.onerror=active.onend=null;try{active.abort();}catch{}}}
 function cancel(){if(!proposal)return;preview(null);proposal=null;$('pt-review').hidden=true;$('pt-form').hidden=false;}
 function paintTargets(){targets.replaceChildren(...subject.map(s=>{const chip=document.createElement('span');chip.textContent=s.name;return chip;}));}
 function refresh(){if(panel.hidden)return;const next=current();if(key(next)===key(subject))return;
  cancel();stopVoice();subject=next;input.value='';paintTargets();say(next.length?'':'Select something in the 3D view to start.');$('pt-preview').disabled=!next.length;mic.disabled=!next.length;
 }
 function open(useBloom=false){cancel();stopVoice();bloomMode=useBloom;subject=current();input.value='';paintTargets();panel.hidden=false;$('pt-clear').hidden=useBloom;receipt=null;$('pt-undo').hidden=true;$('pt-preview').disabled=!subject.length;mic.disabled=!subject.length;say(subject.length?'':'Select something in the 3D view to start.');}
 function close(){cancel();stopVoice();panel.hidden=true;document.body.style.removeProperty('--pt-height');}
 function cost(before,after){const delta=money(after.total-before.total), count=after.incomplete;
  return `${delta>0?'+':delta<0?'−':''}${usd.format(Math.abs(delta))} known change${count?` · ${count} ${count===1?'item':'items'} not priced in full`:''}`;}
 $('pt-form').onsubmit=e=>{e.preventDefault();refresh();stopVoice();if(!subject.length||!input.value.trim())return;
  try{const request=interpretPointTalk(input.value,palette,bloomMode), staged=plan(request,subject);
   proposal={staged,revision:revision(),subject:key(subject)};
   $('pt-summary').textContent=`Preview · ${request.kind==='bloom'?request.names.join(' and '):request.label}`;
   $('pt-apply').textContent=request.kind==='finish'?'Apply finish':request.kind==='bloom'?'Apply colors':request.kind==='move'?'Apply move':'Remove';
   $('pt-cost').textContent=staged.bloom?'Colors only · Bloom is separate from the design budget':cost(totals(estimate()),totals(estimate(staged.state)));
   preview(staged);$('pt-review').hidden=false;$('pt-form').hidden=true;say('');$('pt-apply').focus({preventScroll:true});
  }catch(error){cancel();say(error.message);}
 };
 $('pt-cancel').onclick=()=>{cancel();say('Preview discarded.');input.focus({preventScroll:true});};
 $('pt-apply').onclick=()=>{const p=proposal;if(!p)return;cancel();
  if(p.revision!==revision()||p.subject!==key(current())){refresh();say('The selection or design changed. Preview it again.');return;}
  try{receipt=commit(p.staged);subject=current();paintTargets();input.value='';$('pt-undo').hidden=false;$('pt-preview').disabled=!subject.length;mic.disabled=!subject.length;say(`Applied · ${p.staged.label}${receipt.saved===false?' · Browser save unavailable':''}`);$('pt-undo').focus({preventScroll:true});}
  catch(error){say(error.message);}
 };
 $('pt-undo').onclick=()=>{cancel();stopVoice();const ok=receipt&&undo(receipt);$('pt-undo').hidden=true;receipt=null;refresh();say(ok?'Undid the change.':'The design has changed. Use History for earlier edits.');};
 $('pt-close').onclick=()=>{close();const button=$(bloomMode?'bl-tell-ace':'point-talk-open');if(button.getClientRects().length)button.focus({preventScroll:true});};
 $('pt-clear').onclick=()=>{if(bloomMode){close();return;}clearSelection();refresh();};
 mic.onclick=()=>{
  if(voice){try{voice.stop();}catch{stopVoice();}return;}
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
