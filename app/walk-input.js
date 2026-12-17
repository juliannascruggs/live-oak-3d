// Browsers expose two-finger trackpad scroll as wheel, and pinch as ctrl+wheel.
export function walkInput(canvas,{enabled,look,step,tap,ignore=()=>false}){
 let pointer=null;
 const reset=()=>{pointer=null;};
 canvas.addEventListener('wheel',e=>{
  if(!enabled())return;
  e.preventDefault();const unit=e.deltaMode===1?16:e.deltaMode===2?120:1;
  if(e.ctrlKey)step(0,Math.max(-3,Math.min(3,e.deltaY*unit*.015)));
  else look(e.deltaX*unit,e.deltaY*unit);
 },{passive:false});
 canvas.addEventListener('pointerdown',e=>{
  if(!enabled()||e.button!==0||ignore(e))return;
  if(pointer){pointer.drag=true;return;}
  if(!e.isPrimary)return;
  pointer={id:e.pointerId,x:e.clientX,y:e.clientY,sx:e.clientX,sy:e.clientY,drag:false};
  canvas.setPointerCapture(e.pointerId);
 },true);
 canvas.addEventListener('pointermove',e=>{
  const p=pointer;if(p?.id!==e.pointerId||!enabled())return;
  const dx=e.clientX-p.x,dy=e.clientY-p.y;p.x=e.clientX;p.y=e.clientY;
  if(p.drag){if(e.pointerType==='mouse')look(dx,dy);}
  else if(Math.hypot(p.x-p.sx,p.y-p.sy)>6){p.drag=true;if(e.pointerType==='mouse')look(p.x-p.sx,p.y-p.sy);}
 });
 function end(e){
  const p=pointer;if(p?.id!==e.pointerId)return;reset();
  const rect=canvas.getBoundingClientRect();
  if(enabled()&&e.type==='pointerup'&&!p.drag&&Math.hypot(e.clientX-p.sx,e.clientY-p.sy)<=6&&e.clientX>=rect.left&&e.clientX<rect.right&&e.clientY>=rect.top&&e.clientY<rect.bottom)tap(e);
 }
 for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,end,true);
 return reset;
}

export function lookPad(pad,look){
 let p=null;
 pad.onpointerdown=e=>{if(p||e.button!==0)return;p={id:e.pointerId,x:e.clientX,y:e.clientY};pad.setPointerCapture(e.pointerId);};
 pad.onpointermove=e=>{if(p?.id!==e.pointerId)return;look(e.clientX-p.x,e.clientY-p.y);p.x=e.clientX;p.y=e.clientY;};
 pad.onpointerup=pad.onpointercancel=pad.onlostpointercapture=e=>{if(p?.id===e.pointerId)p=null;};
 return ()=>{p=null;};
}
