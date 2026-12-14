// Inner line of a finish lining is offset from the structural wall. At a
// corner the back and front stations therefore differ. Leaving both at the
// structural station exposes a 1/4-inch strip of end grain at each return.
export function liningJoins(outline, depths, index, liningDepth) {
  const n=outline.length, prev=(index+n-1)%n, next=(index+1)%n;
  const a=outline[index], b=outline[next];
  const unit=(a,b)=>{
    const x=b[0]-a[0], z=b[1]-a[1], length=Math.hypot(x,z);
    return [x/length,z/length];
  };
  const u=unit(a,b);
  return [unit(outline[prev],a),unit(b,outline[(next+1)%n])].map((v,end)=>{
    const d=depths[end?next:prev];
    const cross=u[0]*v[1]-u[1]*v[0], dot=u[0]*v[0]+u[1]*v[1];
    // A missing adjoining wall or a straight split is not a corner.
    if(!d||Math.abs(cross)<1e-6)return [0,0];
    return [(d-depths[index]*dot)/cross,
      (d+liningDepth-(depths[index]+liningDepth)*dot)/cross];
  });
}
