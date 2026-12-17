import {keptDesigns,keptURL,readKept} from './kept-designs.js';
import defaults from './scene-index.js';

const terrainAPI='https://api.designease.org/house3d-api/scene';
const registry='design-studio-scenes-v1';
const publicSite=!!document.querySelector('meta[name="designease-public"]');
const idPattern=/^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const sceneKey=id=>id==='900-w-live-oak-st'?'live-oak-design-v1':`design-scene:${id}`;
const longWords='north south east west street avenue road drive lane court circle place terrace boulevard trail parkway apartment unit building'.split(' ');
const shortWords='n s e w st ave rd dr ln ct cir pl ter blvd trl pkwy apt apt bldg'.split(' ');
const aliases=new Map(longWords.map((word,i)=>[word,shortWords[i]]));
export function addressId(value){
 const street=value.trim().replace(/[, ]+austin(?:[, ]+(?:tx|texas))?(?:\s+\d{5}(?:-\d{4})?)?$/i,'').replace(/[.,]/g,'').replace(/#/g,' apt ');
 return (street.toLowerCase().match(/[a-z0-9]+(?:-[a-z0-9]+)*/g)||[]).map(w=>aliases.get(w)??w).join('-');
}
export function sceneURL(id){const u=new URL(location.href);u.search='';u.hash='';if(id)u.searchParams.set('scene',id);return u.href;}
function read(){try{return JSON.parse(localStorage.getItem(registry))??{};}catch{return {};}}
function save(id,patch){const all=read();all[id]={...all[id],...patch};localStorage.setItem(registry,JSON.stringify(all));}
const defaultScene=id=>defaults.find(s=>s.id===id);
export function findScene(id){
 if(!idPattern.test(id??''))return null;
 const local=read()[id], scene=defaultScene(id)??(typeof local?.address==='string'?{id,address:local.address,generated:true,job:true}:null);
 return scene&&!local?.deleted?{...scene,name:local?.name}:null;
}
const partNames=['house','facades','site'];
export async function sceneParts(scene){
 // Published pages carry the versioned scene parts inside the encrypted HTML.
 const embedded=scene?.generated&&!scene.job&&document.getElementById(`scene-parts-${scene.id}`);
 if(embedded){const parts=JSON.parse(embedded.textContent);return partNames.map(n=>parts[n]);}
 const base=scene?.job?`./api/scene/${scene.id}/`:scene?`./data/scenes/${scene.id}/`:'./data/';
 return Promise.all(partNames.map(n=>fetch(`${base}${n}.json`).then(r=>{if(!r.ok)throw Error(n);return r.json();})));
}

export function showScenes($, notice=''){
 const form=$('scene-form'), input=$('scene-address'), status=$('scene-status'), list=$('scene-list'), stages=$('scene-stages'), dialog=$('scene-manage');
 const pendingKey='design-studio-pending-scene';
 document.querySelector('main').hidden=true;$('scene-selector').hidden=false;
 document.querySelector('h1').textContent='Scenes';document.title='Scenes · Design Studio';
 document.querySelector('.edition').textContent='AUSTIN, TX';status.textContent=notice;
 if(publicSite){$('scene-form-heading').textContent='Design on an Austin lot';$('lot-intro').hidden=false;form.querySelector('button').textContent='See lot in 3D';}
 const invalid=$('scene-address-error'), submit=form.querySelector('button'), cancel=$('lot-cancel');
 const addressError=message=>{invalid.textContent=message;invalid.hidden=!message;if(message)input.setAttribute('aria-invalid','true');else input.removeAttribute('aria-invalid');if(publicSite)submit.disabled=!!message;};
 if(publicSite)submit.disabled=!input.value.trim();
 const tag=(type,text)=>{const el=document.createElement(type);el.textContent=text;return el;};
 function render(){
  const rows=[...new Set([...defaults.map(s=>s.id),...Object.keys(read())])].map(findScene).filter(Boolean);
  list.replaceChildren(...rows.map(row=>{
   const li=tag('li',''), text=tag('div',''), open=tag('a',row.name||row.address);
   open.href=sceneURL(row.id);text.append(open);
   if(publicSite&&row.id==='900-w-live-oak-st')text.append(tag('small','Example'));
   if(row.name)text.append(tag('small',row.address));
   if(row.generated)text.append(tag('small',publicSite?'Saved on this browser · preview requires the private scene service':'Permit-based preview'));
   if(publicSite&&row.job)open.removeAttribute('href');
   const actions=tag('div','');actions.className='scene-actions';
   for(const action of ['Rename','Delete']){
    const b=tag('button',action);b.type='button';b.onclick=()=>manage(row,action);actions.append(b);
   }
   li.append(text,actions);return li;
  }));
  const kept=publicSite?keptDesigns():[];
  for(const {id,design} of kept){
   const li=tag('li',''),detail=tag('div',''),link=tag('a',`${design.bundle.site.address} · ${design.houses[design.active].name}`);
   link.href=keptURL(id);detail.append(link,tag('small','Saved on this browser'));li.append(detail);list.prepend(li);
  }
  if(!rows.length&&!kept.length)list.append(tag('li','No saved scenes yet.'));
 }
 function manage(row,action){
  const removing=action==='Delete', name=$('scene-name');
  $('scene-action-title').textContent=`${action} scene`;
  $('scene-action-note').textContent=removing?`Remove ${row.name||row.address} and its local design edits and History from this browser?`:row.address;
  $('scene-name-label').hidden=removing;name.required=!removing;name.value=row.name||'';
  $('scene-confirm').textContent=removing?'Delete scene':'Save name';
  $('scene-cancel').onclick=()=>dialog.close();
  $('scene-manage-form').onsubmit=e=>{e.preventDefault();try{
   save(row.id,removing?{deleted:true,name:''}:{name:name.value.trim()});
   if(removing){const key=sceneKey(row.id);localStorage.removeItem(key);localStorage.removeItem(`${key}:views`);}dialog.close();render();
  }catch{dialog.close();status.textContent='This browser could not update the scene.';}};
  dialog.showModal();
 }
 const suggestions=$('scene-addresses');let timer, query;
 function options(values){suggestions.replaceChildren(...[...new Set(values)].map(s=>new Option(s,s)));}
 input.addEventListener('input',()=>{
  if(publicSite){addressError('');submit.disabled=!input.value.trim();}
  clearTimeout(timer);query?.abort();const value=input.value.trim(), id=addressId(value);
  const matches=defaults.filter(s=>s.id.startsWith(id)).map(s=>s.address);options(matches);
  const parsed=id.match(/^(\d+)-([a-z][a-z0-9-]{1,})$/);if(!parsed)return;
  timer=setTimeout(async()=>{
   query=new AbortController();const [_,number,street]=parsed;
   const params=new URLSearchParams({$select:'distinct full_street_name',$where:`address=${number} AND starts_with(full_street_name,'${number} ${street.replaceAll('-',' ').toUpperCase()}')`,$limit:'7'});
   try{const r=await fetch(`https://data.austintexas.gov/resource/9s7j-tygf.json?${params}`,{signal:query.signal});if(!r.ok)return;
    const rows=await r.json();if(input.value.trim()===value)options([...matches,...rows.filter(r=>r.full_street_name).map(r=>`${r.full_street_name}, Austin, TX`)]);
   }catch{/* Suggestions are optional; the entered address remains usable. */}
  },350);
 });
 const busy=on=>{form.querySelector('button').disabled=on;input.readOnly=on;};
 const showStages=items=>{stages.hidden=false;stages.replaceChildren(...items.map(s=>tag('li',`${s.label}: ${s.status}`)));};
 const session=(value)=>{try{if(value===null)sessionStorage.removeItem(pendingKey);else if(value)sessionStorage.setItem(pendingKey,value);return sessionStorage.getItem(pendingKey);}catch{return null;}};
 async function watch(id){
  if(!idPattern.test(id))return;busy(true);
  try{while(true){
   const r=await fetch(`./api/scene/${id}`,{cache:'no-store'});if(!r.ok)throw Error();
   const job=await r.json();showStages(job.stages);
   if(job.state==='ready'){
    try{save(id,{address:job.address,deleted:false});}catch{status.textContent='The preview is built, but this browser could not save it.';break;}
    input.value='';render();status.textContent=`${job.message} Open it from Saved scenes.`;break;
   }
   if(job.state==='failed'){status.textContent=job.message;break;}
   status.textContent='Looking up permit plans…';await new Promise(resolve=>setTimeout(resolve,1500));
  }session(null);}catch{status.textContent='Scene service unavailable. Existing saved scenes are still listed.';}
  finally{busy(false);}
 }
 async function publicTerrain(address){
  if(form.querySelector('button').disabled)return;
  if(address.length>120||!/^[A-Za-z0-9 ,.\-'#]+$/.test(address)||/,\s*(?!Austin\b|#|Apt\b|Unit\b|Bldg\b|TX\b|Texas\b|[0-9]{5}\b)[A-Za-z]/i.test(address)){
   status.textContent='';addressError('Enter an Austin street number and name, not an address in another city.');input.focus();return;
  }
  clearTimeout(timer);query?.abort();busy(true);status.textContent='Finding the lot…';
  const current=new AbortController(), timeout=AbortSignal.timeout(68000);
  const signal=AbortSignal.any([current.signal,timeout]);
  cancel.hidden=false;cancel.onclick=()=>current.abort();submit.hidden=true;
  const offline='Lot data is temporarily unavailable. Try again in a minute.';
  try{
   let response=await fetch(terrainAPI,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',signal,body:JSON.stringify({address})});
   let data=await response.json();
   if(!response.ok){status.textContent=data.state==='failed'?data.message:offline;return;}
   if(!/^[a-f0-9]{32}$/.test(data.lookup))throw Error('bad lookup');
   const url=`${terrainAPI}/${data.lookup}`;
   while(!signal.aborted){
    response=await fetch(url,{cache:'no-store',credentials:'omit',signal});data=await response.json();
    if(data.state==='failed'){status.textContent=data.message;return;}
    if(!response.ok)throw Error('lookup unavailable');
    if(data.state==='ready'){
     status.textContent='Loading the 3D preview…';
     try{
      const {showLot}=await import('./lot-preview.js');
      showLot(data.bundle,backFromLot);
      status.textContent='';
     }catch{status.textContent='This browser couldn’t open the 3D view. Try again in another browser.';}
     return;
    }
    status.textContent=data.state==='elevation'?'Pulling ground elevation…':'Finding the lot…';
    await new Promise(resolve=>setTimeout(resolve,1300));
   }
   status.textContent='The lot took too long to load. Try again in a minute.';
  }catch{status.textContent=current.signal.aborted?'Search canceled. Change the address or try again.':timeout.aborted?'The lot took too long to load. Try again in a minute.':offline;}
  finally{busy(false);cancel.hidden=true;submit.hidden=false;if(current.signal.aborted)input.focus();}
 }
 form.addEventListener('submit',async e=>{
  e.preventDefault();const address=input.value.trim(), id=addressId(address);
  if(!/^\d+[a-z]?-[a-z0-9]/.test(id)){status.textContent='Enter an Austin street number and name.';return;}
  const existing=findScene(id);
  if(existing&&!(publicSite&&existing.job)){location.assign(sceneURL(id));return;}
  if(defaultScene(id)){try{save(id,{deleted:false});location.assign(sceneURL(id));}catch{status.textContent='This browser could not restore the scene.';}return;}
  if(publicSite){await publicTerrain(address);return;}
  busy(true);status.textContent='Starting scene…';stages.hidden=true;
  try{
   const r=await fetch('./api/scene',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({address})});
   const job=await r.json();if(!r.ok){status.textContent=job.error;busy(false);return;}
   session(job.id);await watch(job.id);
  }catch{status.textContent='New addresses need the scene service. You can still open saved scenes.';busy(false);}
 });
 function backFromLot(lost){$('scene-selector').hidden=false;status.textContent=lost?'The 3D view was interrupted. Try opening the lot again.':'';if(new URL(location.href).searchParams.has('design'))history.replaceState(null,'',sceneURL());render();input.focus();}
 render();
 const keptId=new URL(location.href).searchParams.get('design');
 if(publicSite&&keptId){
  const design=readKept(keptId);
  if(!design)status.textContent='That design is not saved in this browser.';
  else import('./lot-preview.js').then(({showLot})=>showLot(design.bundle,backFromLot,{id:keptId,design})).catch(()=>{status.textContent='This browser couldn’t reopen the saved design.';});
 }
 const pending=session();if(pending&&!publicSite)watch(pending);
}
