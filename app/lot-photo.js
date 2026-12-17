import {lookPhotoStyle} from './match-look.js';
const API='https://api.designease.org/house3d-api/photo';
const by=id=>document.getElementById(id);

export function lotPhoto(renderer,scene,camera,canvas,current,showModel){
 const button=by('lot-photo-start'),compare=by('lot-photo-compare'),bar=by('lot-photo-bar'),message=by('lot-photo-message');
 const model=by('lot-photo-model'),photo=by('lot-photo-result'),cancel=by('lot-photo-cancel'),download=by('lot-photo-download'),img=by('lot-photo-image');
 let version=0,revision=-1,controller=null,result=null,showing=false,requestHouse=null;
 function view(value){
  showing=value&&!!result;
  img.hidden=by('lot-photo-disclosure').hidden=!showing;img.toggleAttribute('data-matched-look',showing&&!!result?.house.look);showModel(showing);
  button.setAttribute('aria-pressed',String(showing));
  model.setAttribute('aria-pressed',String(!showing));photo.setAttribute('aria-pressed',String(showing));
 }
 function sync(){
  const house=current(), own=!!house&&result?.house.kind===house.kind, pending=!!controller;
  button.hidden=compare.hidden=!house;
  button.disabled=compare.disabled=pending;
  bar.hidden=!house;
  compare.textContent=own&&revision===version?'Show AI rendering':'AI rendering';
  model.hidden=photo.hidden=download.hidden=!own;
  cancel.hidden=!pending;
  if(own&&!pending)message.textContent='Concept rendering — illustrative'+(result.warning?' · Shape may differ from the model':'')+(revision!==version?' · Out of date':'');
  else if(!own&&!pending&&result)message.textContent='';
  view(showing&&own);
 }
 function invalidate(){version++;if(controller&&requestHouse!==current())stop('');if(showing)view(false);sync();}
 function stop(text='AI rendering canceled. Your 3D view is unchanged.'){
  if(!controller)return;
  const active=controller;controller=null;active.abort();sync();message.textContent=text;
 }
 async function start(){
  const house=current();if(!house||controller)return;
  if(result?.house===house&&revision===version){view(true);return;}
  const active=new AbortController();controller=active;const {signal}=active;
  const captureVersion=version;requestHouse=house;sync();message.textContent='Making your AI rendering · about 40 seconds';
  view(false);
  const timer=setTimeout(()=>active.abort(),130000);
  try{
   renderer.render(scene,camera);
   const frame=document.createElement('canvas');
   const scale=Math.max(1024/Math.max(canvas.width,canvas.height),256/Math.min(canvas.width,canvas.height));
   frame.width=Math.round(canvas.width*scale);frame.height=Math.round(canvas.height*scale);
   frame.getContext('2d').drawImage(canvas,0,0,frame.width,frame.height);
   const input=await new Promise(resolve=>frame.toBlob(resolve,'image/png'));
   if(!input||input.size>2000000)throw Error('This view is too large to send.');
   const reply=await fetch(API,{method:'POST',headers:{'Content-Type':'image/png','X-Concept-Style':lookPhotoStyle(house)},body:await input.arrayBuffer(),signal});
   if(reply.status===429)throw Error('AI rendering is busy or at its limit. Try again later.');
   if(!reply.ok)throw Error();
   const {id}=await reply.json();if(!/^[a-f0-9]{32}$/.test(id))throw Error();
   for(let count=0;count<60;count++){
    await new Promise(resolve=>setTimeout(resolve,2000));if(signal.aborted)throw Error();
    const poll=await fetch(`${API}/${id}`,{signal});if(!poll.ok)throw Error();
    const data=await poll.json();if(data.status==='rendering')continue;
    if(data.status!=='ready'||typeof data.image!=='string')throw Error();
    const src=`data:image/jpeg;base64,${data.image}`;
    const decoded=new Image();decoded.src=src;await decoded.decode();
    if(controller!==active||signal.aborted)return;
    if(current()!==house){stop('');return;}
    result={house,warning:data.warning};revision=captureVersion;img.src=src;download.href=src;
    controller=null;sync();view(revision===version);
    if(showing)model.focus({preventScroll:true});
    return;
   }
   throw Error();
  }catch(err){
   if(controller===active){controller=null;sync();message.textContent=err.message?.startsWith('AI rendering is busy')?err.message:'Couldn’t make an AI rendering from this view. Your 3D model is unchanged. Try again.';button.focus({preventScroll:true});}
  }finally{clearTimeout(timer);}
 }
 button.onclick=start;
 compare.onclick=()=>{window.scrollTo({top:0,behavior:'instant'});button.focus({preventScroll:true});start();};
 cancel.onclick=()=>{stop();button.focus({preventScroll:true});};
 model.onclick=()=>view(false);photo.onclick=()=>view(true);
 return {sync,invalidate,close(){stop('');result=null;img.removeAttribute('src');download.removeAttribute('href');view(false);message.textContent='';}};
}
