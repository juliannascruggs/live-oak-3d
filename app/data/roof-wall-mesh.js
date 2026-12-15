// Sections are computed in wall-local coordinates from permit roof facets.
export function roofWallPiece(T, sections, u0, u1, z0, z1, materials) {
  function clip(poly, measure) {
    const out=[];
    for(let i=0;i<poly.length;i++){
      const a=poly[i],b=poly[(i+1)%poly.length],d=measure(a),e=measure(b);
      if(d>=0)out.push(a);
      if((d<0)!==(e<0))out.push(a.map((x,j)=>x+(b[j]-x)*d/(d-e)));
    }
    return out;
  }
  const positions=[], groups=[];
  function tri(a,b,c,material){
    const p=b.map((x,i)=>x-a[i]),q=c.map((x,i)=>x-a[i]);
    if(Math.hypot(p[1]*q[2]-p[2]*q[1],p[2]*q[0]-p[0]*q[2],p[0]*q[1]-p[1]*q[0])<1e-9)return;
    groups.push([positions.length/3,3,material]); positions.push(...a,...b,...c);
  }
  for(const {vertices} of sections){
    const pieces=[clip(vertices,p=>z1-p[2]),clip(vertices,p=>p[2]-z1-1e-9).map(([u,v])=>[u,v,z1])];
    for(let poly of pieces){
      poly=clip(clip(clip(poly,p=>p[0]-u0),p=>u1-p[0]),p=>p[2]-z0);
      if(poly.length<3)continue;
      if(T.ShapeUtils.isClockWise(poly.map(([x,y])=>new T.Vector2(x,y)))) poly.reverse();
      const base=p=>[p[0],p[1],z0];
      for(const [i,j,k] of T.ShapeUtils.triangulateShape(poly.map(([x,y])=>new T.Vector2(x,y)),[])){
        tri(poly[i],poly[j],poly[k],4); tri(base(poly[k]),base(poly[j]),base(poly[i]),5);
      }
      const minV=Math.min(...vertices.map(p=>p[1])),maxV=Math.max(...vertices.map(p=>p[1]));
      for(let i=0;i<poly.length;i++){
        const a=poly[i],b=poly[(i+1)%poly.length];
        const equal=(n,k)=>Math.abs(a[n]-k)<1e-5&&Math.abs(b[n]-k)<1e-5;
        const material=equal(1,maxV)?2:equal(1,minV)?3:equal(0,u1)?0:1;
        tri(base(a),base(b),b,material); tri(base(a),b,a,material);
      }
    }
  }
  if(!positions.length)return null;
  const g=new T.BufferGeometry(); g.setAttribute('position',new T.Float32BufferAttribute(positions,3));
  for(const group of groups)g.addGroup(...group);g.computeVertexNormals();
  return new T.Mesh(g,materials);
}
