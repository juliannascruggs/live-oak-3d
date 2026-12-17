import {ownerAce} from './owner-ace.js';
import {parseRequest,colorValue,productDetails,webURL} from './design-request.js';
import {roomKey,tileGuide,polygonContains} from './design-surfaces.js';

export function wireDesignTools(ctx){
 const {$,T,root,canvas,camera,rooms,levels,built,palette,productImage,newObject,add,redraw,persist,tab,measureAt,clearPoints,setFloor,orbitMode,focusView,download,status,installMaterial,surfaceSources,design,visible,onMeasure}=ctx;
 const result=text=>{$('ace-result').textContent=text;status(text);};
 let pending=null,busy=false,guide=null,anchor=null;
 const scopeFor=where=>{
  if(!where)return '';
  const floor=where.match(/^(ground|first|upper|second|floor (\d+))(?: floor)?$/);
  if(floor){const i=floor[2]?+floor[2]-1:/upper|second/.test(where)?1:0;if(levels[i])return `floor:${i}`;}
  const match=rooms.filter(r=>r.name.toLowerCase()===where||r.id.toLowerCase()===where);
  return match.length===1?roomKey(match[0]):null;
 };
 function queueView(){
  $('request-list').replaceChildren(...design().requests.map(r=>{const li=document.createElement('li');li.textContent=`${r.text} — ${r.reason}`;return li;}));
  $('request-download').disabled=!design().requests.length;
 }
 function queue(text,reason){
  if(design().requests.length>=200){result('The queue is full. Your request is still in the box.');return false;}
  design().requests.push({text,reason});const saved=ctx.saveDesign();queueView();$('ace-request').value='';result(saved?'Saved for Ace on this browser. Download the queue to share it.':'Queued for this session only. Download the requests to keep them.');return true;
 }
 $('request-download').onclick=()=>download(new Blob([JSON.stringify(design().requests,null,2)],{type:'application/json'}),'design-requests.json');
 const cabinetIds=() => [...built.cabinets.values()].filter(r=>r.parts.some(({m})=>m.visible)).map(r=>r.id).concat(...design().objects.filter(o=>['cabinet','island'].includes(o.type)&&!o.sculpt).map(o=>`object/${o.id}`));
 function updateCabinets(ids,patch,image){
  if(!ids.length)throw Error('No cabinet runs in this house.');
  for(const id of ids){
   if(id.startsWith('object/')){const o=design().objects.find(o=>`object/${o.id}`===id);Object.assign(o,patch);if(image)surfaceSources().set(id,image);else if(patch.finish)surfaceSources().delete(id);}
   else{Object.assign(design().cabinets[id]??={},patch);if(image)surfaceSources().set(`cabinet/${id}`,image);else if(patch.finish)surfaceSources().delete(`cabinet/${id}`);}
  }
  redraw();persist('Updated cabinets');result(`Updated ${ids.length} cabinet run${ids.length===1?'':'s'}.`);
 }
 const runs=$('cabinet-run');
 function cabinetView(){const before=runs.value,ids=cabinetIds();$('cabinet-form').hidden=!ids.length;
  runs.replaceChildren(new Option('All cabinet runs',''),...ids.map(id=>new Option(built.cabinets.get(id)?.label||design().objects.find(o=>`object/${o.id}`===id)?.label,id)));runs.value=ids.includes(before)?before:'';}
 $('cabinet-finish').replaceChildren(new Option('Keep current finish',''),...Object.entries(palette).filter(([k])=>k!=='custom').map(([k,p])=>new Option(p[0],k)));
 runs.onchange=()=>{const id=runs.value,r=built.cabinets.get(id),v=id.startsWith('object/')?design().objects.find(o=>`object/${o.id}`===id):design().cabinets[id];$('cabinet-depth').value=v?.d??r?.d??'';$('cabinet-height').value=v?.h??r?.h??'';$('cabinet-color').value=v?.color??'';$('cabinet-finish').value=v?.finish?.key==='custom'?'':v?.finish?.key??'';};
 $('cabinet-form').onsubmit=e=>{e.preventDefault();const raw=$('cabinet-color').value.trim(),color=colorValue(raw),d=+$('cabinet-depth').value,h=+$('cabinet-height').value,k=$('cabinet-finish').value;
  if(raw&&!color){status('Enter a color such as navy or #123456.');return;}
  const patch={...(d?{d}:{}),...(h?{h}:{}),...(color?{color}:{}),...(k?{finish:{key:k,w:palette[k][1],l:palette[k][2]}}:{})};
  if(Object.keys(patch).length)updateCabinets(runs.value?[runs.value]:cabinetIds(),patch);
 };
 function replacement(command){
  const alias={oven:['oven','range'],range:['range','oven'],refrigerator:['fridge','refrigerator'],fridge:['fridge','refrigerator']};
  const kinds=alias[command.item]??[command.item], options=built.appliances.filter(o=>o.m.visible&&kinds.includes(o.kind));
  const placed=design().objects.filter(o=>kinds.some(k=>new RegExp(`\\b${k}\\b`,'i').test(o.label)));
  if(placed.length+options.length!==1)throw Error('I could not identify one existing item to replace.');
  return {source:options[0],placed:placed[0]};
 }
 async function applyProduct(c,p,image){
  const prev=design().productDetails?.[c.url]??{};
  (design().productDetails??={})[c.url]={...prev,...Object.fromEntries(['title','w','d','h','l','image','price','priceUnit','priceDate','coverage'].filter(k=>p[k]!=null).map(k=>[k,p[k]]))};
  if(c.kind==='object'){
   const {source,placed}=c.replace?replacement(c):{};
   const type=['sofa','chair','table','furniture'].includes(c.item)?'furniture':'appliance';
   const item=placed||newObject(type,source?.level??0);
   Object.assign(item,{type,w:p.w,d:p.d,h:p.h,label:String(p.title||c.item).slice(0,60),productUrl:c.url});
   if(source)Object.assign(item,{x:source.x,z:source.z,turn:source.turn,baseY:source.y,replaces:source.id});
   if(placed){redraw();persist(`Updated ${item.label}`);}else add(item);
   result(`${c.replace?'Replaced':'Added'} ${item.label} · ${p.w} × ${p.d} × ${p.h} in.`);return;
  }
  const finish={key:'custom',w:p.w,l:p.l,url:p.image,productUrl:c.url};if(image)ctx.cacheImage(p.image,image);
  if(c.kind==='cabinet'){updateCabinets(cabinetIds(),{...(c.d?{d:c.d}:{}),...(c.h?{h:c.h}:{}),...(c.color?{color:c.color}:{}),finish},image);return;}
  installMaterial(c.surface,c.scope,finish,image);result(`Applied ${String(p.title||'product finish').slice(0,80)} · ${p.w} × ${p.l} in.`);
 }
 const valid=(n,max)=>typeof n==='number'&&Number.isFinite(n)&&n>=1&&n<=max;
 function ask(c,p,text,missing,needsImage){
  pending={c,p,text,missing,needsImage};tab('ace');$('product-missing').hidden=false;$('product-image-field').hidden=!needsImage;$('product-image').required=needsImage;$('product-image').value='';
  $('product-question').textContent='The product page did not provide all the details. Fill in the missing information once, or save this request for Ace.';
  $('product-dimensions').replaceChildren(...missing.map(k=>{const l=document.createElement('label'),el=document.createElement('input');l.textContent=`${{w:'Width',d:'Depth',h:'Height',l:'Length'}[k]} (in)`;Object.assign(el,{name:k,type:'number',min:1,max:c.kind==='object'?600:240,step:'any',required:true});l.append(el);return l;}));
  $('ace-submit').disabled=true;
 }
 function closePending(){pending=null;$('product-missing').hidden=true;$('ace-submit').disabled=false;}
 async function resolveProduct(c,text){
  if(busy||pending){status('Finish the current product first.');return false;}
  busy=true;$('ace-submit').disabled=true;result('Reading the product page…');
  try{
   if(c.kind==='surface'){c.scope??=scopeFor(c.where);if(c.scope===null)throw Error('I could not identify that room or floor.');}
   if(c.kind==='object'&&c.replace)replacement(c);
   const known=design().productDetails?.[c.url]||{};
   let p;try{p={...await productDetails(c.url),...known};}catch{p={...known};}
   if(c.kind!=='object')p.l??=p.d;
   const keys=c.kind==='object'?['w','d','h']:['w','l'];
   const missing=keys.filter(k=>!valid(p[k],c.kind==='object'?600:240));
   let image;if(c.kind!=='object'&&webURL(p.image)){try{image=await productImage(p.image);}catch{/* ask for a usable image */}}
   const needsImage=c.kind!=='object'&&!image;
   if(missing.length||needsImage){ask(c,p,text,missing,needsImage);return false;}
   await applyProduct(c,p,image);return true;
  }catch(e){queue(text,e.message);return false;}
  finally{busy=false;$('ace-submit').disabled=!!pending;}
 }
 $('product-missing').onsubmit=async e=>{e.preventDefault();if(!pending||busy)return;busy=true;e.submitter.disabled=true;
  const {c,p,text,missing,needsImage}=pending;
  try{
   for(const k of missing)p[k]=+e.currentTarget.elements[k].value;
   if(needsImage)p.image=webURL($('product-image').value.trim());
   const img=c.kind==='object'?null:await productImage(p.image);
   await applyProduct(c,p,img);
   const details=Object.fromEntries(['w','l','d','h','image','title','price','priceUnit','priceDate','coverage'].filter(k=>p[k]!=null).map(k=>[k,k==='title'?String(p[k]).slice(0,150):p[k]]));
   (design().productDetails??={})[c.url]=details;ctx.saveDesign();closePending();$('ace-request').value='';
  }catch{closePending();queue(text,'Could not use the product details provided.');}
  finally{busy=false;e.submitter.disabled=false;}
 };
 $('queue-pending').onclick=()=>{if(pending&&!busy){const {text}=pending;closePending();queue(text,'Missing product details.');}};
 async function applyRequest(text){
  if(!text||pending||busy)return false;
  const choices=$('ace-choices'),undo=$('ace-undo');choices.hidden=true;choices.replaceChildren();undo.hidden=true;
  const beforeIsland=ctx.historyIndex(), island=ctx.islandCommand?.(text);
  if(island){const token=ctx.historyToken();undo.hidden=ctx.historyIndex()===beforeIsland;undo.onclick=()=>{undo.hidden=true;result(ctx.undoAce(beforeIsland,token)?'Undid island change.':'Use History to undo an earlier edit.');};result(island);return true;}
  const showEdit=(before,label)=>{
   const after=ctx.historyIndex();choices.hidden=true;choices.replaceChildren();undo.hidden=after===before;const token=ctx.historyToken();
   undo.onclick=()=>{undo.hidden=true;result(ctx.undoAce(before,token)?`Undid: ${label}`:'Use History to undo an earlier edit.');};
   result(`${label}.`);return true;
  };
  const selected=ctx.selectedAce(text);
  const c=parseRequest(text,palette);
  if(selected?.command&&!selected.named){
   const before=ctx.historyIndex(), label=selected.apply();
   if(label)return showEdit(before,label);
   const tip=selected.command.kind==='duplicate'||selected.command.kind==='resize'?'Try this on a placed object.':selected.command.kind==='delete'?'Select the whole object to remove it.':selected.command.kind==='rotate'?'Select only whole objects that can rotate.':selected.command.kind==='move'?'Select only movable objects (or use Pull in / Push out on faces).':'Choose a finish or select an editable face.';
   result(`That change can’t be applied to ${selected.name}. ${tip}`);return false;
  }
  if(!c&&ctx.shopText?.(text)){result('Choose a product in Shop.');return true;}
  const local=c?false:await ctx.surfaceCommand(text);if(local!==false){result($('surface-result').textContent);return local===true;}
  if(!c){
   const edit=ctx.aceTargets(text);
   if(!edit){result(selected?`Selected: ${selected.name}. Try “paint it sage” or “move it 6 inches right”.`:'Try naming one object and what to do with it, for example “remove the cabinet in the primary bedroom.”');return false;}
   const finish=o=>{
    if(edit.command.kind==='describe'){result(`That matches ${o.name}.`);choices.hidden=true;choices.replaceChildren();return true;}
    const before=ctx.historyIndex(), label=ctx.aceApply(edit.command,o);
    if(!label){result('That change did not apply. Try a different size or select the object again.');return false;}
    return showEdit(before,label);
   };
   if(edit.options.length===1)return finish(edit.options[0]);
   if(edit.options.length>1&&edit.options.length<=4){
    const textAtSubmit=$('ace-request').value.trim();
    result('Which one?');choices.hidden=false;
    edit.options.forEach(o=>{const button=document.createElement('button');button.type='button';button.textContent=o.name;button.onpointerenter=button.onfocus=()=>ctx.previewAce(o);
     button.onclick=()=>{if($('ace-request').value.trim()!==textAtSubmit){choices.hidden=true;result('Submit your updated request first.');return;}
      if(finish(o))$('ace-request').value='';};choices.append(button);});
   }else result(edit.options.length?'Several objects match. Add a room or a nearby landmark.':'No matching object in this model. Try its room or select it and say “delete this.”');
   return false;
  }
  if(c.url)return resolveProduct(c,text);
  const finish=c.finish&&{key:c.finish,w:palette[c.finish][1],l:palette[c.finish][2]};
  if(c.kind==='surface'){
   const scope=scopeFor(c.where);
   if(scope===null||scope&&!['floors','interior'].includes(c.surface)){result('I could not identify one matching room or floor for that finish.');return false;}
   installMaterial(c.surface,scope,finish);result(`Applied ${palette[c.finish][0]}.`);return true;
  }
  try{updateCabinets(cabinetIds(),{...(c.d?{d:c.d}:{}),...(c.h?{h:c.h}:{}),...(c.color?{color:c.color}:{}),...(finish?{finish}:{})});return true;}
  catch(e){return queue(text,e.message);}
 }
 const base=document.querySelector('meta[name="unreal-render-api"]')?.content??'/house3d-api';
 const runOwnerAce=ownerAce({$,base,prepare:ctx.prepareOwnerAce,result});
 let sending=false;
 $('ace-form').onsubmit=async e=>{
  e.preventDefault();const input=$('ace-request'),text=input.value.trim();if(!text||sending||busy||pending)return;
  const local=ctx.contextShop?.(text);if(local){if(local===true){input.value='';$('ace-delivery').textContent='';result('');}else result(local);return;}
  const correction=ctx.localRestorePosition?.(text)??ctx.localRoomCorrection?.(text);
  if(correction){
   $('ace-delivery').textContent='';$('ace-choices').hidden=true;result(correction.message);
   const undo=$('ace-undo');undo.hidden=!correction.undo;undo.onclick=()=>{undo.hidden=true;result(correction.undo()?'Edit undone.':'Use History to undo an earlier edit.');};
   if(correction.saved)input.value='';
   return;
  }
  const fit=ctx.localCabinetFit?.(text);
  if(fit){
   $('ace-delivery').textContent='';$('ace-choices').hidden=true;
   const undo=$('ace-undo');undo.hidden=!fit.changed;
   undo.onclick=()=>{undo.hidden=true;result(fit.undo?.()?'Undid cabinet fit.':'Use History to undo an earlier edit.');};
   result((fit.changed?'Done: ':'')+fit.message+(fit.saved===false?' · Browser save unavailable':''));
   if(fit.ok)input.value='';return;
  }
  sending=true;$('ace-submit').disabled=true;
  const receipt=$('ace-delivery');receipt.textContent='';
  try{
   const before=ctx.historyIndex();
   const fallbackFirst=!/https?:\/\//.test(text)&&/\b(?:and|then|swap|rename|relabel|call|label|shelves|shelving|pendants?|overhang|opening)\b/i.test(text);
   if(!fallbackFirst&&(ctx.selectedAce(text)?.command||/https?:\/\//.test(text))){
    if(await applyRequest(text)){
     if(ctx.historyIndex()!==before)result(`Done: ${$('ace-result').textContent}`);
     if(input.value.trim()===text)input.value='';return;
    }
    if(pending||!$('ace-choices').hidden||(()=>{const s=ctx.selectedAce(text);return s?.command&&!s.named;})())return;
   }
   const request=ctx.instantContext(text);
   const fallback=()=>{void runOwnerAce({...request,baseline:ctx.ownerBaseline(),payload:ctx.ownerContext(request)},input,crypto.randomUUID(),ctx.ownerWorkArea(request));};
   if(fallbackFirst){fallback();return;}
   result('Ace is checking the edit…');
   let answer;
   try{
    const response=await fetch(base+'/interpret',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',redirect:'error',body:JSON.stringify(request.payload),signal:AbortSignal.timeout(4500)});
    if(response.ok)answer=await response.json();
   }catch{/* Authenticated fallback is independent of the instant provider response. */}
   if(!answer?.ops?.length||answer.ops[0]?.op==='reply'){fallback();return;}
   if(ctx.historyToken()!==request.token){result('The design or selection changed. Your request is still here; submit it again to use the current selection.');return;}
   let edit;
   try{edit=ctx.applyInstant(answer.ops,request);}catch{fallback();return;}
   if(!edit.ok){fallback();return;}
   const undo=$('ace-undo');undo.hidden=!edit.changed;
   undo.onclick=()=>{undo.hidden=true;result(edit.undo?.()?'Undid the edit.':'Use History to undo an earlier edit.');};
   result((edit.changed?'Done: ':'')+edit.message+(edit.saved===false?' · Browser save unavailable':''));
   if(edit.saved!==false&&input.value.trim()===text)input.value='';
   }catch(error){result(error.name==='TimeoutError'?'The edit timed out. Your request is still here.':error.message||'Could not apply the edit.');}
  finally{sending=false;$('ace-submit').disabled=!!pending;}
 };
 function stripHiddenSources(src,clone){
  for(let i=src.children.length-1;i>=0;i--){const original=src.children[i],copy=clone.children[i];if(ctx.pruneSurface(original)||built.appliances.some(a=>a.m===original&&!a.m.visible))copy.removeFromParent();else stripHiddenSources(original,copy);}
 }
 function clearScale(){if(guide){for(const m of guide.children){m.geometry.dispose();m.material.dispose();}guide.removeFromParent();guide=null;}anchor=null;$('scale-label').hidden=true;$('measure-scale').hidden=true;}
 function showScale(hit,s){clearScale();clearPoints();const normal=hit.face.normal.clone().transformDirection(hit.object.matrixWorld);
  const points=tileGuide(hit.point,s,normal);guide=new T.Group();guide.name='Tile scale check';ctx.scene.add(guide);
  for(const [name,pointsList] of Object.entries(points)){const geometry=new T.BufferGeometry().setFromPoints(pointsList);const mat=new T.LineBasicMaterial({color:name==='tile'?0xc55220:0x254333,depthTest:false});const line=name==='marks'?new T.LineSegments(geometry,mat):new T.Line(geometry,mat);line.name=name;line.renderOrder=90;guide.add(line);}
  anchor=points.tile[0];$('scale-label').textContent=`${s.w} × ${s.l} in ${s.productUrl&&s.key?.startsWith('floors/room:')?'module':'tile'} · 2 ft ruler`;$('scale-label').hidden=false;
  $('measure-scale').hidden=false;$('measure-scale').onclick=()=>{clearPoints();points.ruler.forEach(measureAt);};
 }
 function finishFor(hit){const d=hit.object.userData,face=d.finishFaces?.findLast(f=>f.start<=hit.faceIndex*3);
  const s=face||d.designFinish||design().finishes[d.surface];return s?.w&&s?.l?s:null;}
 canvas.addEventListener('pointerup',e=>{if(!$('scale-pick').dataset.armed||$('measure-panel').hidden)return;
  const hit=ctx.ray(e).intersectObject(root,true).find(h=>visible(h.object)&&finishFor(h));
  if(hit){delete $('scale-pick').dataset.armed;showScale(hit,finishFor(hit));}else status('Tap a visible finished surface.');
 });
 $('scale-check').onclick=()=>{
  const g=$('surface').value,scope=$('surface-scope').value;const room=rooms.find(r=>roomKey(r)===scope);const floor=room?.level??(scope.startsWith('floor:')?+scope.slice(6):0);
  orbitMode();setFloor(floor===0?'ground':'cut');onMeasure();
  if(g==='floors'){
   const candidates=[];levels[floor]?.traverse(m=>{if(m.userData.surface==='floors'&&(!room||m.userData.roomScope===scope))candidates.push(m);});
   const patch=built.patches.children.find(m=>m.userData.roomScope===scope);if(patch)candidates.unshift(patch);
   for(const m of candidates){m.updateWorldMatrix(true,false);const b=new T.Box3().setFromObject(m);const ctr=b.getCenter(new T.Vector3());
    const guesses=room?[ctr,...room.poly.map(([x,z])=>new T.Vector3((x+ctr.x)/2,ctr.y,(z+ctr.z)/2))]:[ctr,...[.25,.75].flatMap(u=>[.25,.75].map(v=>new T.Vector3(T.MathUtils.lerp(b.min.x,b.max.x,u),ctr.y,T.MathUtils.lerp(b.min.z,b.max.z,v))))];
    for(const pos of guesses){if(room&&!polygonContains(room.poly,pos.x,pos.z))continue;
     const hit=new T.Raycaster(new T.Vector3(pos.x,b.max.y+.1,pos.z),new T.Vector3(0,-1,0)).intersectObject(m)[0];if(!hit)continue;
     focusView([pos.x+3,b.max.y+9,pos.z+6],[pos.x,b.max.y,pos.z]);showScale(hit,finishFor(hit));return;
    }
   }
  }
  $('scale-pick').dataset.armed='true';status('Tap the finished surface to show one tile and a ruler.');
 };
 $('scale-pick').onclick=()=>{$('scale-pick').dataset.armed='true';status('Tap a finished surface to check its scale.');};
 $('clear-measure').addEventListener('click',clearScale);
 function updateScale(){if(!anchor)return;if($('measure-panel').hidden){clearScale();return;}
  const p=anchor.clone().project(camera),label=$('scale-label');label.hidden=p.z>1||p.z< -1||Math.abs(p.x)>1||Math.abs(p.y)>1;label.style.left=`${(p.x+1)*canvas.clientWidth/2}px`;label.style.top=`${(1-p.y)*canvas.clientHeight/2}px`;
 }
 return {queue,applyRequest,queueView,resolveProduct,stripHiddenSources,updateScale,cabinetView};
}
