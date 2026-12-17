import * as T from 'three';
import {indexCatalog} from './cabinet-catalog.js';
import boxes from './data/cabinet-catalog.data.js';
import hardware from './data/cabinet-hardware.data.js';
import {FT,IN} from './island-profile.js';
import {compileIsland,materials} from './island-sculpt.js';
export const islandCatalog=indexCatalog(boxes,hardware);
const cache=new Map();
function mat(color){if(!cache.has(color))cache.set(color,new T.MeshStandardMaterial({color,roughness:.62}));return cache.get(color);}
const ft=x=>x/FT;
export function buildSculptedIsland(o, compiled=compileIsland(o.sculpt,islandCatalog)){
 const {ring,spec,under,panels,cabinets}=compiled,g=new T.Group();g.name=o.label;g.rotation.y=spec.yaw+(o.turn??0)*Math.PI/2;
 g.userData={objectId:o.id,src:'Sculpt island · planning concept',sculptedIsland:true};
 function mesh(name,geo,m){const n=new T.Mesh(geo,m);n.name=name;n.castShadow=true;n.receiveShadow=true;g.add(n);return n;}
 const stone=mat(materials[spec.material]),cab=mat(o.color??'#a8977d'),dark=mat('#4c4135');
 const outline=new T.Shape();ring.forEach(([x,z],i)=>outline[i?'lineTo':'moveTo'](ft(x),ft(-z)));outline.closePath();
 const slab=new T.ExtrudeGeometry(outline,{depth:ft(spec.thickness),bevelEnabled:false});slab.rotateX(-Math.PI/2);slab.translate(0,ft(under),0);mesh('Island slab',slab,stone);
 function box(name,[a,b,c,d],y,h,m){const n=mesh(name,new T.BoxGeometry(ft(c-a),ft(h),ft(d-b)),m);n.position.set(ft((a+c)/2),ft(y+h/2),ft((b+d)/2));return n;}
 for(const p of panels)box(`${p.name} waterfall · butt joint preview`,p.rect,0,p.height,stone);
 for(const c of cabinets){
  const [a,b,x,z]=c.rect,front=spec.side==='posZ'?b:z,sign=spec.side==='posZ'?1:-1;
  const body=[a,sign>0?b+18:b,x,sign<0?z-18:z];
  box(`Stock cabinet ${c.sku}`,body,c.legHeight,c.h*IN,cab).userData.catalog={sku:c.sku,url:c.url};
  box('Recessed plinth',[a+6,b+45,x-6,z-45],0,c.legHeight,dark);
  const doors=c.w>=30?2:1;
  for(let i=0;i<doors;i++)box('Door face',[a+i*(x-a)/doors+2,front+(sign<0?-18:0),a+(i+1)*(x-a)/doors-2,front+(sign>0?18:0)],c.legHeight+2,c.h*IN-4,cab);
  const top=c.legHeight+c.h*IN;if(under-top>1)box('Custom countertop riser',c.rect,top,under-top,dark);
 }
 return g;
}
export function disposeIsland(g){g?.traverse(n=>n.geometry?.dispose());g?.removeFromParent();}
