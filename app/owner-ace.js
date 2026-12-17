export function ownerAceClient(base){
 const key='designease-owner-ace-v1';
 return async function(action, value={}) {
   const response=await fetch(base+'/owner-ace',{method:'POST',credentials:'omit',redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,token:localStorage.getItem(key),...value}),signal:AbortSignal.timeout(12000)});
   if(response.status===401)throw Error('Your studio session expired. Reopen DesignEase to unlock it.');
   if(!response.ok)throw Error(response.status===429?'Ace is busy. Try again in a few minutes.':'Ace is unavailable right now.');
   return response.json();
  };
}
// Only the site-entry gate issues a session. Tell Ace reuses it without a prompt.
export function ownerAce({$,base,apply,result}) {
 const call=ownerAceClient(base), buttons=$('ace-progress');
 return async (request,input,id,clearWorkArea)=>{
  let discarded=false,show=true;
  const clear=()=>{if(show){show=false;clearWorkArea?.();}};
  const cancel=$('ace-discard-preview'),keep=$('ace-keep-preview');
  cancel.onclick=()=>{discarded=true;clear();buttons.hidden=true;result('Discarded. Nothing was changed.');void call('cancel',{id}).catch(()=>{});};
  keep.onclick=()=>{keep.disabled=true;result('Ace is working on this · preview shown');};
  keep.disabled=false;buttons.hidden=!clearWorkArea;
  try{
   let job=await call('submit',{id,scene:'900-w-live-oak-st',context:request.payload});
   const deadline=Date.now()+90000;
   while(!discarded&&['queued','running'].includes(job.status)&&Date.now()<deadline){
    result(clearWorkArea?'Ace is working on this · preview shown':job.status==='queued'?'Queued for Ace…':'Ace is working on this…');
    await new Promise(resolve=>setTimeout(resolve,700));if(!discarded)job=await call('status',{id});
   }
   if(discarded){await call('cancel',{id}).catch(()=>{});return;}
   if(job.status==='ready'){
    let edit;
    try{edit=apply(job.plan,request);}catch(err){await call('ack',{id,success:false}).catch(()=>{});throw err;}
    if(edit.changed){const undo=$('ace-undo');undo.hidden=false;undo.onclick=()=>{undo.hidden=true;result(edit.undo()?'Undid the edit.':'Use History to undo this edit.');};}
    const saved=edit.saved!==false;
    await call('ack',{id,success:saved});
    if(!saved)return result(edit.message+' This browser couldn’t save the edit.');
    if(input.value.trim()===request.payload.text)input.value='';
    result((edit.changed?'Done: ':'')+edit.message);
   }else if(job.status==='failed'){result('Ace couldn’t apply this instruction. Nothing was changed.');}
   else if(job.status==='done'){result('This instruction was already completed.');}
   else result('Ace did not finish in time. Your instruction is still here.');
  }catch(err){if(!discarded)result(err.message+' Your instruction is still here.');}
  finally{clear();buttons.hidden=true;}
 };
}
