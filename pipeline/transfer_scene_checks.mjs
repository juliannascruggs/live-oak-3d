// Compare generated meshes to a frozen source inventory, not the mutated build input.
import * as T from '../build/node_modules/three/build/three.module.js';
import {check as overlap} from '../app/qa/overlap_check.js';

const TOL = 2/12;
const visible = (group, predicate) => {
  const out=[];
  group?.traverseVisible(m=>{ if(m.isMesh&&predicate(m.userData))out.push(m); });
  return out;
};
const box = m=>new T.Box3().setFromObject(m,true);
const center = m=>box(m).getCenter(new T.Vector3());
const hits = (meshes, x, z, y, far) => new T.Raycaster(new T.Vector3(x,y,z),new T.Vector3(0,-1,0),0,far).intersectObjects(meshes)[0];

export function audit(root, source, scope) {
  root.updateMatrixWorld(true);
  const errors=[];
  const fail=(code, detail)=>errors.push({code,detail});
  const {house,site}=source;
  const group = level=>root.getObjectByName(`floor${level}`);
  if(scope==='rooms') for(const f of house.floors){
    const rooms=new Set(visible(group(f.level),d=>d.kind==='floor').map(m=>m.userData.roomId));
    for(const r of f.rooms??[])if(!rooms.has(r.id))fail('missing-room',`${f.level}:${r.id}`);
  }
  if(scope==='walls')for(const f of house.floors){
    const walls=new Set(f.walls.map(w=>w.id));
    for(const m of visible(group(f.level),d=>d.kind==='wall'))if(!walls.has(m.userData.renderWallId))
      fail('extra-partition',`${f.level}:${m.userData.renderWallId}`);
  }
  if(scope==='openings')for(const f of house.floors){
    const parts=visible(group(f.level),d=>d.kind==='wall');
    const rendered=parts.filter(m=>m.userData.renderAperture);
    for(const o of f.openings??[]){
      const expected=[o.at,o.at+o.width,o.sill??0,o.head??(o.kind==='window'?7:6.8)];
      const matches=rendered.some(({userData:{renderWallId:wall,renderAperture:a}})=>
        wall===o.wall&&a[4]===o.kind&&expected.every((v,i)=>Math.abs(a[i]-v)<=TOL));
      // Source jambs identify interior sample points; a labeled lintel alone
      // cannot prove that the cut beneath it is physically open.
      const w=f.walls.find(w=>w.id===o.wall);
      const [dx,dy]=w?w.b.map((v,i)=>v-w.a[i]):[0,0];
      const len=Math.hypot(dx,dy), u=dx/len, v=dy/len;
      const probes=matches&&len>0&&[.2,.5,.8].every(s=>{
        const d=o.at+s*o.width;
        const margin=w.t/2+.05;
        const from=new T.Vector3(w.a[0]+u*d-v*margin,f.z+(expected[2]+expected[3])/2,-(w.a[1]+v*d+u*margin));
        const ray=new T.Raycaster(from,new T.Vector3(v,0,u),0,2*margin);
        return !ray.intersectObjects(parts.filter(m=>m.userData.renderWallId===o.wall)).length;
      });
      if(!probes)fail('opening-mismatch',`${f.level}:${o.id} ${o.wall} ${expected.join('/')}`);
    }
  }
  if(scope==='registration')for(const f of house.floors.slice(1)){
    const data=new Map(f.walls.map(w=>[w.id,w]));
    for(const m of visible(group(f.level),d=>d.kind==='wall')){
      const w=data.get(m.userData.renderWallId);
      if(!w)continue;
      const p=center(m), a=new T.Vector2(...w.a), b=new T.Vector2(...w.b), n=b.clone().sub(a).normalize();
      const q=new T.Vector2(p.x,-p.z).sub(a);
      if(Math.abs(n.cross(q))>TOL)fail('story-offset',`${f.level}:${w.id}`);
    }
  }
  if(scope==='site'){
    const fences=(site.fences??[]).flatMap(f=>f.line.slice(1).map((b,i)=>({a:f.line[i],b,src:f.src})));
    for(const m of visible(root,d=>d.kind==='fence')){
      const p=center(m), len=m.geometry.parameters.width;
      if(!fences.some(({a,b,src})=>src===m.userData.src&&Math.abs((a[0]+b[0])/2-p.x)<TOL&&
         Math.abs((a[1]+b[1])/2+p.z)<TOL&&Math.abs(Math.hypot(b[0]-a[0],b[1]-a[1])-len)<TOL))
        fail('unsupported-fence',`${p.x.toFixed(2)},${(-p.z).toFixed(2)}`);
    }
  }
  if(scope==='grade')for(const [x,z] of source.grade_stations){
    const lot=hits(visible(root,d=>d.kind==='lot'),x,z,200,500);
    const base=hits(visible(root,d=>d.kind==='foundation'),x,z,200,500);
    if(!lot||!base||Math.abs(lot.point.y-site.grade)>1/12||Math.abs(base.point.y-house.floors[0].z)>.01||
       Math.abs(box(base.object).min.y-lot.point.y)>1/12)fail('grade-gap',`${x.toFixed(2)},${z.toFixed(2)}`);
  }
  if(scope==='roof')for(const [x,z,y] of source.roof_stations){
    const got=hits(visible(root,d=>d.kind==='roof'),x,z,200,500);
    if(!got||Math.abs(got.point.y-y)>.55)fail('roof-coverage',`${x.toFixed(2)},${z.toFixed(2)}`);
  }
  if(scope==='overlap'){
    // Separate unrelated existing defects from the injected defect by reporting each pair.
    const res=overlap(root,{limit:Infinity,identify:m=>m.uuid});
    for(const p of res.top)if(p.exact>1)fail('coplanar-overlap',[p.a,p.b].sort().join(' / '));
  }
  return errors;
}

// Use world-space ray probes from known interior sample points of each source
// plan outline. These are calibrated fixture roof/grade stations, not a survey.
export function stations(house,interiorPoints) {
  const grade_stations=interiorPoints[0].map(([x,y])=>[x,-y]);
  function contains(poly,x,y){
    return poly.reduce((ok,[a,b],i)=>{
      const [c,d]=poly[(i+1)%poly.length];
      return (b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a?!ok:ok;
    },false);
  }
  const roof_stations=interiorPoints.flat().map(([x,y])=>[x,-y,
    Math.max(...house.floors.filter(f=>contains(f.outline,x,y)).map(f=>f.z+f.ceiling+.5))]);
  return {grade_stations,roof_stations};
}
