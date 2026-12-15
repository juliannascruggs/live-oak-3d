// Attribute an interior-first ray to its nearest *expected* entry point.
// This is a location heuristic, not source verification or a second pass gate.
const cross=(a,b)=>a[0]*b[1]-a[1]*b[0];
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]];
const inside=(p,ring)=>ring.reduce((hit,[x,y],i)=>{
  const [a,b]=ring[(i+1)%ring.length];
  return (y>p[1])!==(b>p[1])&&p[0]<(a-x)*(p[1]-y)/(b-y)+x?!hit:hit;
},false);
const outside=/^(carport|porch|covered porch|covered patio|patio|balcony|deck|outdoor living)$/i;

export function shellLocations(house){
  const floors=house.floors.map((f,i)=>{
    const plate=f.z+f.ceiling, prior=house.floors[i-1];
    const walls=new Map(f.walls.filter(w=>!w.preview_excluded).map(w=>[w.id,w]));
    const openings=(f.openings??[]).flatMap(o=>{
      const w=walls.get(o.wall);if(!w||!o.src)return [];
      const d=sub(w.b,w.a),len=Math.hypot(...d);
      if(!(len>0&&o.at>=-.001&&o.width>0&&o.at+o.width<=len+.001))return [];
      const offset=f.z+(o.floor_offset??0);
      return [{a:w.a,d:d.map(v=>v/len),lo:o.at,hi:o.at+o.width,t:w.t/2+.20,
        sill:(o.sill??0)+offset,head:(o.head??(o.kind==='window'?7:6.8))+offset}];
    });
    const band=house.story_bands?.find(b=>b.level===f.level);
    const priorPlate=band?.bottom ?? (prior?prior.z+prior.ceiling:f.z-.4);
    const outer=(band?.sections??[]).map(s=>s.poly);
    return {f,plate,priorPlate,openings,outer:outer.length?outer:[f.outline],porches:(f.rooms??[]).filter(r=>outside.test(r.name||'')).map(r=>r.poly)};
  });
  const top=floors.at(-1).plate;
  return (ray,distance)=>{
    const p=[ray.origin.x,-ray.origin.z],d=[ray.direction.x,-ray.direction.z];
    const y=ray.origin.y,dy=ray.direction.y;
    const point=t=>p.map((v,i)=>v+t*d[i]);
    let best=-Infinity,category='outside plan / unresolved';
    const record=(t,k)=>{if(t>=0&&t<=distance+.002&&t>best){best=t;category=k;}};
    for(const [i,{f,plate,priorPlate,openings,outer,porches}] of floors.entries()){
      for(const h of [plate, ...(i===floors.length-1?[top+.5]:[])])if(dy<0){
        const t=(h-y)/dy;
        if(t>=0&&t<=distance+.002&&inside(point(t),f.outline))record(t,'roof plane');
      }
      for(const ring of new Set([f.outline,...outer]))for(const [j,a] of ring.entries()){
        const edge=sub(ring[(j+1)%ring.length],a),den=cross(d,edge);
        if(Math.abs(den)<1e-8)continue;
        const v=sub(a,p),t=cross(v,edge)/den,k=cross(v,d)/den;
        if(k<0||k>1||t<0||t>distance+.002||t<=best)continue;
        const z=y+t*dy;
        if(z<priorPlate-.001||z>plate+(i===floors.length-1?3:0))continue;
        if(z<f.z){if(outer.includes(ring))record(t,i?'interstory band':'ground-floor wall band');continue;}
        if(ring!==f.outline)continue;
        const hit=point(t);
        if(openings.some(o=>{
          const q=sub(hit,o.a),s=q[0]*o.d[0]+q[1]*o.d[1];
          return z>=o.sill&&z<=o.head&&Math.abs(cross(o.d,q))<=o.t&&s>=o.lo&&s<=o.hi;
        }))record(t,'opening without closure hit');
        else if(porches.some(r=>inside(point(Math.max(0,t-.15)),r)))record(t,'porch / covered area');
        else record(t,z>plate-.25?'upper wall-to-roof':i?'upper wall band':'ground-floor wall band');
      }
    }
    return category;
  };
}
