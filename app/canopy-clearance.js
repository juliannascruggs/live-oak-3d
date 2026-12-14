// Keep the measured trunk anchor fixed. Compress only the canopy on the
// building side of the trunk, against a separating footprint support plane.
export function canopyClearance(anchor, polygon) {
  let best=null;
  for(let i=0;i<polygon.length;i++) {
    const a=polygon[i],b=polygon[(i+1)%polygon.length];
    const dx=b[0]-a[0],dz=b[1]-a[1], length=Math.hypot(dx,dz);
    if(!length)continue;
    for(const sign of [-1,1]) {
      const n=[sign*dz/length,-sign*dx/length];
      const dot=p=>n[0]*p[0]+n[1]*p[1];
      const wall=Math.max(...polygon.map(dot));
      const distance=dot(anchor)-wall;
      if(distance>1e-5&&(!best||distance>best.distance))best={n,anchor,distance};
    }
  }
  return best;
}
export function fitCanopyPoint(p,frame,radius) {
  if(!frame||radius<=0)return p;
  const {n,anchor,distance}=frame;
  const reach=(anchor[0]-p[0])*n[0]+(anchor[1]-p[1])*n[1];
  const allowed=Math.min(radius,distance*.94);
  if(reach<=0||allowed===radius)return p;
  const delta=reach-allowed*Math.min(1,reach/radius);
  return [p[0]+delta*n[0],p[1]+delta*n[1]];
}
