import * as T from 'three';
import {FT, IN, bounds} from './island-profile.js';
import {islandDefaults, cleanIsland, cleanStroke, compileIsland, parseIsland, materials} from './island-sculpt.js';
import {buildSculptedIsland, disposeIsland, islandCatalog} from './island-render.js';

export function wireIsland({$,canvas,scene,renderer,orbit,levels,floorY,planFocus,canStart,occluders,context,selected,commit,download,send,status}){
 const ortho=new T.OrthographicCamera(), perspective=new T.PerspectiveCamera(40,1,.05,300);
 const ray=new T.Raycaster(), plane=new T.Plane(new T.Vector3(0,1,0));
 const overlay=new T.Group();scene.add(overlay);
 const lineMat=new T.LineBasicMaterial({color:0x9d4d29,depthTest:false});
 let draft, view='', center, ink=[], pointer=null, mode='', options=[], raw=[], index=0, compiled, mesh, line, voice, sent, revision=0, dirty=false;
 const held=new Set();let originalOrbit;
 const form=$('is-refine'), level=()=>(+$('is-floor').value||0), y=()=>floorY(draft?.level??level());
 const tell=s=>{$('is-status').textContent=s;};
 const current=()=>!$('island-sculpt').hidden;
 const size=x=>Number((x/IN).toFixed(2));
 function stopVoice(){if(!voice)return;const v=voice;voice=null;$('is-mic').textContent='Dictate';v.abort();}
 function endPointer(){const p=pointer;pointer=null;if(p!=null&&canvas.hasPointerCapture(p))canvas.releasePointerCapture(p);}
 function releaseView(){endPointer();held.clear();if(view){orbit.enabled=originalOrbit;canvas.classList.remove('island-ink');$('view').classList.remove('island-plan');}view='';mode='';}
 function close(){revision++;$('is-close-loop').hidden=true;$('is-send').hidden=true;sent=null;stopVoice();releaseView();disposeIsland(mesh);mesh=null;line?.removeFromParent();line?.geometry.dispose();line=null;draft=null;compiled=null;ink=[];raw=[];options=[];dirty=false;sync();}
 function stage(which, action=''){if(!view){originalOrbit=orbit.enabled;orbit.enabled=false;}view=which;mode=action;canvas.classList.toggle('island-ink',!!mode);$('view').classList.add('island-plan');sync();}
 function layoutCamera(){const aspect=canvas.clientWidth/Math.max(1,canvas.clientHeight),h=Math.max(center.span/aspect,center.span*.62);ortho.left=-h*aspect/2;ortho.right=h*aspect/2;ortho.top=h/2;ortho.bottom=-h/2;ortho.near=.1;ortho.far=160;ortho.position.set(center.x,y()+70,center.z);ortho.up.set(0,0,-1);ortho.lookAt(center.x,y(),center.z);ortho.updateProjectionMatrix();ortho.updateMatrixWorld();
  if(draft){const extent=Math.max(draft.sculpt.w,draft.sculpt.d)/FT, v=Math.max(7,extent*.85/Math.min(1,aspect));perspective.position.set(draft.x+v*.82,y()+v*.60+2,draft.z+v*1.08);perspective.lookAt(draft.x,y()+1.5,draft.z);perspective.aspect=aspect;perspective.updateProjectionMatrix();}}
 function frame(){if(!view||!center)return false;layoutCamera();const hidden=occluders(draft?.level??level(),draft?.id,view);
  for(const n of hidden)n.visible=false;
  try{renderer.render(scene,view==='plan'?ortho:perspective);}finally{for(const n of hidden)n.visible=true;}
  if(dirty){drawInk();dirty=false;}return true;
 }
 function drawInk(){line?.geometry.dispose();line?.removeFromParent();line=null;if(view!=='plan')return;
  const ghost=ink.length?ink:draft&&raw.length?raw.map(([x,z])=>localToWorld(x,z)):[];
  if(ghost.length<2)return;line=new T.Line(new T.BufferGeometry().setFromPoints(ghost.map(([x,z])=>new T.Vector3(x/FT,y()+.02,z/FT))),lineMat);line.renderOrder=100;overlay.add(line);
 }
 function localToWorld(x,z){const a=draft.sculpt.yaw+draft.turn*Math.PI/2,c=Math.cos(a),s=Math.sin(a);return [draft.x*FT+x*c+z*s,draft.z*FT-x*s+z*c];}
 function start(action){if(!canStart()){tell('Use Orbit or leave Baked daylight before sketching.');return false;}
  const focus=planFocus(draft?.level??level());center=draft?{...focus,x:draft.x,z:draft.z}:focus;stage('plan',action);return true;}
 function refresh(){const spec=cleanIsland(draft.sculpt);draft={...draft,w:spec.w/IN,d:spec.d/IN,h:spec.h/IN,sculpt:spec};
  compiled=compileIsland(spec,islandCatalog,context(draft));disposeIsland(mesh);mesh=buildSculptedIsland(draft,compiled);mesh.position.set(draft.x,y(),draft.z);overlay.add(mesh);drawInk();sync();}
 function newDraft(s,x,z){return {type:'island',label:'Sculpted island',color:'#a8977d',level:level(),x,z,turn:0,sculpt:s};}
 function review(){const checks=compiled.clear, describe=(label,c)=>`${label}: ${c.mm==null?'not measured':c.status==='collision'?'overlaps a modeled obstacle or floor boundary':`${size(c.mm)} in nearest modeled clearance · ${c.limit/IN} in target${c.status==='review'?' · needs more room':''}`}.`;
  const rows=[describe('Work aisle',checks.work),describe('Walkway',checks.walk),`Seating: ${compiled.seatCapacity} full bays in the measured strip${compiled.knee===null?'':` · up to ${size(compiled.knee)} in to cabinet back`}.`,...compiled.issues.map(i=>i.message)];
  $('is-checks').replaceChildren(...rows.map(text=>{const li=document.createElement('li');li.textContent=text;return li;}));
  $('is-parts').textContent=`${compiled.cabinets.length} catalog boxes · ${compiled.panels.length} waterfall panels · ${size(draft.sculpt.w)} × ${size(draft.sculpt.d)} in top`;
 }
 function thumb(o,i){const btn=document.createElement('button');btn.type='button';btn.setAttribute('aria-pressed',String(i===index));btn.className='is-thumb';
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),p=document.createElementNS(svg.namespaceURI,'polygon'),bb=bounds(raw.length?raw:o.ring);svg.setAttribute('viewBox',`${bb.a-bb.w*.09} ${bb.b-bb.d*.15} ${bb.w*1.18} ${bb.d*1.3}`);svg.setAttribute('aria-hidden','true');p.setAttribute('points',o.ring.map(v=>v.join(',')).join(' '));svg.append(p);btn.append(svg,o.name);btn.title=`Up to ${size(o.deviation)} in from your sketch`;btn.onclick=()=>choose(i);return btn;}
 function sync(){form.hidden=!draft||!compiled;$('is-floor').disabled=!!draft||!!view;$('is-cancel').hidden=!view&&!draft;$('is-center').hidden=mode!=='place';$('is-views').hidden=!draft||mode==='place';$('is-options').hidden=!options.length;$('is-prev').disabled=$('is-next').disabled=options.length<2;
  $('is-plan').setAttribute('aria-pressed',String(view==='plan'));$('is-3d').setAttribute('aria-pressed',String(view==='3d'));
  $('is-edit').hidden=!selected()?.sculpt||!!draft;$('is-export').hidden=!compiled;$('is-apply').disabled=!draft||mode==='place';$('is-apply').textContent=draft?.id?'Apply changes':'Add island';
  $('is-thumbs').replaceChildren(...options.map(thumb));$('is-choice').textContent=options.length?`${index+1} / ${options.length} · up to ${size(options[index].deviation)} in from sketch`:'';
  if(form.hidden)return;
  for(const input of form.querySelectorAll('[data-is]')){const k=input.dataset.is;input.value=['w','d','h','radius','overhang','thickness'].includes(k)?size(draft.sculpt[k]):draft.sculpt[k];if(k==='radius')input.disabled=!['rectangle','rounded'].includes(draft.sculpt.family);}
  review();
 }
 function choose(i){index=(i+options.length)%options.length;const o=options[index],b=bounds(o.ring);draft.sculpt=cleanIsland({...draft.sculpt,family:o.family,w:b.w,d:b.d,radius:o.radius,ring:o.ring});refresh();tell(`${o.name} · use 3D to see the slab and cabinet layout.`);}
 const errors={small:'Draw one larger loop to trace the outside of the island.',open:'The ends are still apart. Close the outline or redraw.',crossing:'The outline crosses itself. Draw a single loop without crossing the line.',size:'That outline is outside the supported island size. Draw a larger or smaller loop.',complex:'This outline has too much detail. Try a simpler loop.'};
 function finishStroke(force=false){const max=36*FT/(canvas.clientWidth||1),result=cleanStroke(ink,Math.min(max,18*FT*(ortho.right-ortho.left)/(canvas.clientWidth||1)),{force});
  $('is-close-loop').hidden=result.code!=='open';if(result.code){tell(errors[result.code]);drawInk();return;}
  const [x,z]=result.origin.map(n=>n/FT);draft=newDraft({...islandDefaults(),yaw:-result.yaw},x,z);raw=[...result.raw,result.raw[0]];options=result.options;ink=[];stage('plan');choose(0);
 }
 function point(e){const b=canvas.getBoundingClientRect();plane.constant=-y();ray.setFromCamera(new T.Vector2(2*(e.clientX-b.x)/b.width-1,1-2*(e.clientY-b.y)/b.height),ortho);const hit=ray.ray.intersectPlane(plane,new T.Vector3());return hit&&[hit.x*FT,hit.z*FT];}
 function cancelStroke(){if(pointer!=null){endPointer();ink=[];drawInk();tell('Stroke canceled. Draw the outline again.');}}
 function take(e){e.preventDefault();e.stopImmediatePropagation();}
 canvas.addEventListener('pointerdown',e=>{if(!mode)return;take(e);held.add(e.pointerId);if(pointer!=null){cancelStroke();return;}if(held.size!==1||e.button!==0)return;pointer=e.pointerId;canvas.setPointerCapture(pointer);if(mode==='draw'){ink=[];dirty=true;$('is-close-loop').hidden=true;}const p=point(e);if(p)ink.push(p);},true);
 canvas.addEventListener('pointermove',e=>{if(!mode)return;take(e);if(e.pointerId!==pointer||mode!=='draw')return;const events=e.getCoalescedEvents?.()??[];
  for(const item of events.length?events:[e]){const p=point(item);if(p&&ink.length<2047&&(!ink.length||Math.hypot(p[0]-ink.at(-1)[0],p[1]-ink.at(-1)[1])>=3))ink.push(p);}dirty=true;},true);
 canvas.addEventListener('pointerup',e=>{if(!mode)return;take(e);held.delete(e.pointerId);if(e.pointerId!==pointer)return;const p=point(e);endPointer();if(!p)return;
  if(mode==='place'){ink=[];[draft.x,draft.z]=p.map(x=>x/FT);stage('plan');refresh();tell('Placed in the draft. Review the checks and add it when ready.');}else{ink.push(p);finishStroke();}},true);
 canvas.addEventListener('click',e=>{if(view)take(e);},true);
 canvas.addEventListener('dblclick',e=>{if(view)take(e);},true);
 canvas.addEventListener('pointercancel',e=>{held.delete(e.pointerId);if(e.pointerId===pointer)cancelStroke();},true);
 canvas.addEventListener('lostpointercapture',e=>{if(e.pointerId===pointer)cancelStroke();});
 window.addEventListener('pointerup',e=>held.delete(e.pointerId),true);
 window.addEventListener('pointercancel',e=>held.delete(e.pointerId),true);
 window.addEventListener('blur',()=>{cancelStroke();held.clear();stopVoice();});
 new ResizeObserver(cancelStroke).observe(canvas);
 window.addEventListener('keydown',e=>{if(view&&e.key==='Escape'){close();tell('Draft canceled. The design is unchanged.');e.preventDefault();e.stopImmediatePropagation();}},true);
 $('is-draw').onclick=()=>{close();$('is-close-loop').hidden=true;if(start('draw'))tell('Trace one loop on the kitchen floor. Finish where you started.');};
 $('is-starter').onclick=()=>{if(!canStart()){tell('Switch to Orbit first.');return;}close();const f=planFocus(level());draft=newDraft(islandDefaults(),f.x,f.z);start('place');refresh();tell('Tap the plan to place this starter, or use the kitchen center.');};
 $('is-center').onclick=()=>{if(mode!=='place')return;ink=[];stage('plan');refresh();tell('Placed at the kitchen center. Check for overlaps before adding.');};
 $('is-close-loop').onclick=()=>finishStroke(true);
 $('is-cancel').onclick=()=>{close();tell('Draft canceled. The design is unchanged.');};
 $('is-plan').onclick=()=>{stage('plan');drawInk();};$('is-3d').onclick=()=>{stage('3d');drawInk();};
 $('is-prev').onclick=()=>choose(index-1);$('is-next').onclick=()=>choose(index+1);
 function edit(o){if(!o?.sculpt||!canStart())return false;close();draft=structuredClone(o);start('');refresh();tell('Editing this sculpted island. Apply changes to save one history step.');return true;}
 $('is-edit').onclick=()=>edit(selected());
 function patch(spec){draft.sculpt=spec;options=[];raw=[];refresh();tell('Preview updated. Review the fit and clearances before saving.');}
 form.onchange=e=>{const k=e.target.dataset.is;if(!k)return;const v=e.target.value;
  try{if(v==='')throw Error('Enter a dimension.');const scaled=['w','d','h','radius','overhang','thickness'].includes(k),next={...draft.sculpt,[k]:scaled?+v*IN:k==='seats'?+v:v};if(k==='radius'&&next.family==='rectangle')next.family='rounded';patch(cleanIsland(next));}
  catch(err){sync();tell(err.message);}};
 $('is-apply').onclick=()=>{if(!draft||mode==='place')return;const message=commit(draft);if(!message){tell('Could not save this island. Reopen it if the design changed, or remove an item if the design is full.');return;}close();tell(message);status(message);};
 $('is-export').onclick=()=>{if(!compiled)return;const {spec,ring,panels,cabinets,issues,clear,seatCapacity}=compiled;const review={units:'mm (catalog box dimensions w/d/h in inches)',release:'Planning concept only; field measure and confirm material, supports, joints and hardware with fabricator',positionFeet:{x:draft.x,z:draft.z,level:draft.level},turn:draft.turn,spec,outline:ring,waterfallPanels:panels,cabinetSchedule:cabinets,issues,clearance:clear,seatCapacity};download(new Blob([JSON.stringify(review,null,2)],{type:'application/json'}),'island-planning-review.json');};
 $('is-words').onsubmit=async e=>{e.preventDefault();const input=$('is-text'),text=input.value.trim();if(!text)return;const result=parseIsland(text,draft?.sculpt??islandDefaults());
  if(!result.spec){tell(result.error);$('is-send').hidden=false;return;}
  if(!draft){if(!canStart()){tell('Switch to Orbit first.');return;}const f=planFocus(level());draft=newDraft(result.spec,f.x,f.z);start('place');refresh();tell('Tap the plan to place your island, or use the kitchen center.');}
  else patch(result.spec);input.value='';$('is-send').hidden=true;
 };
 $('is-send').onclick=async()=>{const input=$('is-text'),text=input.value.trim(),rev=revision;if(!text)return;const target=draft?.id??'new';sent??={};if(sent.text!==text||sent.target!==target)sent={text,target,id:globalThis.crypto.randomUUID()};$('is-send').disabled=true;tell('Sending to Ace…');
  try{await send(sent,draft?.id?draft.label:'Sculpt island draft');if(rev!==revision||!current())return;tell('Sent to Ace. The island was not changed.');if(input.value.trim()===text){input.value='';$('is-send').hidden=true;}sent=null;}
  catch{if(rev===revision&&current())tell('Could not reach Ace. Your description is still here; try again.');}finally{$('is-send').disabled=false;}};
 const Speech=window.SpeechRecognition??window.webkitSpeechRecognition;
 $('is-mic').hidden=!Speech;
 $('is-mic').onclick=()=>{if(voice){stopVoice();tell('Dictation stopped.');return;}try{const v=new Speech();voice=v;v.lang='en-US';v.onresult=e=>{if(voice!==v)return;const input=$('is-text');input.value=[input.value,e.results[0][0].transcript].filter(Boolean).join(' ').slice(0,600);tell('Review the transcript, then tap Preview changes.');};v.onerror=()=>{if(voice===v){stopVoice();tell('Dictation unavailable. Type the change or use keyboard dictation.');}};v.onend=()=>{if(voice===v){voice=null;$('is-mic').textContent='Dictate';}};v.start();$('is-mic').textContent='Stop dictation';tell('Listening. Your browser may process audio online.');}catch{stopVoice();tell('Dictation unavailable. Type the change or use keyboard dictation.');}};
 levels.forEach((_,i)=>$('is-floor').add(new Option(i===0?'Ground floor':`Floor ${i+1}`,i)));
 Object.keys(materials).forEach(k=>$('is-material').add(new Option(k[0].toUpperCase()+k.slice(1),k)));
 $('is-center').hidden=true;
 return {edit,frame,busy:()=>!!view,closeIfBusy:()=>{if(view)close();},selection:()=>{if(current()&&!draft)sync();},tabShown:()=>{if(!current())close();else sync();}};
}
