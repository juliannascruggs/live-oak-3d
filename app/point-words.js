// Local, bounded proposal commands. A future interpreter may emit these same
// operations, but geometry and fit remain owned by the editor.
const fail=error=>({error});
export const featureDefaults={pool:[12,24],patio:[12,12],deck:[12,16]};
export function interpretPointWords(text,target){
 const s=String(text).trim().toLowerCase().replace(/[.!?]+$/,'').replace(/^please\s+/,'');
 let m=s.match(/^(?:put|add|place|build|create|install) (?:me )?(?:a |an )?(?:(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s+)?(?:swimming )?(pool|patio|deck)(?: here| there| at this spot)?$/);
 if(m){
  if(target?.kind!=='lot'||target.point?.length!==2||!target.point.every(Number.isFinite))return fail('Tap an open spot on the lot first.');
  const feature=m[3], [width,depth]=m[1]?[+m[1],+m[2]]:featureDefaults[feature];
  if(width<6||depth<6||width>40||depth>50)return fail('Use dimensions between 6 and 40 ft wide and 6 and 50 ft long.');
  return {op:{type:'add_feature',feature,width,depth,point:[...target.point]},fixedSize:!!m[1]};
 }
 m=s.match(/^(?:make (?:this window|the window|this|it) (?:(\d+(?:\.\d+)?)\s*% )?(bigger|larger|wider|taller)|(?:enlarge|widen) (?:this |the )?window)$/);
 if(m&&(target?.kind==='window'||/window/.test(s))){
  if(target?.kind!=='window'||!target.id)return fail('Tap the individual window you want to enlarge first.');
  const factor=1+(m[1]?+m[1]/100:.25);
  if(factor<=1||factor>2)return fail('Choose an increase up to 100% so the opening can fit.');
  return {op:{type:'resize',id:target.id,factor,adaptive:!m[1],axis:m[2]==='taller'?'height':'width'}};
 }
 if(/^(?:remove|delete|get rid of) (?:this|it|(?:this |the )?(?:pool|patio|deck))$/.test(s)){
  if(target?.kind!=='feature')return fail('Tap the added pool, patio or deck you want to remove.');
  if(/pool|patio|deck/.test(s)&&!s.endsWith(target.feature??'__'))return fail('The named feature does not match the selected one.');
  return {op:{type:'remove',id:target.id}};
 }
 return null;
}
// Opening descriptors are generated alongside the wall mesh. Limits leave
// room for jambs, sill and head; this is not a structural calculation.
export function resizeOpening(opening,op){
 if(!opening||opening.id!==op.id)return fail('Select a window in the current model first.');
 const {width,height,sill,maxWidth,maxHeight}=opening;
 const w=op.axis==='width'?(op.adaptive?Math.min(maxWidth,width*op.factor):width*op.factor):width,k=op.axis==='height'?(op.adaptive?Math.min(maxHeight,height*op.factor):height*op.factor):height;
 if(w>maxWidth+1e-6||k>maxHeight+1e-6||w*k<=width*height+.01)return fail('That window would not fit between the adjacent openings and wall edges. Try a smaller increase.');
 return {width:w,height:k,sill,extraArea:w*k-opening.originalArea};
}
export function featureRing(h,f){
 const margin=f.feature==='pool'?2:0,w=(f.turned?f.depth:f.width)/2+margin,d=(f.turned?f.width:f.depth)/2+margin;
 return [[-w,-d],[w,-d],[w,d],[-w,d]].map(([x,y])=>f.point.map((v,i)=>v+x*h.u[i]+y*h.n[i]));
}
export const featureArea=f=> (f.width+(f.feature==='pool'?4:0))*(f.depth+(f.feature==='pool'?4:0));
