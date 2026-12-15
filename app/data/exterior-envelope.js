// Envelope for generated permit previews. The source perimeter is independent
// of room finishes and is never used to change a room or invent an opening.
const EPS=1e-5;
const cross=(a,b)=>a[0]*b[1]-a[1]*b[0];
const delta=(a,b)=>[a[0]-b[0],a[1]-b[1]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1];
const other=(p,u,t)=>[p[0]+u[0]*t,p[1]+u[1]*t];
const clamp=(t,lo,hi)=>Math.min(hi,Math.max(lo,t));
function onPolygon(p, ring){
  let inside=false;
  for(let i=0;i<ring.length;i++){
    const a=ring[i],b=ring[(i+1)%ring.length],ab=delta(b,a),ap=delta(p,a);
    if(Math.abs(cross(ab,ap))<EPS && dot(ap,delta(p,b))<=EPS) return true;
    if((a[1]>p[1])!==(b[1]>p[1]) && p[0]<a[0]+(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1]))inside=!inside;
  }
  return inside;
}
function roofPlanes(facets){
  return facets.flatMap(f=>{
    if(!f.src||['awning_metal','glass'].includes(f.material))return [];
    const a=f.vertices[0];
    for(let i=1;i<f.vertices.length-1;i++){
      const b=f.vertices[i],c=f.vertices[i+1],ab=delta(b,a),ac=delta(c,a),det=cross(ab,ac);
      if(Math.abs(det)<EPS)continue;
      const h=p=>a[2]+((b[2]-a[2])*cross(delta(p,a),ac)+(c[2]-a[2])*cross(ab,delta(p,a)))/det-(f.thickness??0);
      return [{...f,h,min:Math.min(...f.vertices.map(h)),max:Math.max(...f.vertices.map(h))}];
    }
    return [];
  });
}
function hitsOnRun(a,u,len,ring){
  const knots=[0,len];
  for(let i=0;i<ring.length;i++){
    const p=delta(ring[i],a),q=delta(ring[(i+1)%ring.length],a),pq=delta(q,p),d=cross(u,pq);
    if(Math.abs(d)<EPS){
      if(Math.abs(cross(u,p))<EPS)knots.push(clamp(dot(u,p),0,len),clamp(dot(u,q),0,len));
    }else{
      const k=cross(p,u)/d,t=cross(p,pq)/d;
      if(k>=-EPS&&k<=1+EPS&&t>0&&t<len)knots.push(t);
    }
  }
  return intervals(knots).filter(([lo,hi])=>onPolygon(other(a,u,(lo+hi)/2),ring));
}
const intervals=knots=>knots.sort((a,b)=>a-b).slice(1).flatMap((t,i)=>t-knots[i]>EPS?[[knots[i],t]]:[]);
const exteriorKinds=new Set(['window','slider','door','garage','opening']);
const sourceFor=f=>f.exterior_outline_src || f.outline_src || (Number.isInteger(f.raster_page)&&`pdf:p${f.raster_page}: provisional raster outline`);

export function exteriorEnvelope(house,{baseline=false,foundation}={}){
  const facets=house.roof_facets??[], planes=roofPlanes(facets), rows=[], caps=[], datumGaps=[], unmatched=[];
  if(baseline)return {rows,closedDoors:new Map(),datumGaps,unmatched,roof:planes.length?'sourced-facets':'legacy'};
  const floors=house.floors;
  const enabled=f=>sourceFor(f)&&f.outline?.length>=3;
  const closedDoors=new Map();
  for(const [i,f] of floors.entries()){
    if(!enabled(f))continue;
    const sibling=j=>floors[j]?.building===f.building?floors[j]:undefined;
    const src=sourceFor(f),slab=f.z,plate=slab+f.ceiling,next=sibling(i+1),prior=sibling(i-1);
    // Preserve independently reconciled facade skins instead of overlaying new planes.
    const installed=(house.roof_walls??[]).some(w=>w.name==='Permit exterior face'&&Math.abs(w.vertices[0][2]-slab)<.01);
    if(installed)continue;
    const ring=f.exterior_outline??f.outline, walls=new Map(f.walls.filter(w=>!w.preview_excluded).map(w=>[w.id,w]));
    const apertures=[];
    for(const o of f.openings??[]){
      const w=walls.get(o.wall);
      if(!w||!exteriorKinds.has(o.kind)||!o.src)continue;
      const d=delta(w.b,w.a),l=Math.hypot(...d);
      const lo=o.at,hi=o.at+o.width;
      if(!(l>EPS&&lo>=-.001&&hi<=l+.001&&hi-lo>EPS)){
        if(w.exterior)unmatched.push(o.id);continue;
      }
      const sill=slab+(o.sill??0)+(o.floor_offset??0);
      const head=slab+(o.head??(o.kind==='window'?7:6.8))+(o.floor_offset??0);
      if(!(head>sill))continue;
      apertures.push({o,w,a:other(w.a,d,lo/l),b:other(w.a,d,hi/l),len:hi-lo,sill,head,spans:[]});
    }
    const supported=f.exterior_outline_roof_limit==='plate'?[]:planes.filter(p=>p.wall_level!==undefined?p.wall_level===f.level:
      p.max>slab+.1&&(!next||p.max<=next.z+EPS));
    const hasBand=house.story_bands?.some(b=>b.level===f.level);
    const bandStart=prior&&prior.z+prior.ceiling;
    const useBand=!hasBand&&prior&&bandStart<slab-EPS&&f.registration_src&&!/unregistered/i.test(f.registration_src);
    if(prior&&bandStart<slab-EPS&&!hasBand&&!useBand)datumGaps.push(f.level);
    for(const [j,a] of ring.entries()){
      const b=ring[(j+1)%ring.length],d=delta(b,a),len=Math.hypot(...d);
      if(len<EPS)continue;
      const u=d.map(x=>x/len),knot=[0,len], cuts=[], roofs=[];
      for(const op of apertures){
        const p=delta(op.a,a),q=delta(op.b,a);
        // Tolerate the centerline-to-face offset, not a skew/nearby wall.
        const reach=op.w.t/2+(op.w.exterior?.20:.08);
        if(Math.abs(cross(u,delta(q,p)))>.07||Math.max(Math.abs(cross(u,p)),Math.abs(cross(u,q)))>reach)continue;
        const [start,end]=[dot(u,p),dot(u,q)].sort((x,y)=>x-y);
        const lo=clamp(start,0,len),hi=clamp(end,0,len);
        if(hi-lo<=EPS)continue;
        // Unsourced candidate openings never create a new hole.
        cuts.push({...op,lo,hi}); knot.push(lo,hi);
        const axis=delta(op.b,op.a).map(x=>x/op.len);
        op.spans.push([dot(delta(other(a,u,lo),op.a),axis),dot(delta(other(a,u,hi),op.a),axis)].sort((x,y)=>x-y));
        const leaf=op.o.garage_leaf;
        if(op.o.kind==='garage' && leaf?.thickness_ft>0 && Number.isFinite(leaf.offset_ft)){
          const n=[-axis[1],axis[0]], offset=leaf.offset_ft, face=dot(delta(a,op.a),n);
          const inner=other(op.a,n,offset+Math.sign(face-offset)*leaf.thickness_ft/2);
          const station=p=>dot(delta(p,op.a),axis), point=(p,z)=>[...p,z];
          const p=other(a,u,lo),q=other(a,u,hi), r=other(inner,axis,station(p)),s=other(inner,axis,station(q));
          if(Math.abs(face-offset)>leaf.thickness_ft/2+EPS){
            const reveal=vertices=>rows.push({level:f.level,kind:'garage-reveal',src:op.o.src,vertices});
            for(const [front,back] of [[p,r],[q,s]]){
              const t=station(front);
              if(Math.min(Math.abs(t),Math.abs(t-op.len))<.001)
                reveal([point(front,op.sill),point(back,op.sill),point(back,op.head),point(front,op.head)]);
            }
            reveal([point(p,op.head),point(q,op.head),point(s,op.head),point(r,op.head)]);
          }
        }
      }
      for(const p of supported)for(const [lo,hi] of hitsOnRun(a,u,len,p.vertices)){
        roofs.push({p,lo,hi});knot.push(lo,hi);
        for(const z of [slab,plate,...cuts.flatMap(o=>[o.sill,o.head])]){
          const h0=p.h(other(a,u,lo))-z,h1=p.h(other(a,u,hi))-z;
          if(h0*h1<0)knot.push(lo+(hi-lo)*h0/(h0-h1));
        }
      }
      for(const [n,r] of roofs.entries())for(const s of roofs.slice(0,n)){
        const lo=Math.max(r.lo,s.lo),hi=Math.min(r.hi,s.hi);
        if(hi-lo<EPS)continue;
        const height=t=>r.p.h(other(a,u,t))-s.p.h(other(a,u,t));
        if(height(lo)*height(hi)<0)knot.push(lo+(hi-lo)*height(lo)/(height(lo)-height(hi)));
      }
      for(const [lo,hi] of intervals(knot)){
        const p=other(a,u,lo),q=other(a,u,hi),mid=(lo+hi)/2,m=other(a,u,mid);
        const cover=roofs.filter(r=>r.lo<=mid&&mid<=r.hi&&r.p.h(m)>slab+EPS).sort((r,s)=>r.p.h(m)-s.p.h(m))[0]?.p;
        const ceiling=cover?[cover.h(p),cover.h(q)]:[plate,plate];
        const emit=(kind,b0,b1,t0,t1,source=src)=>{
          if(Math.max(t0-b0,t1-b1)<=EPS)return;
          rows.push({level:f.level,kind,src:source,vertices:[[...p,b0],[...q,b1],[...q,Math.max(b1,t1)],[...p,Math.max(b0,t0)]]});
        };
        if(useBand)emit('story-band',bandStart,bandStart,slab,slab,`${src}; ${f.datum_src??f.registration_src}`);
        const baseCeiling=ceiling.map(z=>Math.min(z,plate));
        let cursor=prior||foundation?.replacesSlabEdge?slab:slab-.4; // only one face below the first-floor datum
        for(const o of cuts.filter(c=>c.lo<=mid&&mid<=c.hi).sort((r,s)=>r.sill-s.sill)){
          if(o.sill>cursor)emit('exterior-shell',cursor,cursor,...baseCeiling.map(z=>Math.max(cursor,Math.min(z,o.sill))));
          cursor=Math.max(cursor,o.head);
        }
        emit('exterior-shell',cursor,cursor,...baseCeiling);
        if(cover){
          // Apertures can meet or rise above the nominal plate (e.g. a taller slider).
          let high=plate;
          for(const o of cuts.filter(c=>c.lo<=mid&&mid<=c.hi).sort((r,s)=>r.sill-s.sill)){
            if(o.sill>high)emit('upper-shell',high,high,...ceiling.map(z=>Math.max(high,Math.min(z,o.sill))),`${src}; ${cover.src}`);
            high=Math.max(high,o.head);
          }
          emit('upper-shell',high,high,...ceiling,`${src}; ${cover.src}`);
        }
      }
    }
    for(const op of apertures){
      let dest=0;
      for(const [lo,hi] of op.spans.sort((a,b)=>a[0]-b[0])){
        if(lo>dest+.02)break;
        dest=Math.max(dest,hi);
      }
      if(dest<op.len-.02){if(op.w.exterior)unmatched.push(op.o.id);continue;}
      if(op.o.kind==='door'){
        if(!closedDoors.has(f.level))closedDoors.set(f.level,new Set());
        closedDoors.get(f.level).add(op.o.id);
      }
    }
  }
  if(house.roof_preview_caps?.length){
    caps.push(...new Set(house.roof_preview_caps.map(c=>c.level)));
  }else if(!facets.length)for(const f of floors)if(enabled(f))caps.push(f.level);
  return {rows,caps,closedDoors,datumGaps,unmatched,roof:planes.length?(caps.length?'partial-permit-roof':'sourced-facets'):caps.length?'unverified-flat-cap':'legacy'};
}
