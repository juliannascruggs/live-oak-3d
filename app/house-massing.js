import * as T from 'three';
import {terrainHeight} from './site-terrain.js';

export function buildableOverlay(cells,dem){
 const layer=new T.Group();layer.name='Illustrative buildable area';
 const counts=new Map(),pts=[];
 for(const ring of cells)for(let i=0;i<ring.length;i++){
  const a=ring[i],b=ring[(i+1)%ring.length];const key=[a,b].map(p=>p.map(v=>v.toFixed(4)).join(',')).sort().join(';');
  counts.set(key,counts.has(key)?null:[a,b]);
 }
 for(const edge of counts.values())if(edge){
  const [a,b]=edge,steps=Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/.5);
  for(let i=0;i<steps;i++)for(const t of [i/steps,(i+1)/steps]){
   const x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t,z=terrainHeight(dem,x,y);
   pts.push(x,y,(z??0)+.17);
  }
 }
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pts,3));
 layer.add(new T.LineSegments(g,new T.LineDashedMaterial({color:'#ffeb98',dashSize:1.5,gapSize:.6})).computeLineDistances());return layer;
}
export function houseMassing(h){
 const group=new T.Group();group.name=h.name;
 const {u,n,sx,sy,base}=h;
 group.position.set(...h.origin,base);group.rotation.z=Math.atan2(u[1],u[0]);
 const mat=(color,extra={})=>new T.MeshStandardMaterial({color,roughness:.86,...extra});
 const wall=mat(h.kind==='court'?'#d1bb92':h.kind==='stack'?'#eee2c9':'#f4ecdc'),wood=mat('#94603e'),trim=mat('#243a3c'),glass=mat('#42646b',{metalness:.16,roughness:.27}),roof=mat(h.kind==='court'?'#754b38':'#35484a',{side:T.DoubleSide}),stone=mat('#948a74',{side:T.DoubleSide});
 const box=(a,b,z,w,d,k,m)=>{const mesh=new T.Mesh(new T.BoxGeometry(w*sx,d*sy,k),m);mesh.position.set((a+w/2)*sx,(b+d/2)*sy,z+k/2);group.add(mesh);return mesh;};
 const solidRoof=(a,b,w,d,z,rise,axis)=>{
  const poly=new T.Shape();const span=(axis==='y'?w*sx:d*sy);poly.moveTo(0,0);poly.lineTo(span,0);poly.lineTo(span/2,rise);poly.closePath();
  const mesh=new T.Mesh(new T.ExtrudeGeometry(poly,{depth:(axis==='y'?d*sy:w*sx),bevelEnabled:false}),roof);
  if(axis==='y'){mesh.rotation.x=Math.PI/2;mesh.position.set(a*sx,(b+d)*sy,z);}else{mesh.rotation.set(Math.PI/2,0,Math.PI/2,'ZYX');mesh.position.set(a*sx,b*sy,z);}
  group.add(mesh);
 };
 for(const [a,b,w,d,z,high] of h.levels){
  box(a,b,z,w,d,high,z&&h.kind==='stack'?wood:wall);
  if(h.kind==='stack')box(a,b,z+high,w,d,.5,roof);
  else solidRoof(a,b,w,d,z+high,h.kind==='porch'?5:3.7,w>d?'x':'y');
  for(const f of [.22,.5,.78]){
   for(const y of [b-.15,b+d-.12]){
    box(a+w*f-w*.09,y,z+2.35,w*.18,.27,5.35,trim);box(a+w*f-w*.08,y-.02,z+2.55,w*.16,.31,4.95,glass);
   }
  }
  for(const f of [.26,.72])for(const x of [a-.15,a+w-.12]){
   box(x,b+d*f-d*.095,z+2.55,.28,d*.19,4.8,trim);box(x-.02,b+d*f-d*.084,z+2.75,.32,d*.168,4.4,glass);
  }
 }
 if(h.kind==='porch'){
  box(0,0,0,32,9,.45,wood);box(0,0,8,32,9,.4,roof);
  for(const x of [.3,10,20.8,31])box(x,.3,.45,.65,.65,7.6,wood);
 }
 const front=h.kind==='porch'?9:0;
 box(h.w/2-1.65,front-.22,0,3.3,.32,7,wood);
 const verts=[],faces=[];
 for(const [x,y,z] of h.grade){const dx=x-h.origin[0],dy=y-h.origin[1],a=dx*u[0]+dy*u[1],b=dx*n[0]+dy*n[1];verts.push(a,b,z-base-.01,a,b,0);}
 for(let i=0;i<h.grade.length;i++){const a=i*2,b=((i+1)%h.grade.length)*2;faces.push(a,b,a+1,b,b+1,a+1);}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(verts,3));g.setIndex(faces);g.computeVertexNormals();const stem=new T.Mesh(g,stone);stem.name='Terrain-contact foundation';group.add(stem);
 return group;
}
