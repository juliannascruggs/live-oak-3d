import {parseObjectEdit,parseRotation} from './ace-edits.js';
import {colorValue,inches} from './design-request.js';

const reference=/^(?:this|that|these|them|it|(?:the )?selection|(?:the )?selected(?: one)?)(?: |$)/;
const inadmissible=/https?:\/\/|\b(?:don['’]t|do not|never|except|unless|without)\b|\b(?:and|then)\s+(?:remove|delete|paint|move|change)\b/i;

export function selectedRequest(raw,palette,subject){
 if(inadmissible.test(raw))return null;
 const text=raw.trim().toLowerCase().replace(/[.!?]+$/,'').replace(/^(?:(?:could|can|would) you )?(?:please )?/,'');
 const simple=parseObjectEdit(raw,palette);
 const named=s=>s.replace(/^(?:the |my |a |an )/,'').trim();
 const refers=s=>reference.test(s)||!s||subject.names.some(name=>named(s)===name.toLowerCase())||subject.categories.includes(named(s));
 const targetMatch=s=>refers(s)?'selected':'named';
 let m;
 const faceEdit=text.match(/^(pull|push)\s+(?:(.*?)\s+)?(in|out)(?:\s+(?:by\s+)?(\d+(?:\.\d+)?)\s*(inches?|in|["″])?)?$/);
 if(faceEdit){const [,verb,noun,dir,num]=faceEdit;if(verb==='pull'&&dir==='in'||verb==='push'&&dir==='out')return {kind:'face',target:targetMatch(noun),amount:(dir==='in'?-1:1)*Number(num??1)};}

 const vertical=text.match(/^(?:(raise|lift|lower) (.+?) (?:by )?|(move) (.+?) (up|down) (?:by )?)(\d+(?:\.\d+)?)\s*(inches?|in\.?|feet|ft|foot|["″'′])?$/);
 if(vertical){const [,verb,noun,,moveNoun,dir,num,unit]=vertical,size=inches(num,unit==='foot'?'ft':unit||'in');
  if(size>=1&&size<=600)return {target:targetMatch(noun??moveNoun),kind:'move',dir:dir??(verb==='lower'?'down':'up'),size};}
 if((m=text.match(/^(?:put|place|set) (.+?) (?:on|onto) (?:the )?(?:counter|countertop)$/)))return {target:targetMatch(m[1]),kind:'height',dir:'counter'};
 if((m=text.match(/^(?:put|place|set) (.+?) (\d+(?:\.\d+)?)\s*(inches?|in\.?|feet|ft|foot|["″'′])? (?:off|above) the floor$/))){
  const size=inches(m[2],m[3]==='foot'?'ft':m[3]||'in');if(size>=0&&size<=600)return {target:targetMatch(m[1]),kind:'height',dir:'floor',size};}
 const turn=parseRotation(raw);
 if(turn)return {...turn,target:targetMatch(turn.noun)};
 if((m=text.match(/^(?:delete|remove|get rid of|take out|duplicate|copy)(?: (.*))?$/))){
  return {target:targetMatch(m[1]??''),kind:/^(?:duplicate|copy)/.test(text)?'duplicate':'delete'};
 }
 if((m=text.match(/^(?:move|shift|slide)(?: (.*?))? (\d+(?:\.\d+)?)\s*(inches?|in\.?|feet|ft|foot|["″'′])?\s*(?:to the )?(left|right|forward|back|backward|north|south|east|west|up|down)$/))){
  const size=inches(m[2],m[3]==='foot'?'ft':m[3]||'in');
  if(size>=1&&size<=600)return {target:targetMatch(m[1]??''),kind:'move',size,dir:m[4]};
 }
 if((m=text.match(/^(?:make|resize|set|change)(?: (.*?))? (?:to |by )?(\d+(?:\.\d+)?)\s*(inches?|in\.?|feet|ft|foot|["″'′])?\s+(wide|tall|high|deep|wider|narrower|taller|shorter|deeper|shallower)$/))){
  const size=inches(m[2],m[3]==='foot'?'ft':m[3]||'in'), mode=m[4];
  if(size>=1&&size<=600)return {target:targetMatch(m[1]??''),kind:'resize',size,dim:/^wi|narrow/.test(mode)?'w':/^d|shallow/.test(mode)?'d':'h',relative:/er$/.test(mode),sign:/shorter|shallower|narrower/.test(mode)?-1:1};
 }
 if((m=text.match(/^(make|paint|change|finish|recolou?r) (?:(.*?) )?(.+)$/))){
  // Match a recognized name at the end, including multi-word material names.
  const tail=text.slice(m[1].length+1);
  const names=Object.entries(palette).filter(([key])=>key!=='custom').flatMap(([key,[label]])=>[[label.toLowerCase(),key],[key,key]]).sort((a,b)=>b[0].length-a[0].length);
  const material=names.find(([name])=>tail===name||tail.endsWith(` ${name}`));
  const last=tail.split(' ').at(-1), color=colorValue(last);
  const asColor=color&&(!material||m[1]==='paint');
  if(material||color){
   const [name,finish]=asColor?[last,null]:material;
   const noun=tail.slice(0,-name.length).trim().replace(/\s+(?:in|to|with)$/,'');
   return {target:targetMatch(noun),kind:'finish',finish,...(asColor?{color}:{}),label:name};
  }
 }
 if(simple?.kind==='delete'&&!/\b(?:in|under|beneath|upstairs|downstairs|through|next to)\b/.test(text)&&subject.categories.includes(simple.category))return {target:'selected',kind:'delete'};
 return null;
}
