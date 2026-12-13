// Measured plan + merged photo facts → one cut per structural opening.
export function glazingSpec(profile) {
 const clear=profile==='clear-leaf';
 return {color:clear?'#8c9c99':'#929b9d',transparent:true,opacity:clear?.18:.60,
         depthWrite:false,roughness:clear?.18:.14,metalness:.12};
}

// Reframe an approximate view to include identified architectural landmarks.
// Keep the camera origin and pitch; do not move scene geometry to fix a crop.
export function frameLandmarks(eye,target,fov,aspect,points) {
 const [x,,z]=eye, dx=target[0]-x,dz=target[2]-z, distance=Math.hypot(dx,dz);
 if (!distance || !points.length || !(aspect>0)) return {target,fov};
 const bearing=Math.atan2(dx,dz);
 const angles=points.map(p=>{
  const t=Math.atan2(p[0]-x,p[2]-z)-bearing;
  return Math.atan2(Math.sin(t),Math.cos(t));
 });
 if(angles.some(a=>Math.abs(a)>=Math.PI/2)) return {target,fov};
 const lo=Math.min(...angles),hi=Math.max(...angles), heading=bearing+(lo+hi)/2;
 const required=2*Math.atan(Math.tan((hi-lo)/2+.06)/aspect)*180/Math.PI;
 return {target:[x+distance*Math.sin(heading),target[1],z+distance*Math.cos(heading)],fov:Math.max(fov,required)};
}

// Stations increase from the entry toward the sourced arrival paving edge.
export function entryRun({door,runEnd,threshold,arrival,landingWidth=8,tread=1.05,maxRise=.5,minRisers=2,maxRisers=3,lip=.15}) {
 const top=threshold-lip, end=door+landingWidth/2;
 const landing={start:door-landingWidth/2,end,top};
 if (![door,runEnd,threshold,arrival,landingWidth,tread,maxRise,lip].every(Number.isFinite)||tread<=0||landingWidth<=0||maxRise<=0||lip<0||
     !Number.isInteger(minRisers)||!Number.isInteger(maxRisers)||minRisers<0||maxRisers<minRisers||arrival>top)
  throw Error('Invalid approach run controls');
 const count=arrival===top?0:Math.min(maxRisers,Math.max(minRisers,Math.ceil((top-arrival)/maxRise)));
 const start=runEnd-count*tread, endTop=Math.min(top,arrival+count*maxRise);
 if(start<=end || (top-endTop)/(start-end)>.0833)throw Error('Insufficient approach run');
 const walk={start:end,end:start,startTop:top,endTop};
 const steps=Array.from({length:count},(_,i)=>({start:start+i*tread,end:i===count-1?runEnd:start+(i+1)*tread,
  top:i===count-1?arrival:endTop-(i+1)*(endTop-arrival)/count}));
 return {landing,walk,steps};
}

export function railStations(profile) {
 if(Array.isArray(profile)){
  if(profile[0]!==0||profile.at(-1)!==1||profile.some((v,i)=>!Number.isFinite(v)||(i>0&&v<=profile[i-1])))
   throw Error('Invalid rail stations');
  return profile;
 }
 return profile==='three-stack'?[0,1/3,2/3,1]:profile==='offset'?[0,.62,1]:profile==='horizontal'?[0,.48,1]:[0,1];
}

export const openingKind = kind => ['entry','slider','door'].includes(kind) ? 'door' : 'window';

export function resolveOpenings(measured, wall, length, styles={}) {
 if (!wall) throw Error('Missing opening inventory for an exterior wall');
 if (Math.abs(wall.length-length)>1e-5) throw Error('Opening evidence uses a different wall registration');
 const inches=length*12, used=new Set(), result=[];
 const mid=s=>(s[0]+s[1])/2;
 const plan=measured.filter(p=>p.source?.startsWith('FPG LINE ')||p.source==='Permit plan');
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
               factId:fact.id,photos:fact.photos,rails:style.rails,continuous:!!style.continuous});
 }
 for (const p of plan) {
  if (!used.has(p.id)) result.push(p); // Photos can style a surveyed cut, never erase it.
 }
 // A reviewed photo-only aperture may use an architectural station and
 // a ratio to a measured reference. Never promote it to a measured cut.
 for (const [index,fact] of wall.openings.entries()) {
  const e=styles[fact.identity]?.landmark;
  if (!e || matched.some(m=>m.index===index)) continue;
  const photos=[...new Set(e.photos)].filter(p=>fact.photos.includes(p));
  const ref=plan.find(p=>p.id===e.referenceId);
  const station=e.anchor==="adjacent-volume-corner" ? ({start:0,end:inches}[e.endpoint]) : e.stationIn;
  if (photos.length<2 || !ref || !Number.isFinite(station) ||
      !(e.widthRatio>0 && e.widthRatio<=1) || !['start','end'].includes(e.edge)) continue;
  const widthIn=Math.min(48,Math.max(12,2*Math.round(ref.widthIn*e.widthRatio/2)));
  const startIn=station-(e.edge==='end'?widthIn:0), end=startIn+widthIn;
  if(startIn<0 || end>inches || plan.concat(result).some(p=>p.startIn<end&&p.startIn+p.widthIn>startIn)) continue;
  if(matched.some(m=>(m.index<index)!==(m.start<startIn))) continue;
  matched.push({index,start:startIn});
  result.push({id:fact.id,factId:fact.id,kind:fact.kind,facade:ref.facade,startIn,widthIn,
               sillIn:e.sillIn??0,headIn:e.headIn??ref.headIn,photos,planIds:[],source:'photo-landmark',landmark:e});
 }
 return result.sort((a,b)=>a.startIn-b.startIn);
}
