import {lookPhotoStyle} from './match-look.js';
const API='https://api.designease.org/house3d-api/photo';
const by=id=>document.getElementById(id);

export function lotPhoto(renderer,scene,camera,canvas,current,showModel){
 const button=by('lot-photo-start'),compare=by('lot-photo-compare'),bar=by('lot-photo-bar'),message=by('lot-photo-message');
 const model=by('lot-photo-model'),cancel=by('lot-photo-cancel'),download=by('lot-photo-download'),img=by('lot-photo-image');
 // One switch: "3D model" (default) and "AI preview". `want` is the side the visitor picked; a finished
 // rendering only appears if they still want it, so tapping back to 3D while it renders is never overridden.
 let version=0,revision=-1,controller=null,result=null,showing=false,want=false,requestHouse=null;
 function view(value){
  showing=value&&!!result;
  img.hidden=by('lot-photo-disclosure').hidden=!showing;img.toggleAttribute('data-matched-look',showing&&!!result?.house.look);showModel(showing);
  button.setAttribute('aria-pressed',String(want));model.setAttribute('aria-pressed',String(!want));
 }
 function sync(){
  const house=current(), own=!!house&&result?.house.kind===house.kind, pending=!!controller;
  if(!house)want=false;
  button.hidden=compare.hidden=model.hidden=!house;
  compare.disabled=pending;
  bar.hidden=!house;
  compare.textContent=own&&revision===version?'Show AI preview':'AI preview';
  download.hidden=!(own&&showing);
  cancel.hidden=!pending;
  // The caption on the image already says it's an AI concept; only the shape warning needs its own line.
  if(own&&!pending&&showing)message.textContent=result.warning?'Shape may differ from the 3D model':'';
  else if(own&&!pending&&revision!==version&&message.dataset.kind!=='error')message.textContent='AI preview is out of date for this view · tap AI preview to make a new one';
  else if(!pending&&message.dataset.kind!=='error')message.textContent='';
  view(showing&&own);
 }
 function invalidate(){version++;if(controller&&requestHouse!==current())stop('');if(!controller)want=false;if(showing)view(false);sync();}
 function stop(text='AI rendering canceled. Your 3D view is unchanged.'){
  if(!controller)return;
  const active=controller;controller=null;want=false;active.abort();message.dataset.kind=text?'error':'';sync();message.textContent=text;
 }
 async function start(){
  const house=current();if(!house)return;
  want=true;delete message.dataset.kind;
  if(controller){sync();return;}
  if(result?.house===house&&revision===version){view(true);sync();return;}
  const active=new AbortController();controller=active;const {signal}=active;
  const captureVersion=version;requestHouse=house;sync();message.textContent='Making your AI preview · about 40 seconds. The 3D model stays usable.';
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
    controller=null;showing=want&&revision===version;
    if(want&&!showing){want=false;message.dataset.kind='error';sync();message.textContent='The view moved while the AI preview was being made. Tap AI preview again for this view.';return;}
    sync();if(showing)button.focus({preventScroll:true});
    return;
   }
   throw Error();
  }catch(err){
   if(controller===active){controller=null;want=false;message.dataset.kind='error';sync();message.textContent=err.message?.startsWith('AI rendering is busy')?err.message:'Couldn’t make an AI rendering from this view. Your 3D model is unchanged. Try again.';button.focus({preventScroll:true});}
  }finally{clearTimeout(timer);}
 }
 button.onclick=start;
 compare.onclick=()=>{window.scrollTo({top:0,behavior:'instant'});button.focus({preventScroll:true});start();};
 cancel.onclick=()=>{stop();button.focus({preventScroll:true});};
 const to3D=()=>{want=false;delete message.dataset.kind;view(false);sync();};
 model.onclick=to3D;
 return {sync,invalidate,to3D,close(){stop('');want=false;delete message.dataset.kind;result=null;img.removeAttribute('src');download.removeAttribute('href');view(false);message.textContent='';}};
}
