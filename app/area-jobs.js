import {hasStairBathFootprint} from './area-layout.js';
import {ownerAceClient} from './owner-ace.js';
export function areaJobs(key,changed,showWork,base){
 const jobs=[], call=ownerAceClient(base);
 const evaluation=sessionStorage.getItem('designease-area-eval');
 const shared=(action,data={})=>call(action,{...data,...(evaluation?{evaluation}:{})});
 let notes=[];
 try{if(!evaluation)notes=(JSON.parse(localStorage.getItem(key))||[]).filter(r=>typeof r?.note==='string'&&r.note.trim()).slice(-35);}catch{}
 let latest=[];
 async function record(job,concept,note,outcome){
  const payload={request:job.text,concept:concept.title,note,outcome};
  const signature=JSON.stringify(payload);
  if(job.feedbackAttempt?.signature!==signature)job.feedbackAttempt={signature,id:crypto.randomUUID()};
  const {saved}=await shared('area-feedback-save',{...payload,id:job.feedbackAttempt.id});
  if(!saved)throw Error('Feedback was not saved.');
  latest=[...latest,note].slice(-35);
 }
 function start(ctx,text,feedback=''){
  if(jobs.filter(x=>x.state==='running').length>=2)throw Error('Two areas are already being designed. Wait for one to finish.');
  const source=typeof AREA_WORKER_SOURCE==='string'?URL.createObjectURL(new Blob([AREA_WORKER_SOURCE],{type:'text/javascript'})):null;
  let worker;try{worker=new Worker(source??new URL('./area-layout-worker.js',location.href),{type:'module'});}finally{if(source)URL.revokeObjectURL(source);}
  const job={ctx,text,concepts:[],index:0,state:'running',error:'',feedbackDraft:'',feedbackStatus:''};jobs.push(job);
  if(jobs.length>8){const i=jobs.findIndex(j=>j.state!=='running');if(i>=0)jobs.splice(i,1);}
  const clear=showWork?.(ctx.level,ctx.area);
  const finish=(error='')=>{if(job.state!=='running')return;worker.terminate();clear?.();clearTimeout(timer);job.state=job.concepts.length?'ready':'failed';job.error=error;changed();};
  const timer=setTimeout(()=>finish('The layout search took too long. Try a smaller area.'),20000);
  job.cancel=()=>finish('Layout search canceled.');
  worker.onerror=()=>finish('Could not open the layout assistant. Try reloading.');
  worker.onmessage=({data})=>{
   if(data.concept){job.concepts.push(data.concept);changed();}
   else if(data.done){
    const under=/\b(?:under\w*|beneath)\b.*\bstairs?\b/i.test(text);
    const stairFits=hasStairBathFootprint(ctx.stairs);
    finish(job.concepts.length?'':under&&!stairFits?'The modeled stair flight does not have enough continuous space at the required headroom for this half-bath concept. Try a half bath beside the stairs.':under?'No layout fit the paint with a clear path to the half bath. Paint the approach too, or try a bath beside the stairs.':'No layout fit with a clear aisle. Try painting a larger open area.');
   }
   else finish('The layout assistant could not complete this request.');
  };
  changed();
  // Wait briefly for fresh shared feedback, but never block the UI or lose an offline layout.
  let dispatched=false;
  const dispatch=(memorized,unavailable=false)=>{
   if(dispatched||job.state!=='running')return;
   dispatched=true;clearTimeout(syncTimeout);job.feedbackOffline=unavailable;
   worker.postMessage({ctx,text,notes:[feedback,...memorized.slice().reverse(),...notes.slice().reverse().map(n=>n.note)]});changed();
  };
  const syncTimeout=setTimeout(()=>dispatch(latest,true),1800);
  shared('area-feedback-list').then(({entries})=>{
   latest=entries.map(r=>r.note);dispatch(latest);
  }).catch(()=>dispatch(latest,true));
  return job;
 }
 return {jobs,start,record};
}
