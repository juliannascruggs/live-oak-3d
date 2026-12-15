// Match a registered perimeter edge to a nearby, parallel wall face. Do not
// average competing faces, or extend across a different plane or bay.
export function alignRim(poly, walls) {
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1], sub=(a,b)=>a.map((x,i)=>x-b[i]);
  const winding=Math.sign(poly.reduce((s,p,i)=>{const q=poly[(i+1)%poly.length];return s+p[0]*q[1]-p[1]*q[0];},0));
  const edges=poly.map((a,i)=>{
    const b=poly[(i+1)%poly.length], delta=sub(b,a), len=Math.hypot(...delta), u=delta.map(v=>v/len), n=[winding*u[1],-winding*u[0]];
    const candidates=[];
    for(const w of walls){
      const d=sub(w.b,w.a), l=Math.hypot(...d);
      if(len<.25 || l<.25 || Math.abs(dot(d,n))>.002*l)continue;
      const p=sub(w.a,a), q=sub(w.b,a), shift=(dot(p,n)+dot(q,n))/2+w.t/2;
      const from=Math.max(0,Math.min(dot(p,u),dot(q,u))),to=Math.min(len,Math.max(dot(p,u),dot(q,u)));
      if(to-from>Math.min(.25,len*.2) && Math.abs(shift)<=1/12)candidates.push({shift,from,to});
    }
    candidates.sort((a,b)=>a.from-b.from);
    let covered=0,end=0;
    for(const {from,to} of candidates){covered+=Math.max(0,to-Math.max(from,end));end=Math.max(end,to);}
    const offsets=candidates.map(c=>c.shift);
    const shift=covered>=len*.75 && Math.max(...offsets)-Math.min(...offsets)<=.25/12
      ? offsets.reduce((a,b)=>a+b,0)/offsets.length:0;
    // Paired parser ink can corroborate an inset, but cannot move a rim
    // beyond the independently drawn exterior wall face.
    return {n,shift:Math.min(0,shift)};
  });
  return poly.map((p,i)=>{
    const a=edges.at(i-1),b=edges[i], det=a.n[0]*b.n[1]-a.n[1]*b.n[0];
    if(!Number.isFinite(det))return p;
    if(Math.abs(det)<.05){
      // Do not amplify drawing kinks into long spikes.
      return p.map((x,j)=>x+(a.n[j]*a.shift+b.n[j]*b.shift)/2);
    }
    const dx=(a.shift*b.n[1]-a.n[1]*b.shift)/det, dy=(a.n[0]*b.shift-a.shift*b.n[0])/det;
    return Math.hypot(dx,dy)<=.15?[p[0]+dx,p[1]+dy]:p;
  });
}
