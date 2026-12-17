export const ORIGINAL_ISLAND='0:cabinet:island';
export function originalPositionIntent(input){
 const text=input.toLowerCase().replace(/[’‘]/g,"'").replace(/\s+/g,' ').trim().replace(/[.!?]+$/,'').replace(/^please\s+/,'');
 const match=text.match(/^(?:put|move|restore|return|reset) (it|this|(?:the |this )?(?:kitchen )?island)(?: back(?: (?:to (?:its |the )?original (?:position|location|floor ?plan)|where it was(?: (?:in|on) the original floor ?plan)?))?| to (?:its |the )?original (?:position|location|floor ?plan))$/);
 if(match)return {named:/island/.test(match[1])};
 if(/^undo (?:the |last )move$/.test(text))return {named:false};
 // Natural phrasings: "put the kitchen island in it's original position from the original floorplan".
 if(/\bisland\b/.test(text)&&/^(?:can you |could you )?(?:put|move|restore|return|reset|bring|place|set)\b/.test(text)&&/\b(?:original|back|where it was|used to be)\b/.test(text)&&!/\b(?:finish|color|colour|paint|material|counter ?top (?:finish|material))\b/.test(text))return {named:true};
 return null;
}
export function stageOriginalPosition(state,id){
 if(id!==ORIGINAL_ISLAND)throw Error('I don’t have an original floor-plan position for that selection. Select the built-in kitchen island or give me a new position.');
 return {...state,directEdits:state.directEdits.filter(o=>o.target!==id||!['move','rotate'].includes(o.kind))};
}

const clip=(s,n)=>String(s||'unknown').slice(0,n);
const round=v=>Math.round(v*1000)/1000;
export function editContext(text,rows,selected){
 const map=new Map(rows.map(r=>[r.id,r]));
 const selection=selected.map(s=>map.get(s.id)).filter(Boolean).slice(0,12);
 const center=r=>r.bbox.slice(0,3).map((v,i)=>(v+r.bbox[i+3])/2);
 const dist=(a,b)=>Math.hypot(...center(a).map((v,i)=>v-center(b)[i]));
 const distance=r=>selection.length?Math.min(...selection.map(s=>dist(r,s))):0;
 const words=text.toLowerCase().match(/\b(?:window|door|chair|island|cabinet|counter|rug|wall|table|sofa)\b/g)||[];
 const rank=r=>distance(r)-(words.some(w=>`${r.kind} ${r.name}`.toLowerCase().includes(w))?20:0);
 const compact=r=>({id:r.id,name:clip(r.name,120),kind:clip(r.kind,48),bbox:r.bbox.map(round)});
 return {text,selection:selection.map(r=>({...compact(r),dims:r.dims.map(round),finish:clip(r.finish,80)})),nearby:rows.filter(r=>!selection.includes(r)&&distance(r)<=15).sort((a,b)=>rank(a)-rank(b)).slice(0,32).map(compact)};
}

export function stageSceneEdits(ops,{state,rows,palette,definition,uuid,faces}){
 const next=structuredClone(state), map=new Map(rows.map(r=>[r.id,r])), labels=[];
 const bounded=(v,min,max)=>Number.isFinite(v)&&v>=min&&v<=max;
 const vector=v=>Array.isArray(v)&&v.length===3&&v.every(x=>bounded(x,-600,600));
 if(!Array.isArray(ops)||!ops.length||ops.length>5)throw Error('No usable edit.');
 for(const op of ops){
  const r=map.get(op.id??op.near_id), item=next.objects.find(x=>`object:${x.id}`===r?.id), face=faces.get(r?.id);
  if(!r)throw Error('The target is no longer in view.');
  const put=(kind,fields={})=>next.directEdits.push({target:r.id,kind,...fields});
  if(op.op==='move'&&vector(op.delta_in)&&!face&&r.movable){put('move',{delta:op.delta_in});labels.push(`moved ${r.name}`);}
  else if(op.op==='rotate'&&bounded(op.deg,-360,360)&&!face&&r.movable){put('rotate',{degrees:op.deg,pivot:r.bbox.slice(0,3).map((v,i)=>(v+r.bbox[i+3])/2)});labels.push(`turned ${r.name}`);}
  else if(op.op==='resize'&&item&&!item.sculpt&&!item.replaces&&!face&&[op.w,op.d,op.h].every(n=>bounded(n,1,600))){
   Object.assign(item,{w:op.w,d:op.d,h:op.h});labels.push(`resized ${r.name}`);
  }else if(op.op==='set_finish'){
   const p=op.finish!=='custom'&&Object.hasOwn(palette,op.finish)?palette[op.finish]:null;
   if(!p&&!/^#[0-9a-f]{6}$/i.test(op.color??''))throw Error('That finish is not available.');
   put('finish',{...(face?{face}:{}),...(p?{finish:op.finish}:{color:op.color})});labels.push(`changed ${r.name} to ${p?.[0]??op.color}`);
  }else if(op.op==='delete'&&!face&&r.movable&&item?.type!=='deck'){
   if(item){next.objects=next.objects.filter(o=>o!==item);next.directEdits=next.directEdits.filter(o=>o.target!==r.id);}
   else put('delete');labels.push(`removed ${r.name}`);map.delete(r.id);
  }else if(op.op==='duplicate'&&item&&!item.replaces&&!face&&vector(op.offset)&&op.offset[1]===0&&next.objects.length<250){
   const copy={...structuredClone(item),id:uuid(),label:`${item.label.slice(0,54)} copy`,x:item.x+op.offset[0]/12,z:item.z+op.offset[2]/12};
   next.objects.push(copy);labels.push(`duplicated ${r.name}`);
  }else if(op.op==='add_object'&&vector(op.offset)&&op.offset[1]===0&&next.objects.length<250){
   const o=definition(op.type,(r.bbox[0]+r.bbox[3])/2+op.offset[0]/12,(r.bbox[2]+r.bbox[5])/2+op.offset[2]/12,r.level??0);
   if(!o)throw Error('That object is not available.');next.objects.push(o);labels.push(`added ${o.label}`);
  }else throw Error(`That edit can’t be applied to ${r.name}.`);
 }
 return {next,label:labels.join('; ')};
}
