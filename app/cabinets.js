import * as T from 'three';
import {tag, inheritFinish} from './model.js';

export const widths=Array.from({length:14},(_,i)=>9+i*3);
export const heights={base:[36],upper:[30,36,42],tall:[84,90,96]};
// Plan lengths are evidence; box breaks are inferred. Any sub-three-inch remainder
// is a scribed filler on the end box, never a phantom extra cabinet.
export function moduleWidths(span){
 const units=Math.round(span/3+1e-8), count=Math.max(1,Math.ceil(span/36));
 return Array.from({length:count},(_,i)=>{
  const split=k=>k===0?0:k===count?units:units>=12+3*(count-1)&&count>=4?12+Math.round((k-1)*(units-12)/(count-1)):Math.round(k*units/count);
  const a=split(i),b=split(i+1);
  return [(b-a)*3,i===count-1?span-a*3:(b-a)*3];
 });
}

// Keep existing whole-run settings/IDs. Each module has its own selectable
// identity, with the matching slab segment belonging to that same identity.
export function modularize(cabinets){
 const runs=new Map();
 for(const run of cabinets.values()){
  const body=run.parts.find(p=>p.role==='body');
  if(!body||body.vertical!=='y'||body.m.rotation.y!==0||body.m.scale.x!==1||body.m.scale.z!==1)continue;
  const meta=body.m.userData.cabinet;
  if(!meta.modules)continue; // Keep sinks, waterfalls and unitized custom furniture intact.
  const axis=meta.axis==='x'?'z':'x', span=body.size[axis], side=body.axis;
  const start=body.pos[axis]-span/2, end=start+span, id=run.id, kind=meta.modules;
  const parts=run.parts.slice();run.parts=[];
  const row={id,kind,axis,side,start,end,body,run,wallSpan:meta.wallSpan,flushTop:meta.flushTop,level:body.m.userData.designLevel,modules:[]};
  runs.set(id,row);
  let a=start;
  for(const [i,[nominal,actual]] of moduleWidths(span*12).entries()){
   const b=a+actual/12,mid=(a+b)/2,name=`${run.label} · Module ${i+1}`, module={id:`${id}/module-${i+1}`,name,nominal,actual,parts:[]};
   for(const p of parts){
    const m=p.m.clone(false),size=p.size.clone(),pos=p.pos.clone();
    const lo=i===0?p.pos[axis]-p.size[axis]/2:a,hi=Math.abs(b-end)<.00001?p.pos[axis]+p.size[axis]/2:b;
    size[axis]=hi-lo;pos[axis]=(lo+hi)/2;
    m.geometry=new T.BoxGeometry(...size.toArray());m.position.copy(pos);m.name=p.role==='body'?name:p.m.name;
    m.userData={...p.m.userData,cabinet:{...p.m.userData.cabinet,module:module.id,moduleLabel:name}};
    p.m.parent.add(m);if(m.userData.surface)tag(m,m.userData.surface);
    inheritFinish(m,p.m);
    const part={...p,m,size,pos};module.parts.push(part);run.parts.push(part);
   }
   module.mid=mid;row.modules.push(module);a=b;
  }
  for(const p of parts){p.m.visible=false;p.m.userData.withdrawn=true;}
  run.origin=body;
 }
 return runs;
}
export const moduleTarget=m=>m.replace(/^(\d+):/,'$1:cabinet-module:');
export const area=poly=>Math.abs(poly.reduce((n,p,i)=>{const q=poly[(i+1)%poly.length];return n+p[0]*q[1]-p[1]*q[0];},0))/2;

// Search only inside the modeled run envelope, in 1/8-inch increments. This
// keeps additions bounded by the original plan footprint rather than camera view.
export function findModuleSlot(run,{width,depth,height,kind,floorY,preferred,boxes}){
 const w=width/12,d=depth/12,h=height/12;
 if(d>run.body.size[run.side]+1e-6||h>run.body.size.y+(kind==='base'?.18:.001))return null;
 const y=kind==='upper'?run.body.pos.y-run.body.size.y/2:floorY;
 const axis=run.axis,side=run.side;
 const turn=run.body.m.userData.cabinet.turn??(axis==='x'?0:1);
 const s=run.body.pos[side];
 const make=t=>({x:axis==='x'?t:s,z:axis==='z'?t:s,turn,baseY:y});
 const fits=t=>{
  const {x,z}=make(t),dx=(axis==='x'?w:d)/2,dz=(axis==='z'?w:d)/2;
  const box=new T.Box3(new T.Vector3(x-dx,y,z-dz),new T.Vector3(x+dx,y+h,z+dz));
  box.expandByScalar(-.00002);
  return !boxes.some(b=>b.intersectsBox(box));
 };
 const lo=run.start+w/2,hi=run.end-w/2;
 if(hi<lo-1e-7)return null;
 const candidates=[lo,hi,...run.modules.flatMap(m=>[m.mid,m.mid-m.actual/24+w/2,m.mid+m.actual/24-w/2])];
 for(let i=1;i/96<hi-lo;i++)candidates.push(lo+i/96);
 const target=preferred??lo;
 const t=candidates.filter(t=>t>=lo-1e-7&&t<=hi+1e-7).sort((a,b)=>Math.abs(a-target)-Math.abs(b-target)).find(fits);
 return t===undefined?null:make(t);
}

export function describeCabinetAdd(text){
 const m=text.trim().match(/^add\s+(?:(one|two|three|a|an|[1-3])\s+)?(?:(\d+)\s*(?:inch(?:es)?|in\.?|\u0022)\s+)?(base|upper|tall)\s+cabinets?\b(.*)$/i);
 if(!m)return null;
 const qty=({one:1,two:2,three:3,a:1,an:1})[m[1]?.toLowerCase()]??Number(m[1]??1);
 const where=m[4].toLowerCase();
 return {qty,width:Number(m[2]??18),kind:m[3].toLowerCase(),where};
}

export function cabinetUI({$,runs,add,command,status}){
 const run=$('cabinet-add-run'),kind=$('cabinet-add-kind'),height=$('cabinet-add-height'),width=$('cabinet-add-width'),product=$('cabinet-add-product');
 function refresh(){
  const old=run.value,h=height.value;
  const choices=[...runs.values()].filter(r=>r.kind===kind.value);
  run.replaceChildren(...choices.map(r=>new Option(r.run.label.split(' · ').at(-1),r.id)));
  if(choices.some(r=>r.id===old))run.value=old;
  height.replaceChildren(...heights[kind.value].map(h=>new Option(`${h} in`,h)));
  if(heights[kind.value].includes(+h))height.value=h;
  $('cabinet-add-submit').disabled=!choices.length;
  $('cabinet-add-hint').textContent=choices.length?'Remove a module to make room, then add one at a time.':'No compatible run in this model.';
 }
 width.replaceChildren(...widths.map(w=>new Option(`${w} in`,w)));width.value='18';
 kind.onchange=refresh;
 $('cabinet-add-form').onsubmit=e=>{e.preventDefault();
  const message=add({id:run.value,qty:1,width:+width.value,height:+height.value,kind:kind.value,color:$('cabinet-add-color').value,style:$('cabinet-add-style').value,productUrl:product.value.trim()});
  status(message.text);if(message.ok)product.value='';
 };
 refresh();return command;
}
