import * as T from 'three';
import {roomKey} from './design-surfaces.js';
import {shopProduct} from './shop-catalog.js';
import {drawFloorPattern,floorWaste} from './floor-pattern.js';

const LOCAL_SHOP_API='http://127.0.0.1:8767';
const PUBLIC_SHOP_API='https://api.designease.org/house3d-api/shop';
export const SHOP_API=['localhost','127.0.0.1'].includes(globalThis.location?.hostname)?LOCAL_SHOP_API:PUBLIC_SHOP_API;
export const legacyGrainURL=(p,pattern)=>`${LOCAL_SHOP_API}/grain?id=${encodeURIComponent(p.id)}${pattern?`&pattern=${pattern}`:''}`;
export const grainURL=(p,pattern)=>`${SHOP_API}/grain?id=${encodeURIComponent(p.id)}${pattern?`&pattern=${pattern}`:""}`;
export function polygonArea(poly){const [x,z]=poly[0];return Math.abs(poly.reduce((s,[a,b],i)=>{const [c,d]=poly[(i+1)%poly.length];return s+(a-x)*(d-z)-(c-x)*(b-z);},0))/2;}
export function floorEstimate(product,rooms,pattern){
 const waste=typeof pattern==='number'?pattern:floorWaste(pattern);
 const area=rooms.reduce((s,r)=>s+polygonArea(r.poly),0), orderArea=area*(1+waste);
 const boxes=Math.max(area>0?(product.minCases??0):0,Math.ceil(orderArea/product.coverage-1e-10));
 return {area,waste,orderArea,boxes,coverage:product.coverage,casePrice:product.casePrice,cost:boxes*Math.round(product.casePrice*100)/100};
}
export function shopLines(design,rooms){
 const floors=new Map();
 for(const room of rooms){const p=shopProduct(design.scoped[`floors/${roomKey(room)}`]?.shopId);if(p?.kind!=='floor')continue;
  const key=p.id+":"+floorWaste(design.scoped[`floors/${roomKey(room)}`].pattern);
  const row=floors.get(key)??{p,rooms:[],pattern:design.scoped[`floors/${roomKey(room)}`].pattern};row.rooms.push(room);floors.set(key,row);}
 return [...[...floors.values()].map(({p,rooms,pattern})=>({id:p.id,product:p,rooms:rooms.map(r=>r.name),...floorEstimate(p,rooms,pattern)})),
  ...design.objects.flatMap(o=>{const p=shopProduct(o.shopId);return p?.kind==='range'?[{id:o.id,product:p,quantity:1,cost:p.price}]:[];})];
}
// Fetch only catalog-approved source images, through the existing Shop service when needed.
export async function plankTexture(product,pattern){
 let image;
 for(const url of (product.tile?[product.grainImage]:[`${PUBLIC_SHOP_API}/grain?id=${encodeURIComponent(product.id)}`,grainURL(product)]).filter(Boolean)){
  try{const res=await fetch(url,{signal:AbortSignal.timeout(5000),credentials:'omit'});
   if(res.ok){image=await createImageBitmap(await res.blob());break;}
  }catch{/* Some image hosts do not permit cross-origin canvas use. */}
 }
 if(!image)throw Error('The product finish image is unavailable. No finish was changed.');
 try{return drawFloorPattern(image,product,pattern);}finally{image.close();}
}
export function rangeSlot(source,p){
 // Only a measured/model-provided run may be resized; never cut an unrelated fixture.
 const run=source?.m.userData.appliance?.run;
 if(!run)return null;
 const [min,max]=run.bounds,half=p.opening/24;
 if(source.x-half-min<.75||max-source.x-half<.75)return null;
 return {left:[min,source.x-half],right:[source.x+half,max],back:run.back,parts:run.parts};
}
export function fitShopRanges(built,objects){
 for(const source of built.appliances){
  const run=source.m.userData.appliance.run;if(!run)continue;
  const cabinet=built.cabinets.get(`${source.level}:${run.id}`);if(!cabinet)continue;
  const item=objects.find(o=>o.replaces===source.id&&shopProduct(o.shopId)?.kind==='range');
  const slot=item&&rangeSlot(source,shopProduct(item.shopId));
  for(const {m,size,pos,scale} of cabinet.parts){
   m.visible=true;
   if(!slot)continue;
   const lo=pos.x-size.x*scale.x/2, hi=pos.x+size.x*scale.x/2;
   const spans=[slot.left,slot.right].map(([a,b])=>[Math.max(a,lo),Math.min(b,hi)]).filter(([a,b])=>b-a>1e-6);
   if(!spans.length){m.visible=false;m.userData.shopCut=true;continue;}
   const [a,b]=spans[0];m.position.x=(a+b)/2;m.scale.x=(b-a)/size.x;
  }
  for(const {m} of cabinet.parts)if(m.visible)delete m.userData.shopCut;
 }
}
export function shopRangeMesh(group,o,box){
 // Visual reference: Wolf DF36 catalog and specification links in shop-catalog.js.
 const w=o.w/12,d=o.d/12,h=o.h/12, product=shopProduct(o.shopId),n=product?.burners??6;
 const material=(name,color,metalness,roughness)=>new T.MeshStandardMaterial({name,color,metalness,roughness});
 const steel=material('Brushed stainless',0xc0c4c6,.45,.37), iron=material('Textured cast iron',0x222326,.12,.77),
  enamel=material('Black porcelain enamel',0x202329,.25,.3), glass=material('Smoked oven glass',0x222b31,.36,.2),
  red=material('Deep red enamel',0x751814,.05,.37), chrome=material('Polished steel',0xd4d8d9,.52,.25);
 const front=d/2-.17, grateY=h-.026, trayY=h-.135;
 const block=(name,a,b,c,x,y,z,mat)=>box(group,name,a,b,c,x,y,z,mat);
 const cylinder=(name,r1,r2,height,x,y,z,mat,axis='y')=>{
  const m=new T.Mesh(new T.CylinderGeometry(r1,r2,height,16),mat);m.name=name;m.position.set(x,y,z);
  if(axis==='z')m.rotation.x=Math.PI/2;if(axis==='x')m.rotation.z=Math.PI/2;
  m.castShadow=m.receiveShadow=true;group.add(m);return m;
 };
 block('Recessed toe kick',w*.92,.12,d-.42,0,.15,-.06,iron);
 for(const x of [-.42,.42])for(const z of [-.35,.32])cylinder('Leveling foot',.05,.068,.12,x*w,.06,z*d,iron);
 block('Stainless shell',w,h-.34,d-.17,0,(h-.34)/2+.18,-.085,steel);
 block('Brushed stainless oven door',w-.05,h*.60,.08,0,h*.39,front+.031,steel);
 block('Inset oven window gasket',w*.68,h*.33,.012,0,h*.42,front+.074,iron);
 block('Smoked oven window',w*.646,h*.30,.015,0,h*.42,front+.082,glass);
 block('Oven door lower steel trim',w*.93,.085,.025,0,h*.132,front+.077,steel);
 const railY=h*.659, railZ=d/2-.039;
 for(const side of [-1,1])block('Handle mount',.085,.075,.11,side*w*.38,railY,railZ-.065,steel);
 cylinder('Tubular oven handle',.039,.039,w*.84,0,railY,railZ,chrome,'x');
 block('Control fascia',w,.36,.075,0,h-.326,front+.029,steel);
 const count=n+1+(n===4?1:0);
 for(let i=0;i<count;i++){
  const x=(i/(count-1)-.5)*w*.85, y=h-.335;
  cylinder('Metal knob collar',.085,.085,.026,x,y,front+.077,chrome,'z');
  cylinder('Wolf red control knob',.065,.072,.06,x,y,front+.118,red,'z');
  block('Knob index mark',.008,.036,.003,x,y+.028,front+.149,steel);
 }
 block('Cooktop enamel spill tray',w-.085,.065,d-.21,0,trayY,-.105,enamel);
 block('Stainless rear trim',w,.098,.055,0,h-.076,-d/2+.0275,steel);
 block('Stainless front trim',w,.072,.08,0,h-.095,front-.027,steel);
 for(const x of [-1,1])block('Stainless cooktop edge',.033,.064,d-.18,x*(w-.033)/2,h-.092,-.09,steel);
 for(const column of [-1,0,1]){
  const x=column*w*.312, gw=w*.293, gd=d*.78, z=-.125;
  if(column===0&&product?.id.includes('50G')){
   block('Infrared griddle plate',gw,.049,gd,x,grateY,z,steel);
   block('Griddle grease channel',gw-.05,.012,.07,x,grateY+.022,z+gd*.36,iron);continue;
  }
  for(const s of [-1,1])block('Continuous grate side rail',.048,.052,gd,x+s*(gw-.048)/2,grateY,z,iron);
  for(const k of [-1,0,1])block('Continuous grate cross rail',gw,.052,.049,x,grateY,z+k*(gd-.049)/2,iron);
  if(column===0&&n===4){
   for(let j=-4;j<=4;j++)block('Charbroiler grate rib',.037,.046,gd,x+j*gw/10,grateY,z,iron);
   continue;
  }
  for(const row of [-1,1]){
   const zz=z+row*gd*.245, cap=row<0?.12:.144;
   cylinder('Sealed burner base',cap+.026,cap+.043,.032,x,trayY+.048,zz,chrome);
   cylinder('Sealed burner cap',cap,cap+.01,.037,x,trayY+.079,zz,iron);
   for(const s of [-1,1]){
    block('Grate pot support',gw*.23,.049,.042,x+s*gw*.365,grateY,zz,iron);
    block('Grate pot support',.047,.049,gd*.12,x,grateY,zz+s*gd*.18,iron);
   }
  }
 }
}
