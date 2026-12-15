// Local conceptual cut grade. Keep the registered slab and raw LiDAR fixed.
const CLEARANCE=.5, BLEND=4;
const d=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
function distanceToFootprint(p,ring){
 let inside=false, nearest=Infinity;
 for(let i=0;i<ring.length;i++){
  const a=ring[i],b=ring[(i+1)%ring.length],ux=b[0]-a[0],uy=b[1]-a[1],l2=ux*ux+uy*uy;
  const t=l2?Math.max(0,Math.min(1,((p[0]-a[0])*ux+(p[1]-a[1])*uy)/l2)):0;
  nearest=Math.min(nearest,d(p,[a[0]+ux*t,a[1]+uy*t]));
  if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<a[0]+ux*(p[1]-a[1])/uy)inside=!inside;
 }
 return inside?0:nearest;
}

export function gradeTerrain(dem, pads, sample){
 if(!pads.length)return dem;
 const [w,h]=dem.grid_size,[dx,dy]=dem.cell_ft,[x0,y0]=dem.vertices[0];
 const n=Math.max(1,Math.ceil(Math.hypot(dx,dy)/1.5)), sx=dx/n,sy=dy/n;
 const width=(w-1)*n+1,height=(h-1)*n+1, reach=Math.hypot(sx,sy)+.01;
 const areas=pads.map(({perimeter,top_ft})=>{
  const x=perimeter.map(p=>p[0]),y=perimeter.map(p=>p[1]),margin=reach+BLEND;
  return {perimeter,limit:top_ft-CLEARANCE,lo:[Math.min(...x)-margin,Math.min(...y)-margin],hi:[Math.max(...x)+margin,Math.max(...y)+margin]};
 });
 const vertices=[],triangles=[];
 for(let i=0;i<height;i++)for(let j=0;j<width;j++){
  const x=x0+j*sx,y=y0-i*sy;
  const raw=sample(dem,x,y);let z=raw;
  for(const {perimeter,limit,lo,hi} of areas){
   if(raw<=limit||x<lo[0]||x>hi[0]||y<lo[1]||y>hi[1])continue;
   // All three corners of any triangle crossing the footprint are
   // clamped, not just grid vertices that lie inside the footprint.
   const t=Math.max(0,Math.min(1,(distanceToFootprint([x,y],perimeter)-reach)/BLEND));
   z=Math.min(z,limit+(raw-limit)*t*t*(3-2*t));
  }
  vertices.push([x,y,z]);
  const k=i*width+j;
  if(i<height-1&&j<width-1)triangles.push([k,k+width,k+1],[k+1,k+width,k+width+1]);
 }
 return {...dem,grid_size:[width,height],cell_ft:[sx,sy],vertices,triangles};
}

// Split the footing run at every DEM triangle edge (vertical, horizontal,
// and u+v integral). Between those stations grade is exactly affine.
export function foundationStations(dem,ring,sample){
 const [dx,dy]=dem.cell_ft,[x0,y0]=dem.vertices[0];
 return ring.flatMap((a,i)=>{
  const b=ring[(i+1)%ring.length];
  const grid=([x,y])=>[(x-x0)/dx,(y0-y)/dy,(x-x0)/dx+(y0-y)/dy];
  const start=grid(a),end=grid(b),stations=new Set([0]);
  for(let k=0;k<3;k++){
   const lo=Math.min(start[k],end[k]),hi=Math.max(start[k],end[k]);
   for(let line=Math.floor(lo)+1;line<hi;line++){
    const t=(line-start[k])/(end[k]-start[k]);
    if(t>1e-8&&t<1-1e-8)stations.add(t);
   }
  }
  return [...stations].sort((x,y)=>x-y).map(t=>{
   const x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,z=sample(dem,x,y);
   if(z===null)throw Error('Foundation falls outside the LiDAR crop');
   return [x,y,z];
  });
 });
}
