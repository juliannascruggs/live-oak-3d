// Use a corroborated, surface-scoped appearance only when no design edit owns it.
export function sourcedRenderFinish(data, mat){
  if(data.surface!=='cabinets'||data.designFinish||data.cabinetDesign||mat.userData?.productUrl||!/^White oak(?: \d+)?$/.test(mat.name))return null;
  const byCapture=new Map();
  for(const {photo,capture,finish} of data.renderFinishEvidence??[]){
    if(!photo||!capture||!finish)continue;
    if(!byCapture.has(capture))byCapture.set(capture,new Set());
    byCapture.get(capture).add(finish);
  }
  const votes=[...byCapture.values()];
  const paint=votes.filter(v=>v.size===1&&v.has('paint-white')).length;
  return paint>=2&&paint>votes.length/2?'paint-white':null;
}
