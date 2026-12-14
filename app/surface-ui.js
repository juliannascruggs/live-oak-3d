import * as T from 'three';
import {palette} from './model.js';
import {shapes} from './surface-edits.js';

export function wireSurfaceUI({$,canvas,scene,model,ray,design,persist,floorY,uuid,download,queue,applyRequest,status,onEdit}){
 const selection=new Map(), guides=new T.Group(), box=$('surface-box');scene.add(guides);
 const input=$('surface-text'), mic=$('surface-mic'), state=$('surface-result'), area=$('select-area');
 let gesture, undo=[], redo=[], voice, audio;
 const active=()=>!$('edit-surfaces').hidden;
 const say=text=>{state.textContent=text;status(text);};
 function view(){
  for(const n of [...guides.children]){n.geometry.dispose();n.material.dispose();n.removeFromParent();}
  const rows=[...selection.values()];
  for(const p of rows){const n=model.preview(p);if(n)guides.add(n);}
  guides.visible=active();
  $('selected-surfaces').replaceChildren(...rows.map(p=>{
   const li=document.createElement('li');li.dataset.surfaceId=p.key;
   const label=model.labelFor(p.id);li.textContent=label?`${p.name} — ${label}`:p.name;return li;
  }));
  $('surface-undo').disabled=!undo.length;$('surface-redo').disabled=!redo.length;
  $('surface-delete').disabled=!selection.size;$('surface-labels').disabled=!model.labelExamples().length;
 }
 function mode(){guides.visible=active();if(!active()){gesture=null;box.hidden=true;voice?.cancel();}}
 const position=e=>[e.clientX,e.clientY];
 function pick(x,y,out){const r=canvas.getBoundingClientRect();if(x<r.left||y<r.top||x>=r.right||y>=r.bottom)return;
  const p=model.pick(ray({clientX:x,clientY:y}));if(p)out.set(p.key,p);
 }
 function segment(from,to,out){const steps=Math.max(1,Math.ceil(Math.hypot(to[0]-from[0],to[1]-from[1])/5));for(let i=0;i<=steps;i++)pick(from[0]+(to[0]-from[0])*i/steps,from[1]+(to[1]-from[1])*i/steps,out);}
 function rectangle(a,b){const r=canvas.getBoundingClientRect();return [Math.max(r.left,Math.min(a[0],b[0])),Math.max(r.top,Math.min(a[1],b[1])),Math.min(r.right-1,Math.max(a[0],b[0])),Math.min(r.bottom-1,Math.max(a[1],b[1]))];}
 function showBox(a,b){const [x,y,X,Y]=rectangle(a,b),r=canvas.getBoundingClientRect();Object.assign(box.style,{left:`${x-r.left}px`,top:`${y-r.top}px`,width:`${X-x}px`,height:`${Y-y}px`});box.hidden=false;}
 canvas.addEventListener('pointerdown',e=>{
  if(!active()||e.button!==0)return;
  e.stopImmediatePropagation();if(gesture)return;
  const start=position(e);gesture={id:e.pointerId,start,last:start,rows:new Map(),area:area.getAttribute('aria-pressed')==='true',append:e.shiftKey||e.pointerType==='touch'};
  canvas.setPointerCapture(e.pointerId);
 },true);
 canvas.addEventListener('pointermove',e=>{
  if(gesture?.id!==e.pointerId)return;e.stopImmediatePropagation();const g=gesture,b=position(e);
  if(g.area)showBox(g.start,b);else segment(g.last,b,g.rows);g.last=b;
 },true);
 function end(e){
  if(gesture?.id!==e.pointerId)return;e.stopImmediatePropagation();const g=gesture;gesture=null;box.hidden=true;
  if(e.type!=='pointerup')return;
  const b=position(e);
  if(Math.hypot(b[0]-g.start[0],b[1]-g.start[1])<5){g.rows.clear();pick(...b,g.rows);}
  else if(g.area){const [x,y,X,Y]=rectangle(g.start,b),step=Math.max(5,Math.ceil(Math.sqrt((X-x)*(Y-y)/900)));const nx=Math.max(1,Math.ceil((X-x)/step)),ny=Math.max(1,Math.ceil((Y-y)/step));for(let i=0;i<=nx;i++)for(let j=0;j<=ny;j++)pick(x+(X-x)*i/nx,y+(Y-y)*j/ny,g.rows);}
  else segment(g.last,b,g.rows);
  if(!g.append)selection.clear();
  for(const [k,p] of g.rows)selection.set(k,p);view();
  say(selection.size?`${selection.size} selected.`:'No editable surface here. Try a visible floor, wall or fixture.');
 }
 for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,end,true);
 area.onclick=()=>area.setAttribute('aria-pressed',String(area.getAttribute('aria-pressed')!=='true'));
 $('clear-surfaces').onclick=()=>{selection.clear();view();say('Selection cleared.');};
 function snapshot(){return {ops:design().surfaceOps??[],selection:new Map(selection)};}
 function save(message){model.sync();onEdit();view();say(persist()?message:`${message} Browser save unavailable; download a design backup.`);}
 function change(ops,message,next=selection){
  const prev=snapshot();if(prev.ops.length+ops.length>500)throw Error('This design has reached its surface edit limit.');
  undo.push(prev);redo=[];design().surfaceOps=[...prev.ops,...ops.map(op=>({...op,id:op.id??uuid()}))];
  const keep=[...next];selection.clear();for(const [key,p] of keep)selection.set(key,p);
  save(message);
 }
 function history(from,to,message){if(!from.length)return;to.push(snapshot());const s=from.pop();design().surfaceOps=s.ops;selection.clear();for(const [k,p] of s.selection)selection.set(k,p);save(message);}
 const goUndo=()=>history(undo,redo,'Edit undone.'),goRedo=()=>history(redo,undo,'Edit redone.');
 $('surface-undo').onclick=goUndo;$('surface-redo').onclick=goRedo;
 window.addEventListener('keydown',e=>{if(!active()||!(e.metaKey||e.ctrlKey)||e.altKey||e.key.toLowerCase()!=='z'||e.target.closest('input,textarea,[contenteditable]'))return;e.preventDefault();if(e.shiftKey)goRedo();else goUndo();});
 const selected=()=>[...new Map([...selection.values()].map(p=>[p.id,p])).values()];
 function targets(){const list=selected();if(!list.length)throw Error('Select a surface first.');return list;}
 function one(){const list=targets();if(list.length!==1)throw Error('Select just one surface for this edit.');return list[0];}
 function wall(p){const row=model.lookup(p.id);if(!row?.wall||!row.editableWall)throw Error('Select a simple interior wall section or an added wall.');return row;}
 function record(kind,props={},message){const list=targets();change(list.map(p=>({target:p.id,kind,...props})),message);}
 function remove(){const list=targets();if(list.some(p=>p.row.room&&!p.row.m))throw Error('This floor is one shared slab. You can change its finish, but not delete a single room from it.');change(list.map(p=>({target:p.id,kind:'delete'})),`Deleted ${list.length} selection${list.length===1?'':'s'}.`,new Map());}
 $('surface-delete').onclick=()=>{try{remove();}catch(e){say(e.message);}};
 function opening(w,h){
  const p=one(),row=wall(p),m=row.display??row.m;m.updateWorldMatrix(true,true);
  const local=m.worldToLocal(p.point.clone());const source=row.wallSize??row.m.geometry.parameters;
  const width=source.width,height=row.vertical==='z'?source.depth:source.height;
  if(row.cut||!Number.isFinite(width)||w/12>=width||h/12>=height)throw Error('The opening must fit within one uncut wall section.');
  const station=T.MathUtils.clamp(local.x,-width/2+w/24+.01,width/2-w/24-.01);
  if(width-w/12<=.02)throw Error('Leave room on both sides of the opening.');
  change([{kind:'opening',target:p.id,station,w,h}],`Cut a ${w} × ${h} in opening.`);
 }
 const defaults={wall:[96,5,96],opening:[36,1,80],shelf:[36,12,2],box:[36,24,36],island:[72,36,36],'built-in':[36,18,78]};
 function add(shape,w,d,h){
  if(![w,d,h].every(n=>Number.isFinite(n)&&n>=1&&n<=600))throw Error('Enter dimensions between 1 and 600 inches.');
  if(shape==='opening')return opening(w,h);
  const p=one(),level=p.row.level;if(!Number.isInteger(level))throw Error('Pick a surface on a house floor.');
  const at=p.point.clone(),onWall=Math.abs(p.normal.y)<.5;
  if(onWall)at.addScaledVector(p.normal,d/24+.005);
  at.y=shape==='shelf'||(!onWall&&p.normal.y>.5)?p.point.y:floorY(level);
  const id=uuid(),target=`added:${id}`,yaw=onWall?Math.atan2(p.normal.x,p.normal.z):0;
  const row={id:target,level,name:shape[0].toUpperCase()+shape.slice(1)};
  const next=new Map([[target,{key:target,id:target,row,name:row.name,point:at.clone(),normal:new T.Vector3(0,1,0)}]]);
  change([{id,target:p.id,kind:'add',at:at.toArray(),yaw,size:[w,d,h],shape,level}],`Added ${shape} · ${w} × ${d} × ${h} in.`,next);
 }
 const form=$('surface-add'),kind=$('surface-kind');
 kind.onchange=()=>{const [w,d,h]=defaults[kind.value];Object.assign(form.elements.w,{value:w});form.elements.d.value=d;form.elements.h.value=h;$('surface-depth').hidden=kind.value==='opening';};
 form.onsubmit=e=>{e.preventDefault();try{add(kind.value,...['w','d','h'].map(k=>+form.elements[k].value));}catch(err){say(err.message);}};
 const inches=(n,u)=>+n*(/^f|^['′]/i.test(u??'')?12:1);
 async function command(text){
  text=text.trim();if(!text)return false;
  const s=text.replace(/[.!?]+$/,'').trim();let m;
  try{
   if((m=s.match(/^this is\s+(?:(?:a|an|the)\s+)?(.+)$/i))){if(m[1].length>120)throw Error('Keep a label to 120 characters.');record('label',{label:m[1]},`Labeled: ${m[1]}.`);}
   else if(/^delete (?:this|these|selection)$/i.test(s))remove();
   else if((m=s.match(/^make (?:this|these|it)\s+(.+)$/i))&&Object.hasOwn(palette,m[1].toLowerCase())&&m[1].toLowerCase()!=='custom')record('finish',{finish:m[1].toLowerCase()},`Applied ${palette[m[1].toLowerCase()][0]}.`);
   else if((m=s.match(/^add (?:a |an )?(door|opening|wall|shelf|island|built-in|box)(?: here)?(?:\s+(\d+(?:\.\d+)?)\s*(inches?|in|["″])?)?$/i))){const k=m[1].toLowerCase()==='door'?'opening':m[1].toLowerCase();if(!shapes.includes(k))return false;add(k,m[2]?+m[2]:defaults[k][0],...defaults[k].slice(1));}
   else if(/^split (?:this|it)(?: wall)?$/i.test(s)){wall(one());record('split',{},'Split the wall at its midpoint.');}
   else if((m=s.match(/^(?:make (?:this|it)|extend (?:this|it))\s+(\d+(?:\.\d+)?)\s*(feet|foot|ft|inches?|in|["″'′])?\s+(taller|wider)$/i))){const p=one();if(wall(p).cut)throw Error('Undo the opening before extending this section.');const amount=inches(m[1],m[2]);if(amount<1||amount>600)throw Error('Enter an extension between 1 and 600 inches.');record('extend',{amount,axis:m[3].toLowerCase()==='taller'?'height':'width'},'Extended the wall.');}
   else if((m=s.match(/^move (?:this|it)\s+(\d+(?:\.\d+)?)\s*(feet|foot|ft|inches?|in|["″'′])?\s+(north|south|east|west|up|down)$/i))){const p=one();if(p.row.room||!model.lookup(p.id)?.movable)throw Error('Select an added shape or placed object to move.');const n=inches(m[1],m[2]);if(n<1||n>600)throw Error('Enter a distance between 1 and 600 inches.');record('move',{delta:{north:[0,0,-n],south:[0,0,n],east:[n,0,0],west:[-n,0,0],up:[0,n,0],down:[0,-n,0]}[m[3].toLowerCase()]},'Moved the selection.');}
   else return false;
   return true;
  }catch(e){say(e.message);return null;}
 }
 async function submit(text){const ok=await applyRequest(text);state.textContent=$('ace-result').textContent;return ok;}
 $('surface-command').onsubmit=async e=>{e.preventDefault();const text=input.value.trim();if(text&&await submit(text)&&input.value.trim()===text)input.value='';};
 $('surface-labels').onclick=()=>download(new Blob([model.labelExamples().map(r=>JSON.stringify({house:design().house,...r})).join('\n')+'\n'],{type:'application/x-ndjson'}),'labels.jsonl');
 $('surface-audio').onclick=()=>{if(audio)download(audio.blob,audio.filename);};
 function idle(){voice=null;mic.textContent='Speak command';}
 function listen(){
  const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Speech)return recordAudio();
  const r=new Speech();let resolved=false;r.lang='en-US';r.interimResults=false;r.continuous=false;
  const session={stop:()=>r.stop(),cancel:()=>{r.onresult=r.onerror=r.onend=null;r.abort();idle();}};voice=session;mic.textContent='Stop listening';
  r.onresult=e=>{const text=e.results[e.resultIndex??0]?.[0]?.transcript?.trim();if(!text||resolved||!active())return;resolved=true;input.value=text;say(`Heard: ${text}. Review it, then apply.`);};
  r.onerror=e=>{if(voice!==session)return;resolved=true;idle();say(e.error==='not-allowed'?'Microphone permission was denied. Type your edit or allow microphone access.':'Speech recognition is unavailable. Type the command or record it for Ace.');if(e.error!=='not-allowed'){$('surface-record').hidden=false;}};
  r.onend=()=>{if(voice!==session)return;if(!resolved)say('No command heard. Try again or type your edit.');idle();};
  try{r.start();say('Listening…');}catch{idle();$('surface-record').hidden=false;say('Could not start speech recognition. Type or record for Ace.');}
 }
 async function recordAudio(){
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder){say('Voice is not available in this browser. Type your edit instead.');return;}
  const pending={cancel(){idle();},stop(){}};voice=pending;mic.textContent='Opening microphone…';
  let stream;
  try{stream=await navigator.mediaDevices.getUserMedia({audio:true});if(voice!==pending||!active()){stream.getTracks().forEach(t=>t.stop());return;}
   const rec=new MediaRecorder(stream),chunks=[],ids=[...selection.keys()],stopTracks=()=>stream.getTracks().forEach(t=>t.stop());let cancelled=false;
   const cap=setTimeout(()=>{if(rec.state==='recording')rec.stop();},45000);
   voice={stop:()=>{if(rec.state==='recording')rec.stop();},cancel:()=>{cancelled=true;if(rec.state==='recording')rec.stop();stopTracks();idle();}};
   rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
   rec.onerror=()=>{cancelled=true;clearTimeout(cap);stopTracks();idle();say('Recording failed. Type your edit instead.');};
   rec.onstop=()=>{clearTimeout(cap);stopTracks();if(cancelled)return;idle();const blob=new Blob(chunks,{type:rec.mimeType});if(!blob.size){say('No audio recorded.');return;}
    const filename=`voice-request-${uuid()}.${rec.mimeType.includes('mp4')?'m4a':rec.mimeType.includes('ogg')?'ogg':'webm'}`;
    audio={blob,filename};$('surface-audio').hidden=false;queue(`Voice recording: ${filename}`,`Selection: ${ids.slice(0,3).join(', ').slice(0,220)||'none'}. Download the recording and share it with Ace.`);say('Recording is ready to download and share with Ace. Nothing was sent.');};
   rec.start();mic.textContent='Stop recording';say('Recording for Ace. Tap Stop recording when done.');
  }catch{stream?.getTracks().forEach(t=>t.stop());if(voice===pending)idle();say('Could not open the microphone. Type your edit instead.');}
 }
 mic.onclick=()=>voice?voice.stop():listen();$('surface-record').onclick=()=>voice?voice.stop():recordAudio();
 return {view,mode,command,reset(){selection.clear();undo=[];redo=[];view();}};
}
