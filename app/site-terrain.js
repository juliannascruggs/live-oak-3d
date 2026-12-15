import {gradeTerrain, foundationStations} from './graded-terrain.js';

// DEM coordinates are local east, north, up, in feet. The generated house's
// group rotates both house and terrain into the editor frame (x, up, -north).
export function terrainHeight(dem,east,north){
 const [w,h]=dem.grid_size,[dx,dy]=dem.cell_ft,[x0,y0]=dem.vertices[0];
 const u=(east-x0)/dx,v=(y0-north)/dy;
 if(u< -1e-8||v< -1e-8||u>w-1+1e-8||v>h-1+1e-8)return null;
 const j=Math.max(0,Math.min(w-2,Math.floor(u))),i=Math.max(0,Math.min(h-2,Math.floor(v)));
 const s=Math.max(0,Math.min(1,u-j)),t=Math.max(0,Math.min(1,v-i)),k=i*w+j;
 const [a,b,c,d]=[k,k+1,k+w,k+w+1].map(n=>dem.vertices[n][2]);
 return s+t<=1?a+s*(b-a)+t*(c-a):d+(1-s)*(c-d)+(1-t)*(b-d);
}

export function measuredTerrain(site){
 return gradeTerrain(site.terrain,[site.foundation,...(site.grade_pads??[])].filter(p=>p?.perimeter?.length>=3),terrainHeight);
}

export function addMeasuredSite(T,group,site,dem=measuredTerrain(site)){
 const geometry=new T.BufferGeometry();
 geometry.setAttribute('position',new T.Float32BufferAttribute(dem.vertices.flat(),3));
 geometry.setIndex(dem.triangles.flat());geometry.computeVertexNormals();
 const mesh=new T.Mesh(geometry,new T.MeshStandardMaterial({color:'#83966e',roughness:1}));
 mesh.name='LiDAR terrain';mesh.userData={kind:'terrain',src:dem.src};mesh.receiveShadow=true;group.add(mesh);
 for(const base of (site.foundations ?? [site.foundation]).filter(p=>p?.perimeter?.length>=3)){
  const points=[],faces=[], perimeter=foundationStations(dem,base.perimeter,terrainHeight);
  perimeter.forEach(([e,n,y],i)=>{
   const j=(i+1)%perimeter.length;
   points.push(e,n,y,e,n,base.top_ft);
   faces.push(2*i,2*j,2*i+1,2*j,2*j+1,2*i+1);
  });
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(points,3));
  g.setIndex(faces);g.computeVertexNormals();
  const stem=new T.Mesh(g,new T.MeshStandardMaterial({color:'#9b9487',roughness:.92,side:T.DoubleSide}));
  stem.name='Terrain-contact foundation preview';stem.userData={kind:'foundation',src:base.src,building:base.building};
  stem.castShadow=true;stem.receiveShadow=true;group.add(stem);
 }
 const path=[];
 for(let i=0;i<site.lot.length;i++){
  const [x,y]=site.lot[i],[u,v]=site.lot[(i+1)%site.lot.length];
  const n=Math.max(1,Math.ceil(Math.hypot(u-x,v-y)/.5));
  for(let j=0;j<n;j++){
   const e=x+(u-x)*j/n,north=y+(v-y)*j/n,z=terrainHeight(dem,e,north);
   if(z===null)throw Error('Parcel falls outside the LiDAR crop');
   path.push(new T.Vector3(e,north,z+.10));
  }
 }
 const line=new T.LineLoop(new T.BufferGeometry().setFromPoints(path),new T.LineBasicMaterial({color:'#fff5ba'}));
 line.name='Mapped property line';line.userData={kind:'parcel-boundary',src:site.lot_src};line.visible=false;group.add(line);
 return line;
}
