// Private Live Oak autosave. Server revisions are authoritative; an offline draft
// keeps its original base revision so another device's changes cannot be overwritten.
export function studioSave({key,report,button}) {
 const tokenKey='designease-owner-ace-v1';
 let token;try{token=localStorage.getItem(tokenKey);}catch{}
 if(!token||location.origin!=='https://designease.org')return null;
 const scene='900-w-live-oak-st';
 const lane=sessionStorage.getItem('designease-design-scratch');
 if(lane==='off')return null;
 const slot=lane==='1'?'scratch':'owner';
 const address='https://api.designease.org/house3d-api/owner-ace';
 const max=8*1024*1024;
 let draft=null, rev=null, saved=null, timer, running=false, conflict=false, delay=2000;
 const db=new Promise((resolve,reject)=>{
  const r=indexedDB.open('designease-studio',1);
  r.onupgradeneeded=()=>r.result.createObjectStore('drafts');
  r.onsuccess=()=>resolve(r.result);r.onerror=r.onblocked=()=>reject(Error('Device storage unavailable'));
 });db.catch(()=>{});
 async function storage(write,value){
  const conn=await db;
  return new Promise((resolve,reject)=>{
   const t=conn.transaction('drafts',write?'readwrite':'readonly'),s=t.objectStore('drafts');
   const id=key+':'+slot;
   const r=write?(value?s.put(value,id):s.delete(id)):s.get(id);
   t.oncomplete=()=>resolve(r.result);t.onabort=()=>reject(t.error);
  });
 }
 function say(text,retry=false){report(text);button.hidden=!retry;}
 async function call(action,fields={},keepalive=false){
  const body=JSON.stringify({action,token,scene,slot,...fields});
  const size=new Blob([body]).size;
  if(size>10*1024*1024)throw Object.assign(Error(),{status:413});
  const r=await fetch(address,{method:'POST',redirect:'error',credentials:'omit',cache:'no-store',
   headers:{'Content-Type':'application/json'},body,keepalive:keepalive&&size<60000,signal:AbortSignal.timeout(15000)});
  if(!r.ok)throw Object.assign(Error(),{status:r.status});
  const row=await r.json();if(!Number.isSafeInteger(row.rev)||row.rev<0)throw Error();return row;
 }
 const retry=(ms=700)=>{clearTimeout(timer);timer=setTimeout(flush,ms);};
 function remember(value){storage(true,value).catch(()=>{if(draft===value&&conflict)say('Newer studio copy exists. Download this draft before reopening.');});}
 function clash(){conflict=true;say('Newer studio copy exists. Download this draft before reopening.',true);}
 async function flush(keepalive=false){
  clearTimeout(timer);
  if(running||!draft||conflict)return;
  running=true;const sending=draft;
  try{
   if(new Blob([sending.raw]).size>max)throw Object.assign(Error(),{status:413});
   if(sending.base==null){
    const row=await call('design_load');
    if(row.rev>0&&row.design!==sending.raw){clash();return;}
    sending.base=row.rev;
   }
   const row=await call('design_save',{base_rev:sending.base,design:sending.raw},keepalive);
   if(row.conflict){clash();return;}
   rev=row.rev;saved=sending.raw;delay=2000;
   if(draft===sending){draft=null;remember(null);say('Saved to studio');}
   else{draft.base=rev;remember(draft);retry(0);}
  }catch(error){
   if(error.status===401)say('Not saved to studio. Reopen DesignEase to unlock again.');
   else if(error.status===413)say('Too large to save to studio. Download a design copy.');
   else{say('Not saved to studio yet. Will retry.',true);retry(delay);delay=Math.min(delay*2,30000);}
  }finally{running=false;}
 }
 button.onclick=()=>{
  if(!conflict){void flush();return;}
  const url=URL.createObjectURL(new Blob([draft.raw],{type:'application/json'})),a=document.createElement('a');
  a.href=url;a.download='live-oak-unsynced.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);
 };
 function enqueue(raw){
  if(!draft&&raw===saved)return;
  draft={raw,base:draft?draft.base:rev};remember(draft);
  if(!conflict){say('Saving to studio…');retry();}
 }
 async function start(local){
  try{draft=await storage(false);}catch{}
  try{
   const row=await call('design_load');rev=row.rev;saved=row.design;
   if(draft){
    if(draft.raw===saved){draft=null;remember(null);}
    else if(draft.base!==rev&&!(draft.base==null&&!rev)){clash();return draft.raw;}
    else{draft.base=rev;say('Saving to studio…');retry();return draft.raw;}
   }
   if(saved){say('Saved to studio');return saved;}
   if(local)enqueue(local);
   else say('Studio autosave on');
  }catch{
   say('Studio copy unavailable. Showing this device’s copy.',!!draft);
   if(draft)retry();return draft?.raw??local;
  }
  return local;
 }
 addEventListener('online',()=>void flush());
 addEventListener('pagehide',()=>void flush(true));
 document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden')void flush(true);});
 return {start,enqueue,flush,failedLoad(){clearTimeout(timer);conflict=true;say('Could not open the saved studio design. No changes will sync from this tab.');}};
}
