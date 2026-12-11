// Measured plan + merged photo facts → one cut per structural opening.
export const openingKind = kind => ['entry','slider','door'].includes(kind) ? 'door' : 'window';

export function resolveOpenings(measured, wall, length, styles={}) {
 if (!wall) throw Error('Missing opening inventory for an exterior wall');
 if (Math.abs(wall.length-length)>1e-5) throw Error('Opening evidence uses a different wall registration');
 const inches=length*12, used=new Set(), result=[];
 const span=p=>[p.startIn/inches,(p.startIn+p.widthIn)/inches];
 const mid=s=>(s[0]+s[1])/2;
 const plan=measured.filter(p=>p.source?.startsWith('FPG LINE '));
 const candidates=[];
 const ordered=[...plan].sort((a,b)=>a.startIn-b.startIn);
 const groups=ordered.reduce((runs,p)=>{
  const last=runs.at(-1)?.at(-1);
  if(last && openingKind(last.kind)===openingKind(p.kind) && Math.abs(last.startIn+last.widthIn-p.startIn)<.001)
   runs.at(-1).push(p);
  else runs.push([p]);
  return runs;
 },[]);
 for (const [index,fact] of wall.openings.entries()) {
  const style=styles[fact.identity]??{};
  for (const group of style.continuous?groups:ordered.map(p=>[p])) {
   const first=group[0], last=group.at(-1);
   if(openingKind(first.kind)!==fact.kind)continue;
   const a=first.startIn/inches,b=(last.startIn+last.widthIn)/inches;
   const gap=Math.max(0,a-fact.span[1],fact.span[0]-b)*inches;
   const distance=Math.abs(mid([a,b])-mid(fact.span));
   if(gap<=12 || (new Set(fact.photos).size>=2 && distance<=.15))
    candidates.push({group,index,fact,style,gap,distance});
  }
 }
 // Resolve clear matches before permitting approximate identifications. Never
 // let an early, weak fact claim the measured opening of a later, strong fact.
 const matched=[];
 for(const {group,index,fact,style,gap,distance} of candidates.sort((a,b)=>a.gap-b.gap||a.distance-b.distance)) {
  const same=group[0], last=group.at(-1);
  if(group.some(p=>used.has(p.id)) || matched.some(m=>m.index===index || (m.index<index)!==(m.start<same.startIn)))continue;
  group.forEach(p=>used.add(p.id));
  matched.push({index,start:same.startIn});
  result.push({...same,facade:style.facade??same.facade??wall.label,kind:style.kind??same.kind,
               widthIn:last.startIn+last.widthIn-same.startIn, planIds:group.map(p=>p.id),
               factId:fact.id,photos:fact.photos,continuous:!!style.continuous});
 }
 for (const p of plan) {
  const s=span(p);
  if (!used.has(p.id) && !wall.complete && !wall.clear.some(([a,b])=>a<=s[0]&&s[1]<=b))
    result.push(p); // Occlusion is not evidence to delete an as-built opening.
 }
 return result.sort((a,b)=>a.startIn-b.startIn);
}
