// Sweep the actual rendered meshes, not the parser's expected apertures.
// A ray through installed glazing is intentional. A missing pane is not.
export function scanShell(T, root, {azimuths=16, elevations=[6,24,52], step=.42, locate}={}) {
  const shells=new Set(['roof','roof-wall','roof-glass','roof-member','roof-detail','story-band','exterior-shell','upper-shell','glass','opening-frame','garage-door','garage-reveal','exterior-door','foundation','threshold','slab-edge']);
  const interiors=new Set(['floor','wall','fixture','stair','door']);
  const exposed=/^(carport|garage|balcony|porch|patio|deck)$/i;
  root.updateWorldMatrix(true,true);
  const meshes=[];
  root.traverseVisible(o=>{
    const d=o.userData,k=d.kind;
    if (!o.isMesh || !(shells.has(k)||interiors.has(k))) return;
    const bounds=new T.Box3().setFromObject(o,true);
    if (!bounds.isEmpty()) meshes.push({o,bounds:bounds.expandByScalar(.00002),interior:!shells.has(k)&&!d.exterior&&!(k==='floor'&&exposed.test(d.room||''))});
  });
  const bounds=meshes.reduce((b,m)=>b.union(m.bounds),new T.Box3());
  if (bounds.isEmpty() || !meshes.some(m=>m.interior)) return {status:'unscored',cameras:0,rays:0,leaks:0,byMesh:[]};
  const center=bounds.getCenter(new T.Vector3()), radius=bounds.getSize(new T.Vector3()).length();
  const byMesh=new Map(), byLocation=new Map(), ray=new T.Raycaster(), hit=[];
  let cameras=0,rays=0,leaks=0;
  for(const deg of elevations) for(let az=0;az<azimuths;az++){
    cameras++;
    const a=az*Math.PI*2/azimuths,e=deg*Math.PI/180;
    const back=new T.Vector3(Math.cos(a)*Math.cos(e),Math.sin(e),Math.sin(a)*Math.cos(e));
    const right=new T.Vector3(-Math.sin(a),0,Math.cos(a)), up=right.clone().cross(back);
    const w=Math.ceil(radius/step), bins=new Map();
    for(const m of meshes){
      let loX=Infinity,hiX=-Infinity,loY=Infinity,hiY=-Infinity,near=-Infinity;
      for(const x of [m.bounds.min.x,m.bounds.max.x])for(const y of [m.bounds.min.y,m.bounds.max.y])for(const z of [m.bounds.min.z,m.bounds.max.z]){
        const p=new T.Vector3(x,y,z).sub(center), u=p.dot(right)/step,v=p.dot(up)/step;
        loX=Math.min(loX,u);hiX=Math.max(hiX,u);loY=Math.min(loY,v);hiY=Math.max(hiY,v);near=Math.max(near,p.dot(back));
      }
      const item={...m,near:radius-near};
      for(let i=Math.ceil(loX);i<=Math.floor(hiX);i++)for(let j=Math.ceil(loY);j<=Math.floor(hiY);j++){
        const key=i*(2*w+1)+j;
        if(!bins.has(key))bins.set(key,{i,j,candidates:[],target:false});
        const b=bins.get(key);b.candidates.push(item);b.target||=m.interior;
      }
    }
    for(const {i,j,candidates,target} of bins.values()){
      if(!target)continue;
      rays++;
      // Offset the grid slightly so exact triangle-edge hits
      // don't decide whether a coincident corner is open.
      const p=center.clone().addScaledVector(back,radius).addScaledVector(right,i*step+.0000031).addScaledVector(up,j*step+.0000017);
      ray.set(p,back.clone().negate());
      let first=null, distance=Infinity;
      for(const item of candidates.sort((m,n)=>m.near-n.near || Number(m.interior)-Number(n.interior))){
        if(item.near>distance+1e-5)break;
        if(!ray.ray.intersectsBox(item.bounds))continue;
        hit.length=0;item.o.raycast(ray,hit);
        for(const h of hit)if(h.distance<distance-1e-5 || (Math.abs(h.distance-distance)<=1e-5&&!item.interior)){
          first=item;distance=h.distance;
        }
      }
      if(!first?.interior)continue;
      leaks++;
      if(locate){const key=locate(ray.ray,distance);byLocation.set(key,(byLocation.get(key)??0)+1);}
      const o=first.o,d=o.userData;
      if(!byMesh.has(o))byMesh.set(o,{wall:d.wall,kind:d.kind,name:o.name,room:d.room,src:d.src,count:0,samples:[]});
      const row=byMesh.get(o);row.count++;
      if(row.samples.length<5)row.samples.push({direction:back.toArray(),point:ray.ray.at(distance,new T.Vector3()).toArray()});
    }
  }
  return {status:leaks?'fail':'pass',cameras,rays,leaks,byMesh:[...byMesh.values()].sort((a,b)=>b.count-a.count),
    ...(locate?{byLocation:[...byLocation].sort((a,b)=>b[1]-a[1]).map(([location,count])=>({
      location,count,pctOfRays:100*count/rays,pctOfLeaks:100*count/leaks}))}:{})};
}
