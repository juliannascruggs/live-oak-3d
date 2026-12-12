import * as T from 'three';

// Check the actual top surfaces along the sourced walking axis, not AABB height
// maxima (which miss buried slabs and gaps at sloped transitions).
export function check(root,{path,entry,arrival,axis,normal,width,minRisers,maxRisers,maxRise,terrain}) {
 if(!path||!entry||!arrival)return {pass:false,errors:['Missing approach, entry or arrival mesh']};
 root.updateMatrixWorld(true);
 const v=new T.Vector3(), ray=new T.Raycaster(),down=new T.Vector3(0,-1,0);
 const coord=(x,z,dir)=>x*dir[0]+z*dir[1];
 const box=m=>new T.Box3().setFromObject(m,true);
 const center=box(entry).getCenter(v);
 const station=coord(center.x,center.z,axis), doorN=coord(center.x,center.z,normal);
 const errors=[];
 const rows=path.children.filter(m=>m.isMesh).map(m=>{
  const p=m.geometry.attributes.position, values=[], ns=[];
  for(let i=0;i<p.count;i++){
   v.fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld);
   values.push(coord(v.x,v.z,axis));ns.push(coord(v.x,v.z,normal));
  }
  return {m,start:Math.min(...values),end:Math.max(...values),left:Math.min(...ns),right:Math.max(...ns)};
 }).sort((a,b)=>a.start-b.start);
 const [landing,walk,...treads]=rows;
 if(!landing||!walk||landing.m.userData.approachRole!=='landing'||walk.m.userData.approachRole!=='walk')
  return {pass:false,errors:['Missing ordered landing and walk']};
 if(treads.length<minRisers||treads.length>maxRisers||treads.some(r=>r.m.userData.approachRole!=='tread'))errors.push('Wrong riser count/order');
 const epsilon=.005;
 const sample=(m,s,n)=>{
  ray.set(new T.Vector3(s*axis[0]+n*normal[0],100,s*axis[1]+n*normal[1]),down);
  return ray.intersectObject(m,true)[0]?.point.y;
 };
 const mid=(landing.left+landing.right)/2;
 let prevEnd, prevHeight;
 const slopes=[], risers=[];
 for(const r of rows){
  if(!r.m.userData.src||new Set(r.m.userData.photoIds).size<2)errors.push('Unsupported approach mesh');
  if(r.right-r.left<width-epsilon||Math.abs(r.left-landing.left)>epsilon||Math.abs(r.right-landing.right)>epsilon)errors.push('Narrow or misaligned walk');
  const start=sample(r.m,r.start+epsilon,mid), end=sample(r.m,r.end-epsilon,mid);
  if(start===undefined||end===undefined){errors.push('No walk surface');continue;}
  if(prevEnd!==undefined){
   if(Math.abs(r.start-prevEnd)>epsilon)errors.push('Gap or overlap between segments');
   const rise=prevHeight-start;
   if(r.m.userData.approachRole==='tread'){
    risers.push(rise*12);
    if(rise<=epsilon||rise>maxRise+epsilon)errors.push('Riser exceeds grade model');
   }else if(Math.abs(rise)>epsilon)errors.push('Landing and walk do not meet');
  }
  if(r.end-r.start>2*epsilon){
   slopes.push(Math.abs(end-start)/(r.end-r.start));
   if(slopes.at(-1)>.0833)errors.push('Approach is too steep');
  }
  // The lower treads are permitted to replace gravel locally, but their
  // centre must not be buried by the rendered terrain.
  const s=(r.start+r.end)/2;
  const surface=sample(r.m,s,mid), grade=terrain&&sample(terrain,s,mid);
  if(grade!=null&&surface!=null&&grade>surface+epsilon)errors.push('Walk surface buried in grade');
  prevEnd=r.end;prevHeight=end;
 }
 const lt=sample(landing.m,station,mid), threshold=box(entry).min.y;
 if(station<=landing.start||station>=landing.end||lt==null||threshold-lt<-.005||threshold-lt>.2||Math.abs(landing.left-doorN)>.2)errors.push('Landing misses door threshold');
 const parking=sample(arrival,prevEnd+epsilon,mid);
 if(parking==null||Math.abs(parking-prevHeight)>epsilon)errors.push('Approach misses arrival paving');
 return {pass:!errors.length,errors:[...new Set(errors)],risersIn:risers.map(v=>Math.round(v*100)/100),slopes,segments:rows.length};
}
