import {areaJobs} from './area-jobs.js';
import {ownerAce} from './owner-ace.js';
import {areaSummary,inside,openingIntent,openingFor,openingLine,touchedWall,touchesRoom} from './plan-area.js';
import {roomCorrectionIntent,planRoomCorrection,planRoomName} from './plan-room-corrections.js';
const ns='http://www.w3.org/2000/svg';
const el=(type,attrs={})=>{const e=document.createElementNS(ns,type);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);return e;};
const line=(a,b,attrs)=>el('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],...attrs});
const polygon=p=>p.map(v=>v.join(',')).join(' ');
const title=s=>s[0].toUpperCase()+s.slice(1);
export function wirePlan({$,outlines,rooms,geometry,ops,commit,openTab,canEdit,nameOf,reviewed,showWork,makeRequest,prepareOwner,feedbackKey,placedBounds,commitConcept,showConcept,removeBloom,restorePosition}){
 const view=$('plan-view'), map=$('plan-map'), levelPick=$('plan-level'), selection=$('plan-selection'), clear=$('plan-clear'), unpaint=$('plan-unpaint'), input=$('plan-request'), send=$('plan-send'), result=$('plan-result'), undo=$('plan-undo');
 const names=outlines.map((_,i)=>i===0?'Ground floor':i===1?'Upstairs':`Level ${i+1}`);
 const areas=names.map(()=>({strokes:[],rooms:[],anchor:null})), past=names.map(()=>[]);
 let level=0, stroke, prev, voice, activeJob, clearConcept, shown, bloomSelected=false;
 $('plan-bloom-delete').onclick=()=>{if(removeBloom?.()){bloomSelected=false;draw();$('bloom-delete-undo').focus({preventScroll:true});}};
 view.addEventListener('keydown',e=>{if(bloomSelected&&['Delete','Backspace'].includes(e.key)&&!e.target.closest('input,select,textarea')){e.preventDefault();$('plan-bloom-delete').click();}});
 const pending=new Set();
 const aceBase=document.querySelector('meta[name="unreal-render-api"]')?.content??'/house3d-api';
 const runner=areaJobs(feedbackKey,()=>{if(open())draw();else renderJob();},showWork,aceBase);
 function updateBadge(){const running=runner.jobs.filter(j=>j.state==='running').length;$('plan-toggle').title=running?`${running} area${running===1?'':'s'} designing`:'';}
 function context(level, area){const d=geometry()[level],outline=outlines[level];
  const features=d.features.filter(f=>f.available?.()??f.active());
  const stairs=features.filter(f=>f.name==='Stairs').map(({bounds,headroom})=>({bounds,headroom}));
  const context={level,area:structuredClone(area),outline,stairs,halls:rooms.filter(r=>r.level===level&&/^(?:halls?|hallways?|corridors?|open (?:space|area|plan))$/i.test(nameOf(r))).map(r=>r.poly),walls:d.walls.filter(w=>w.active()).map(w=>[Math.min(w.a[0],w.b[0])-w.depth/2,Math.min(w.a[1],w.b[1])-w.depth/2,Math.max(w.a[0],w.b[0])+w.depth/2,Math.max(w.a[1],w.b[1])+w.depth/2]),obstacles:[...features.filter(f=>f.name!=='Stairs'||f.headroom<80/12).map(f=>f.bounds),...placedBounds(level)]};return context;
 }
 function renderJob(){updateBadge();const list=runner.jobs.filter(j=>j.ctx.level===level&&j.state!=='dismissed');if(!list.includes(activeJob))activeJob=list.at(-1);const job=activeJob,c=job?.concepts[job.index];
  const preview=job&&['ready','running'].includes(job.state)?c:null;if(shown!==preview){clearConcept?.();shown=preview;clearConcept=preview?showConcept(preview):null;}
  $('plan-job').hidden=!job;if(!job)return;
  const pick=$('plan-job-pick');pick.replaceChildren(...list.map((j,i)=>new Option(`${i+1}. ${j.text.slice(0,52)}`,String(i))));pick.value=list.indexOf(job);pick.onchange=()=>{activeJob=list[+pick.value];draw();};
  $('plan-job-state').textContent=job.error||(job.state==='running'?'Designing this area… You can keep editing.':job.state==='applied'?'Applied to the model.':'Concept only · check structure, plumbing and clearances before building.');
  $('plan-job-cancel').hidden=job.state!=='running';$('plan-job-cancel').onclick=()=>job.cancel();
  const field=$('plan-feedback'), feedbackStatus=$('plan-feedback-status');
  if(field.value!==job.feedbackDraft)field.value=job.feedbackDraft;
  field.oninput=()=>{job.feedbackDraft=field.value;};
  feedbackStatus.textContent=job.feedbackStatus||(job.feedbackOffline?'Couldn’t load the latest shared feedback. You can still compare concepts.':'');
  $('plan-review').hidden=!c||job.state==='applied';if(!c)return;
  for(const id of ['plan-discard','plan-apply','plan-revise'])$(id).disabled=!!job.savingFeedback;
  field.disabled=!!job.savingFeedback;
  $('plan-concept').textContent=`${job.index+1} of ${job.concepts.length} · ${c.title}`;$('plan-description').textContent=c.summary+(c.bath?.door==='hall'?' The half-bath door faces the hall.':c.hallRequested?' A hall-facing door didn’t fit with a clear approach in the painted area.':'');
  $('plan-prev').disabled=job.index===0;$('plan-next').disabled=job.index===job.concepts.length-1;
  $('plan-prev').onclick=()=>{job.index--;draw();};$('plan-next').onclick=()=>{job.index++;draw();};
  $('plan-apply').onclick=()=>{try{const now=context(job.ctx.level,job.ctx.area);if(JSON.stringify(now)!==JSON.stringify(job.ctx))throw Error('The model changed. Revise this concept against the current area before applying.');const rev=commitConcept(c);job.cancel();job.state='applied';report(rev.message);receipt(rev);draw();}catch(e){result.textContent=e.message;}};
  async function saveFeedback(n,outcome){
   if(!n)return true;
   job.savingFeedback=true;job.feedbackStatus='Sharing feedback…';renderJob();
   try{
    await runner.record(job,c,n,outcome);
    job.feedbackDraft='';job.feedbackStatus='Feedback saved and shared across your devices.';
    return true;
   }catch{
    job.feedbackStatus='Couldn’t share your feedback. Your note is still here. Try again.';
    return false;
   }finally{job.savingFeedback=false;renderJob();}
  }
  $('plan-discard').onclick=async()=>{
   if(!await saveFeedback(job.feedbackDraft.trim(),'discarded'))return;
   job.cancel();job.state='dismissed';
   if(activeJob===job)report(job.feedbackStatus?`${job.feedbackStatus} Concept discarded. Nothing changed.`:'Discarded. Nothing changed.');
   draw();
  };
  $('plan-revise').onclick=async()=>{
   const n=job.feedbackDraft.trim();if(!n){field.focus();return;}
   try{
    const next=runner.start(context(job.ctx.level,job.ctx.area),job.text,n);
    if(!await saveFeedback(n,'revised'))return;
    next.feedbackStatus=job.feedbackStatus;
    if(activeJob===job)activeJob=next;
    draw();
   }catch(e){job.feedbackStatus=e.message;renderJob();}
  };
 }

 const report=text=>{result.textContent=text;};
 const touchedRooms=(a,l)=>rooms.filter(r=>r.level===l&&touchesRoom(a,r));
 const visibleName=r=>planRoomName(nameOf(r));
 const roomNames=(a,l)=>touchedRooms(a,l).map(visibleName).filter(Boolean);
 const runOwner=ownerAce({$,base:aceBase,prepare:prepareOwner,result:text=>report(/^(?:Failed to fetch|Load failed|NetworkError)/i.test(text)?'Couldn’t reach Ace. Nothing changed. Your request is still here.':text),prefix:'plan'});
 function receipt(edit){undo.hidden=!edit.undo;undo.onclick=()=>{report(edit.undo()?'Edit undone.':'Use History to undo an earlier edit.');undo.hidden=true;draw();};}
 function ink(group,a,live){if(!group)return;group.replaceChildren();for(const r of a.rooms)group.append(el('polygon',{points:polygon(r.poly)}));for(const s of [...a.strokes,...(live?[live]:[])]){
  if(s.points.length===1){const [[cx,cy]]=s.points;group.append(el('circle',{cx,cy,r:s.radius}));}
  else group.append(el('polyline',{points:polygon(s.points),'stroke-width':s.radius*2,fill:'none'}));
 }}
 const mic=$('plan-mic');mic.hidden=!(window.SpeechRecognition||window.webkitSpeechRecognition);
 function stopVoice(){const r=voice;voice=null;mic.textContent='Dictate';if(r){r.onend=r.onresult=r.onerror=null;try{r.abort();}catch{}}}
 function dictate(){if(!open())return false;if(voice){voice.stop();return true;}
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;if(!Speech){report('Voice isn’t available in this browser. Type the request instead.');return true;}
  const r=new Speech(), l=level, a=area();voice=r;r.lang='en-US';let heard=false;
  r.onresult=e=>{if(voice!==r||!open()||l!==level||a!==area())return;const text=e.results[e.resultIndex??0]?.[0]?.transcript?.trim();if(text){heard=true;input.value=text.slice(0,input.maxLength);report('Review what we heard, then press Tell Ace.');input.focus();}};
  r.onerror=()=>{stopVoice();report('Could not hear you. You can type the request instead.');};
  r.onend=()=>{stopVoice();if(!heard)report('No words heard. Try again or type the request.');};
  try{r.start();mic.textContent='Stop listening';report('Listening…');}catch{stopVoice();report('Microphone unavailable. Type the request instead.');}return true;
 }
 mic.onclick=dictate;
 const area=()=>areas[level], data=()=>geometry()[level], open=()=>!view.hidden;
 levelPick.replaceChildren(...names.map((n,i)=>new Option(n,String(i))));
 function drawInk(){ink($('plan-ink'),area(),stroke);const work=$('plan-work');if(work){work.replaceChildren();for(const job of [...pending,...runner.jobs.filter(j=>['running','ready'].includes(j.state)).map(j=>j.ctx)]){if(job.level!==level)continue;const layer=el('g');ink(layer,job.area);work.append(layer);}} }
 function scope(){const a=area(), usable=!!a.anchor;let text=usable?`Painted area · ${names[level]} · ~${areaSummary(a,outlines[level])} sq ft`:`Paint an area on the ${names[level].toLowerCase()}.`;
  if(usable){const near=[...new Set(roomNames(a,level).map(title))];if(near.length)text+=` · Touches ${near.join(', ')}`;if(data().walls.some(w=>w.cuttable&&w.active()&&touchedWall(a,w)))text+=' · Interior wall';}
  $('plan-bloom-selection').hidden=!bloomSelected;selection.textContent=text;clear.disabled=!usable;unpaint.disabled=!past[level].length;send.disabled=!usable;
 }
 function draw(){if(!open())return;const p=outlines[level], xs=p.map(q=>q[0]),ys=p.map(q=>q[1]), x=Math.min(...xs)-1.5,y=Math.min(...ys)-1.5, w=Math.max(...xs)-x+1.5,h=Math.max(...ys)-y+1.5;
  map.setAttribute('viewBox',`${x} ${y} ${w} ${h}`);map.dataset.level=level;
  const defs=el('defs'),cp=el('clipPath',{id:'plan-clip'});cp.append(el('polygon',{points:polygon(p)}));defs.append(cp);map.replaceChildren(defs,el('polygon',{class:'plan-floor',points:polygon(p)}));
  const group=el('g',{'clip-path':'url(#plan-clip)'}),rr=rooms.filter(r=>r.level===level);
  for(const r of rr){group.append(el('polygon',{class:visibleName(r)?'plan-room':'plan-room-open',points:polygon(r.poly)}));}
  const features=data().features.filter(f=>f.active());
  const bloom=features.find(f=>f.id==='bloom:placed');if(!bloom)bloomSelected=false;
  for(const f of features){if(f!==bloom){const [x,y,X,Y]=f.bounds;group.append(el('rect',{class:f.opening?'plan-existing-opening':'plan-fixture',x,y,width:X-x,height:Y-y}));}}
  group.append(el('g',{id:'plan-ink'}),el('g',{id:'plan-work','pointer-events':'none'}));map.append(group);
  for(const wall of data().walls.filter(w=>w.active())){
   const edits=wall.openings, attrs={class:'plan-wall','stroke-width':Math.max(wall.depth,.12)};
   let point=wall.a;
   for(const e of edits.sort((a,b)=>a.station-b.station)){const [a,b]=openingLine(wall,e);map.append(line(point,a,attrs),line(a,b,{class:'plan-opening','data-plan-opening':e.openingType??'opening','stroke-width':Math.max(.15,wall.depth*.6)}));point=b;
    if(e.openingType==='door'){const tip=[a[0]-(b[1]-a[1]),a[1]+(b[0]-a[0])];map.append(line(a,tip,{class:'plan-swing'}),el('path',{class:'plan-swing',d:`M ${b.join(' ')} A ${e.w/12} ${e.w/12} 0 0 1 ${tip.join(' ')}`}));}
   }
   map.append(line(point,wall.b,wall.cuttable?{...attrs,'data-cuttable':'','data-length':wall.length}:attrs));
  }
  for(const r of rr.filter(visibleName)){const xx=r.poly.map(p=>p[0]),zz=r.poly.map(p=>p[1]);const l=el('text',{class:'plan-label',x:(Math.min(...xx)+Math.max(...xx))/2,y:(Math.min(...zz)+Math.max(...zz))/2});l.textContent=title(visibleName(r));map.append(l);}
  renderJob();const c=activeJob&&['running','ready'].includes(activeJob.state)?activeJob.concepts[activeJob.index]:null;
  for(const piece of c?.pieces??[]){const [x,y,X,Y]=piece.bounds;const r=el('rect',{class:'plan-concept-piece',x,y,width:X-x,height:Y-y,fill:piece.color,'data-plan-piece':piece.kind});const tip=el('title');tip.textContent=piece.kind;r.append(tip);map.append(r);}
  if(bloom){const [x,y,X,Y]=bloom.bounds;const r=el('rect',{class:'plan-bloom','data-bloom':'','data-selected':bloomSelected,x,y,width:X-x,height:Y-y,tabindex:0,role:'button','aria-label':'Bloom','aria-pressed':bloomSelected});
   const pick=()=>{bloomSelected=true;draw();map.querySelector('[data-bloom]').focus({preventScroll:true});};
   r.addEventListener('click',pick);r.addEventListener('keydown',e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();pick();}});map.append(r);}
  drawInk();scope();
 }
 function remember(){past[level].push({strokes:[...area().strokes],rooms:[...area().rooms],anchor:area().anchor});if(past[level].length>24)past[level].shift();}
 function locate(e){const matrix=map.getScreenCTM();if(!matrix)return null; const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());return [p.x,p.y];}
 map.addEventListener('pointerdown',e=>{if(stroke||e.button!==0||e.target.closest('[data-bloom]'))return;bloomSelected=false;const p=locate(e);if(!p||!inside(p,outlines[level]))return;e.preventDefault();map.setPointerCapture(e.pointerId);prev=[e.clientX,e.clientY];stroke={id:e.pointerId,radius:+$('plan-brush').value/2,points:[p],drag:false};drawInk();});
 map.addEventListener('pointermove',e=>{if(stroke?.id!==e.pointerId)return;if(Math.hypot(e.clientX-prev[0],e.clientY-prev[1])>3)stroke.drag=true;const p=locate(e),last=stroke.points.at(-1);if(!p)return;const n=Math.min(150,Math.ceil(Math.hypot(p[0]-last[0],p[1]-last[1])/.24));for(let k=1;k<=n&&stroke.points.length<1200;k++)stroke.points.push(last.map((x,i)=>x+(p[i]-x)*k/n));drawInk();});
 function stop(e){if(stroke?.id!==e.pointerId)return;const s=stroke;stroke=null;if(e.type==='pointerup'){
   const a=area(), p=s.points[0],r=!s.drag&&rooms.find(r=>r.level===level&&inside(p,r.poly));
   remember();if(r){if(!a.rooms.includes(r))a.rooms.push(r);}else {a.strokes.push({radius:s.radius,points:s.points});if(a.strokes.length>24)a.strokes.shift();}
   a.anchor=s.points[Math.floor(s.points.length/2)];if(!pending.size)report('');
  }drawInk();scope();}
 for(const e of ['pointerup','pointercancel','lostpointercapture'])map.addEventListener(e,stop);
 clear.onclick=()=>{remember();areas[level]={strokes:[],rooms:[],anchor:null};draw();input.focus({preventScroll:true});};
 unpaint.onclick=()=>{if(past[level].length){areas[level]=past[level].pop();draw();}};
 levelPick.onchange=()=>{stopVoice();stroke=null;level=+levelPick.value;bloomSelected=false;if(!pending.size)report('');draw();};
 $('plan-form').onsubmit=async e=>{e.preventDefault();const text=input.value.trim();
  if(!text||!area().anchor){report('Paint an area and enter a request first.');return;}
  if(!canEdit()){report('Switch back to the editable model to make this change.');return;}
  const restored=restorePosition?.(text);
  if(restored){if(restored.saved)input.value='';report(restored.message);receipt(restored);return;}
  const correction=roomCorrectionIntent(text);
  if(correction){
   try{
    const {ops:batch,label}=planRoomCorrection(correction,{area:area(),rooms:rooms.filter(r=>r.level===level),walls:data().walls,reviewed,nameOf,isDeleted:id=>ops().some(o=>o.target===id&&o.kind==='delete')});
    const rev=commit(batch,label);if(rev.saved)input.value='';report(rev.message);receipt(rev);
   }catch(err){report(err.message);}
   return;
  }
  if(/\b(?:dirty kitchen|scullery|prep kitchen|back kitchen)\b/i.test(text)){
   try{activeJob=runner.start(context(level,area()),text);report('Designing this area…');draw();}catch(e){report(e.message);}return;
  }
  const kind=openingIntent(text);
  if(kind){try{const op=openingFor(area(),data().walls.filter(w=>w.active()),kind,ops()),rev=commit(op,`Added ${kind==='opening'?'an':'a'} ${kind} · ${names[level]}`);if(rev.saved!==false)input.value='';draw();report(rev.message);receipt(rev);}catch(err){report(err.message);}return;}
  // Paint/room geometry stays in the original work area even if the user keeps editing.
  report('Sending this painted area to Ace…');
  const a=structuredClone(area()), l=level, job={area:a,level:l};pending.add(job);draw();
  try{
   const request=makeRequest(text,l,a,[...new Set(roomNames(a,l))].slice(0,12));
   await runOwner(request,input,crypto.randomUUID(),showWork(l,a));
  }catch(err){report((err.message||'Could not contact Ace.')+' Your request is still here.');}
  finally{pending.delete(job);draw();}
 };
 const viewport=window.visualViewport, phone=matchMedia('(max-width:740px)');
 const sendHome=send.parentElement, label=sendHome.querySelector('label[for=plan-request]'), next=mic.nextElementSibling;
 const dock=document.createElement('div');dock.id='plan-composer';
 for(const control of [input,send,mic])control.setAttribute('form',sendHome.id);
 function dockPlanAction(){
  if(open()&&phone.matches){
   dock.append(label,input,send,mic);document.querySelector('main').append(dock);
  }else if(dock.isConnected){
   for(const node of [label,input,send,mic])sendHome.insertBefore(node,next);
   dock.remove();
  }
  fitPlanViewport();
 }
 function fitPlanViewport(){
  const style=document.body.style;
  if(open()&&phone.matches&&viewport&&viewport.scale===1){
   style.setProperty('--plan-visible-height',`${viewport.height}px`);
   style.setProperty('--plan-visible-top',`${viewport.offsetTop}px`);
  }else{
   style.removeProperty('--plan-visible-height');
   style.removeProperty('--plan-visible-top');
  }
 }
 function setView(plan){
  view.hidden=!plan;$('plan-toggle').setAttribute('aria-pressed',String(plan));$('plan-close').setAttribute('aria-pressed',String(!plan));
  if(plan){phone.addEventListener('change',dockPlanAction);viewport?.addEventListener('resize',fitPlanViewport);viewport?.addEventListener('scroll',fitPlanViewport);}
  else{phone.removeEventListener('change',dockPlanAction);viewport?.removeEventListener('resize',fitPlanViewport);viewport?.removeEventListener('scroll',fitPlanViewport);}
  dockPlanAction();
 }
 function hide(){if(!open())return false;setView(false);bloomSelected=false;delete document.body.dataset.editMode;stopVoice();stroke=null;return true;}
 $('plan-close').onclick=()=>{if(hide())openTab(null);};
 $('plan-toggle').onclick=()=>{if(open())return;setView(true);document.body.dataset.editMode='plan';openTab('plan-panel');draw();};
 return {draw,open,hide,dictate};
}
