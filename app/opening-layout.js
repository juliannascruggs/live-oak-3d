// Measured plan + merged photo facts → one cut per structural opening.
export const openingKind = kind => ['entry','slider','door'].includes(kind) ? 'door' : 'window';

export function resolveOpenings(measured, wall, length, height, styles={}) {
 if (!wall) throw Error('Missing opening inventory for an exterior wall');
 if (Math.abs(wall.length-length)>1e-5) throw Error('Opening evidence uses a different wall registration');
 const inches=length*12, used=new Set();
 const span=p=>[p.startIn/inches,(p.startIn+p.widthIn)/inches];
 const mid=s=>(s[0]+s[1])/2;
 const intersects=(a,b)=>a[0]<b[1]&&b[0]<a[1];
 const result=wall.openings.map(fact=>{
  const style=styles[fact.identity]??{};
  const candidates=measured.filter(p=>!used.has(p.id)&&openingKind(p.kind)===fact.kind&&
    (intersects(span(p),fact.span)||Math.abs(mid(span(p))-mid(fact.span))<.11))
    .sort((a,b)=>Math.abs(mid(span(a))-mid(fact.span))-Math.abs(mid(span(b))-mid(fact.span)));
  const same=candidates[0];
  const joined=style.continuous && candidates.length>1;
  // Preserve surveyed jambs/height for a clearly matching individual unit;
  // approximate photo fractions control new or conflicting openings.
  const usePlan=same&&!joined&&intersects(span(same),fact.span);
  if (same) used.add(same.id);
  if (joined) for(const p of measured.filter(p=>intersects(span(p),fact.span))) used.add(p.id);
  const [a,b]=usePlan?span(same):fact.span;
  const [sill,head]=fact.height.map(q=>q*height*12);
  return {id: same?.id??fact.id, facade:style.facade??same?.facade??wall.label, ...(usePlan?same:{}),
          kind:style.kind??same?.kind??fact.kind, startIn:a*inches,widthIn:(b-a)*inches,
          sillIn:same&&!joined?same.sillIn:sill,headIn:same&&!joined?same.headIn:head,
          factId:fact.id, photos:fact.photos, continuous:!!style.continuous};
 });
 for (const p of measured) {
  const s=span(p);
  if (!used.has(p.id) && !wall.complete && !wall.clear.some(([a,b])=>a<=s[0]&&s[1]<=b))
    result.push(p); // Occlusion is not evidence to delete an as-built opening.
 }
 return result.sort((a,b)=>a.startIn-b.startIn);
}
