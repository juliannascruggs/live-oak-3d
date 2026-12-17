import * as T from 'three';
import {terrainHeight} from './site-terrain.js';
export {houseMassing} from './house-architecture.js';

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
