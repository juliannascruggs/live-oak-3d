import * as T from 'three';
import {roomKey} from './design-surfaces.js';
import {shopProduct} from './shop-catalog.js';

export const SHOP_API='http://127.0.0.1:8767';
export const grainURL=p=>`${SHOP_API}/grain?id=${encodeURIComponent(p.id)}`;
export function polygonArea(poly){const [x,z]=poly[0];return Math.abs(poly.reduce((s,[a,b],i)=>{const [c,d]=poly[(i+1)%poly.length];return s+(a-x)*(d-z)-(c-x)*(b-z);},0))/2;}
export function floorEstimate(product,rooms,waste=.1){
 const area=rooms.reduce((s,r)=>s+polygonArea(r.poly),0), orderArea=area*(1+waste);
 const boxes=Math.ceil(orderArea/product.coverage-1e-10);
 return {area,waste,orderArea,boxes,coverage:product.coverage,casePrice:product.casePrice,cost:boxes*Math.round(product.casePrice*100)/100};
}
export function shopLines(design,rooms){
 const floors=new Map();
 for(const room of rooms){const p=shopProduct(design.scoped[`floors/${roomKey(room)}`]?.shopId);if(p?.kind!=='floor')continue;
  const list=floors.get(p)||[];list.push(room);floors.set(p,list);}
 return [...[...floors].map(([p,rooms])=>({id:p.id,product:p,rooms:rooms.map(r=>r.name),...floorEstimate(p,rooms)})),
  ...design.objects.flatMap(o=>{const p=shopProduct(o.shopId);return p?.kind==='range'?[{id:o.id,product:p,quantity:1,cost:p.price}]:[];})];
}
// Texture repeat: four plank widths by one maximum plank length. The stagger
// is in plank units, so the map still exports as an ordinary glTF texture.
export async function plankTexture(product){
 const res=await fetch(grainURL(product),{signal:AbortSignal.timeout(8000),credentials:'omit'});
 if(!res.ok)throw Error('The product photo is unavailable. No finish was changed.');
 const image=await createImageBitmap(await res.blob());
 const c=document.createElement('canvas');c.width=256;c.height=512;const ctx=c.getContext('2d');
 const crop=product.id.endsWith("003")?[.025,.465,.95,.073]:[.035,.38,.93,.16];const [x,y,w,h]=crop.map((n,i)=>n*(i%2?image.height:image.width));
 for(let i=0;i<4;i++){
  const shift=[0,167,345,83][i];ctx.save();ctx.translate(i*64,0);
  if(i%2){ctx.translate(64,0);ctx.scale(-1,1);}
  // The source sample is horizontal; orient the grain along world Z.
  for(const start of [shift,shift-512]){
   ctx.save();ctx.translate(64,start);ctx.rotate(Math.PI/2);ctx.drawImage(image,x,y,w,h,0,0,512,64);ctx.restore();
   ctx.fillStyle='#30201444';ctx.fillRect(0,start,64,1);}
  ctx.fillStyle='#30201448';ctx.fillRect(0,0,1,512);ctx.restore();
 }
 image.close();return c;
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
 const w=o.w/12,d=o.d/12,h=o.h/12,n=shopProduct(o.shopId)?.burners??6;
 const material=(color,metalness=0)=>new T.MeshStandardMaterial({color,metalness,roughness:.43});
 const steel=material(0xb8babb,.62),black=material(0x232526),glass=material(0x142024,.22),red=material(0x9b211b);
 box(group,'Stainless shell',w,h-.14,d-.12,0,(h-.14)/2,-.06,steel);
 box(group,'Control fascia',w,.31,.06,0,h-.31,d/2-.13,steel);
 box(group,'Oven door',w*.92,h*.51,.075,0,h*.40,d/2-.15,black);
 box(group,'Oven window',w*.68,h*.34,.015,0,h*.40,d/2-.104,glass);
 box(group,'Oven handle',w*.81,.075,.19,0,h*.70,d/2-.095,steel);
 box(group,'Cooktop',w,.07,d-.15,0,h-.1,-.075,black);
 for(let i=0;i<(n===4?5:6);i++){
  const knob=new T.Mesh(new T.CylinderGeometry(.068,.068,.095,20),red);knob.name='Wolf red control knob';knob.rotation.x=Math.PI/2;knob.position.set(w*(i/((n===4?5:6)-1)-.5)*.82,h-.31,d/2-.0475);group.add(knob);
 }
 for(const x of [-1,0,1])for(const z of [-1,1]){
  box(group,'Cast-iron grate',w*.27,.075,d*.31,x*w*.31,h-.0375,z*d*.22,black);
  if(x===0&&n===4)box(group,'Center cooking surface',w*.23,.022,d*.29,x,h-.011,z*d*.22,steel);
 }
}
