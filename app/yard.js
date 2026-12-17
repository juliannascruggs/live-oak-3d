export function referenceTree(site) {
  const trees=(site?.trees??[]).filter(t=>t.lot==='own' && t.src && t.at?.every(Number.isFinite));
  return trees.find(t=>t.reference) ?? trees.sort((a,b)=>b.r-a.r)[0];
}

export function distanceToTree(o, tree) {
  const [x,z]=tree.at;
  if(o.type!=='fence') return Math.hypot(x-o.x,z-o.z);
  const yaw=o.yaw??o.turn*Math.PI/2, dx=Math.cos(yaw), dz=-Math.sin(yaw), half=o.w/24;
  const along=Math.max(-half,Math.min(half,(x-o.x)*dx+(z-o.z)*dz));
  return Math.hypot(x-o.x-along*dx,z-o.z-along*dz);
}

function inside(x,z,points) {
  let result=false;
  for(let i=0,j=points.length-1;i<points.length;j=i++) {
    const [a,b]=points[i],[c,d]=points[j];
    if((b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a) result=!result;
  }
  return result;
}

export function yardStart(lot, outline, tree, existing) {
  if(!lot?.length) return null;
  const xs=lot.map(p=>p[0]), zs=lot.map(p=>p[1]);
  const candidates=[];
  for(let i=1;i<17;i++) for(let j=1;j<17;j++) {
    const x=Math.min(...xs)+(Math.max(...xs)-Math.min(...xs))*i/17;
    const z=Math.min(...zs)+(Math.max(...zs)-Math.min(...zs))*j/17;
    if(!inside(x,z,lot) || inside(x,z,outline) || existing.some(p=>Math.hypot(x-p.x,z-p.z)<2)) continue;
    const d = tree ? Math.hypot(x-tree.at[0],z-tree.at[1]) : 12;
    candidates.push({x,z,score:Math.abs(d-12)});
  }
  return candidates.sort((a,b)=>a.score-b.score)[0] ?? null;
}
