import {ownerAceClient} from './owner-ace.js';
import {areaSummary,inside,openingIntent,openingFor,openingLine,touchedWall,touches} from './plan-area.js';
const ns='http://www.w3.org/2000/svg';
const el=(type,attrs={})=>{const e=document.createElementNS(ns,type);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);return e;};
const line=(a,b,attrs)=>el('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],...attrs});
const polygon=p=>p.map(v=>v.join(',')).join(' ');
const title=s=>s[0].toUpperCase()+s.slice(1);
export function wirePlan({$,outlines,rooms,geometry,ops,commit,openTab,canEdit,showWork,scopedObjects,applyOwner}){
 const view=$('plan-view'), map=$('plan-map'), levelPick=$('plan-level'), selection=$('plan-selection'), clear=$('plan-clear'), unpaint=$('plan-unpaint'), input=$('plan-request'), send=$('plan-send'), result=$('plan-result'), undo=$('plan-undo');
 const names=outlines.map((_,i)=>i===0?'Ground floor':i===1?'Upstairs':`Level ${i+1}`);
 const areas=names.map(()=>({strokes:[],rooms:[],anchor:null})), past=names.map(()=>[]);
 let level=0, stroke, prev, pending, voice;
 const call=ownerAceClient(document.querySelector('meta[name="unreal-render-api"]')?.content??'/house3d-api');
 const report=text=>{result.textContent=text;};
 const touchedRooms=(a,l)=>rooms.filter(r=>r.level===l&&(a.rooms.includes(r)||r.poly.some(p=>touches(a,p))||a.strokes.some(s=>s.points.some(p=>inside(p,r.poly)))));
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
 const area=()=>areas[level], data=()=>geometry[level], open=()=>!view.hidden;
 levelPick.replaceChildren(...names.map((n,i)=>new Option(n,String(i))));
 function drawInk(){ink($('plan-ink'),area(),stroke);if(pending?.level===level)ink($('plan-work'),pending.area);}
 function scope(){const a=area(), usable=!!a.anchor;let text=usable?`Painted area · ${names[level]} · ~${areaSummary(a,outlines[level])} sq ft`:`Paint an area on the ${names[level].toLowerCase()}.`;
  if(usable){const near=[...new Set([...rooms.filter(r=>r.level===level&&(a.rooms.includes(r)||r.poly.some(p=>touches(a,p))||a.strokes.some(s=>s.points.some(p=>inside(p,r.poly))))).map(r=>title(r.name)),...data().features.filter(f=>f.active()&&touches(a,[(f.bounds[0]+f.bounds[2])/2,(f.bounds[1]+f.bounds[3])/2])).map(f=>f.name),...data().walls.filter(w=>w.cuttable&&w.active()&&touchedWall(a,w)).map(()=> 'Interior wall')])];if(near.length)text+=` · Touches ${near.slice(0,5).join(', ')}`;}
  selection.textContent=text;clear.disabled=!usable;unpaint.disabled=!past[level].length;send.disabled=!usable||!!pending;
 }
 function draw(){if(!open())return;const p=outlines[level], xs=p.map(q=>q[0]),ys=p.map(q=>q[1]), x=Math.min(...xs)-1.5,y=Math.min(...ys)-1.5, w=Math.max(...xs)-x+1.5,h=Math.max(...ys)-y+1.5;
  map.setAttribute('viewBox',`${x} ${y} ${w} ${h}`);map.dataset.level=level;
  const defs=el('defs'),cp=el('clipPath',{id:'plan-clip'});cp.append(el('polygon',{points:polygon(p)}));defs.append(cp);map.replaceChildren(defs,el('polygon',{class:'plan-floor',points:polygon(p)}));
  const group=el('g',{'clip-path':'url(#plan-clip)'}),rr=rooms.filter(r=>r.level===level);
  for(const r of rr){group.append(el('polygon',{class:'plan-room',points:polygon(r.poly)}));}
  for(const f of data().features.filter(f=>f.active())){const [x,y,X,Y]=f.bounds;group.append(el('rect',{class:f.opening?'plan-existing-opening':'plan-fixture',x,y,width:X-x,height:Y-y}));}
  group.append(el('g',{id:'plan-ink'}),el('g',{id:'plan-work','pointer-events':'none'}));map.append(group);
  for(const wall of data().walls.filter(w=>w.active())){
   const edits=ops().filter(o=>o.target===wall.id&&o.kind==='opening'), attrs={class:'plan-wall','stroke-width':Math.max(wall.depth,.12)};
   let point=wall.a;
   for(const e of edits.sort((a,b)=>a.station-b.station)){const [a,b]=openingLine(wall,e);map.append(line(point,a,attrs),line(a,b,{class:'plan-opening','data-plan-opening':e.openingType??'opening','stroke-width':Math.max(.15,wall.depth*.6)}));point=b;
    if(e.openingType==='door'){const tip=[a[0]-(b[1]-a[1]),a[1]+(b[0]-a[0])];map.append(line(a,tip,{class:'plan-swing'}),el('path',{class:'plan-swing',d:`M ${b.join(' ')} A ${e.w/12} ${e.w/12} 0 0 1 ${tip.join(' ')}`}));}
   }
   map.append(line(point,wall.b,wall.cuttable?{...attrs,'data-cuttable':'','data-length':wall.length}:attrs));
  }
  for(const r of rr.filter(r=>r.name!=='other')){const xx=r.poly.map(p=>p[0]),zz=r.poly.map(p=>p[1]);const l=el('text',{class:'plan-label',x:(Math.min(...xx)+Math.max(...xx))/2,y:(Math.min(...zz)+Math.max(...zz))/2});l.textContent=title(r.name==='stair'?'stairs':r.name);map.append(l);}
  drawInk();scope();
 }
 function remember(){past[level].push({strokes:[...area().strokes],rooms:[...area().rooms],anchor:area().anchor});if(past[level].length>24)past[level].shift();}
 function locate(e){const matrix=map.getScreenCTM();if(!matrix)return null; const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());return [p.x,p.y];}
 map.addEventListener('pointerdown',e=>{if(stroke||e.button!==0)return;const p=locate(e);if(!p||!inside(p,outlines[level]))return;e.preventDefault();map.setPointerCapture(e.pointerId);prev=[e.clientX,e.clientY];stroke={id:e.pointerId,radius:+$('plan-brush').value/2,points:[p],drag:false};drawInk();});
 map.addEventListener('pointermove',e=>{if(stroke?.id!==e.pointerId)return;if(Math.hypot(e.clientX-prev[0],e.clientY-prev[1])>3)stroke.drag=true;const p=locate(e),last=stroke.points.at(-1);if(!p)return;const n=Math.min(150,Math.ceil(Math.hypot(p[0]-last[0],p[1]-last[1])/.24));for(let k=1;k<=n&&stroke.points.length<1200;k++)stroke.points.push(last.map((x,i)=>x+(p[i]-x)*k/n));drawInk();});
 function stop(e){if(stroke?.id!==e.pointerId)return;const s=stroke;stroke=null;if(e.type==='pointerup'){
   const a=area(), p=s.points[0],r=!s.drag&&rooms.find(r=>r.level===level&&inside(p,r.poly));
   remember();if(r){if(!a.rooms.includes(r))a.rooms.push(r);}else {a.strokes.push({radius:s.radius,points:s.points});if(a.strokes.length>24)a.strokes.shift();}
   a.anchor=s.points[Math.floor(s.points.length/2)];if(!pending)report('');
  }drawInk();scope();}
 for(const e of ['pointerup','pointercancel','lostpointercapture'])map.addEventListener(e,stop);
 clear.onclick=()=>{remember();areas[level]={strokes:[],rooms:[],anchor:null};draw();input.focus({preventScroll:true});};
 unpaint.onclick=()=>{if(past[level].length){areas[level]=past[level].pop();draw();}};
 levelPick.onchange=()=>{stopVoice();stroke=null;level=+levelPick.value;if(!pending)report('');draw();};
 $('plan-form').onsubmit=async e=>{e.preventDefault();const text=input.value.trim();
  if(pending){report('Ace is already working on an area. Your new draft is still here.');return;}
  if(!text||!area().anchor){report('Paint an area and enter a request first.');return;}
  if(!canEdit()){report('Switch back to the editable model to make this change.');return;}
  const kind=openingIntent(text);
  if(kind){try{const op=openingFor(area(),data().walls.filter(w=>w.active()),kind,ops()),rev=commit(op,`Added ${kind==='opening'?'an':'a'} ${kind} · ${names[level]}`);if(rev.saved!==false)input.value='';draw();report(rev.message);receipt(rev);}catch(err){report(err.message);}return;}
  // Paint/room geometry stays in the original work area even if the user keeps editing.
  report('Sending this painted area to Ace…');
  const a=structuredClone(area()), l=level;pending={area:a,level:l};draw();
  let clear3D;
  try{
   clear3D=showWork(l,a);
   const near=touchedRooms(area(),l).map(r=>r.name).slice(0,8), short=p=>p.map(v=>+v.toFixed(1));
   const points=a.strokes.flatMap(s=>s.points.map(p=>[p,s.radius])).concat(a.rooms.flatMap(r=>r.poly.map(p=>[p,0])));
   const [x,z,X,Z]=points.reduce(([x,z,X,Z],[[p,q],r])=>[Math.min(x,p-r),Math.min(z,q-r),Math.max(X,p+r),Math.max(Z,q+r)],[Infinity,Infinity,-Infinity,-Infinity]);
   const context=`\n\nPainted area, ${names[l]} (level ${l}), x/z ft: center ${short(a.anchor)}, bounds ${short([x,z,X,Z])}. Touched rooms: ${near.join(', ')||'none identified'}.`;
   if(text.length+context.length>1000)throw Error('Shorten the request so Ace can receive it together with the painted area.');
   const payload={text:text+context,selection:scopedObjects(l,a),nearby:[]},request={payload};
   const id=crypto.randomUUID();let job=await call('submit',{id,scene:'900-w-live-oak-st',context:payload});
   const deadline=Date.now()+90000;
   while(['queued','running'].includes(job.status)&&Date.now()<deadline){
    report(job.status==='queued'?'Sent to Ace · queued for this painted area.':'Ace is working on this painted area…');
    await new Promise(r=>setTimeout(r,700));job=await call('status',{id});
   }
   if(job.status==='ready'){
    let edit;try{edit=applyOwner(job.plan,request);}catch(err){void call('ack',{id,success:false}).catch(()=>{});throw err;}
    void call('ack',{id,success:edit.saved!==false}).catch(()=>{});
    receipt(edit);if(edit.saved===false){report(edit.message+' This browser couldn’t save it. Your request is still here.');return;}
    if(input.value.trim()===text)input.value='';report('Done: '+edit.message);
   }else if(job.status==='failed')report('Ace couldn’t apply this request to the painted area. Nothing changed; your request is still here.');
   else report('Ace did not return an edit in time. Your request is still here.');
  }catch(err){report((err.message||'Could not contact Ace.')+' Your request is still here.');}
  finally{clear3D?.();pending=null;draw();}
 };
 function hide(){if(!open())return false;view.hidden=true;delete document.body.dataset.editMode;stopVoice();stroke=null;return true;}
 $('plan-close').onclick=()=>{hide();openTab(null);$('plan-toggle').focus({preventScroll:true});};
 $('plan-toggle').onclick=()=>{if(open()){$('plan-close').click();return;}view.hidden=false;document.body.dataset.editMode='plan';openTab('plan-panel');draw();};
 return {draw,open,hide,dictate};
}
