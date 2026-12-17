export function ownerAceClient(base){
 const key='designease-owner-ace-v1';
 return async function(action, value={}) {
   const response=await fetch(base+'/owner-ace',{method:'POST',credentials:'omit',redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,token:localStorage.getItem(key),...value}),signal:AbortSignal.timeout(12000)});
   if(response.status===401)throw Error('Your studio session expired. Reopen DesignEase to unlock it.');
   if(!response.ok)throw Error(response.status===429?'Ace is busy. Try again in a few minutes.':'Ace is unavailable right now.');
   return response.json();
  };
}
// One preview, then exactly one explicit decision. No writes before Keep.
export function ownerAce({$,base,prepare,result,prefix='ace'}) {
 const call=ownerAceClient(base), template=$(`${prefix}-progress`), prototype=template.cloneNode(true);
 let serial=0;
 return async (request,input,id,clearWorkArea)=>{
  const n=++serial, card=template.hidden&&!template.dataset.active?template:prototype.cloneNode(true);
  const find=s=>card.querySelector(`[id="${prefix}-${s}"]`);
  const keep=find('keep-preview'),cancel=find('discard-preview'),image=find('preview-image'),summary=find('preview-summary');
  const temporary=card!==template;
  if(temporary){for(const el of [card,...card.querySelectorAll('[id]')])el.id+=`-${n}`;template.parentNode.insertBefore(card,template);}
  card.dataset.active='true';card.dataset.ownerJob=id;
  const caption=document.createElement('p');caption.className='ace-job-request';caption.textContent=request.payload.text;card.prepend(caption);
  const progress=document.createElement('p');progress.setAttribute('role','status');card.append(progress);
  const message=text=>{progress.textContent=text;result(text);};
  let discarded=false, submitted=false, commitStarted=false;
  let decide;
  cancel.onclick=()=>{discarded=true;cancel.disabled=true;message('Discarded. Nothing was changed.');decide?.(false);};
  cancel.disabled=false;keep.disabled=true;card.hidden=false;image.hidden=true;summary.textContent='';
  message('Ace is preparing a design preview…');
  try{
   let job=await call('submit',{id,scene:'900-w-live-oak-st',context:request.payload,...(sessionStorage.getItem('designease-eval')==='1'?{lane:'eval'}:{})});submitted=true;
   const deadline=Date.now()+45000;
   while(!discarded&&['queued','running'].includes(job.status)&&Date.now()<deadline){
    await new Promise(resolve=>setTimeout(resolve,450));if(!discarded)job=await call('status',{id});
   }
   if(discarded)return;
   if(job.status==='needs_review'){
    const next={scope:prefix==='plan'?'Paint the exact room or wall and describe one change to it.':'Select the item and say what should change, including any size or direction.',layout:'That layout needs a design review. For a smaller edit, mark one room or wall at a time.',capability:'Ace can’t build that change in the editor yet. Try a smaller edit to one marked area or object.'};
    message((next[job.reason]??next.capability)+' Your request was saved for Ace to review, and you can edit it below.');
    return;
   }
   if(job.status!=='ready')throw Error(job.status==='failed'?'Ace couldn’t prepare a safe preview. Try one change at a time.':'Ace didn’t finish the preview in time. Try again.');
   const draft=prepare(job.plan,request);
   summary.textContent=draft.label;image.src=draft.image;image.hidden=false;keep.disabled=false;
   message('Preview ready · nothing saved yet');
   const accepted=await new Promise(resolve=>{decide=resolve;keep.onclick=()=>{commitStarted=true;cancel.disabled=keep.disabled=true;resolve(true);};});
   if(!accepted)return;
   const edit=draft.commit();
   const undo=$(`${prefix}-undo`);undo.hidden=false;undo.onclick=()=>{undo.hidden=true;result(edit.undo()?'Undid the edit.':'Use History to undo this edit.');};
   if(input.value.trim()===(request.text??request.payload.text))input.value='';
   message('Done: '+edit.message);
   await call('ack',{id,success:true}).catch(()=>{});
   return edit;
  }catch(err){
   if(submitted&&commitStarted)await call('ack',{id,success:false}).catch(()=>{});
   if(!discarded)message((err.message||'Could not prepare the edit.')+' Your request is still here.');
  }finally{
   if(submitted&&!commitStarted)void call('cancel',{id}).catch(()=>{});
   card.hidden=true;delete card.dataset.active;delete card.dataset.ownerJob;caption.remove();progress.remove();image.removeAttribute('src');if(temporary)card.remove();clearWorkArea?.();
  }
 };
}
