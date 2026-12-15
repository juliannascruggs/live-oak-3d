// Live Oak finish approximations. Photo IDs refer to pipeline/photo_index.json.
// Procedural swatches only: no photo pixels, displacement, or extra meshes.
import * as T from 'three';

export function finishMap(name,w,h,draw,surface={}){
 if(typeof document==='undefined')return new T.MeshStandardMaterial({name,roughness:.76,...surface});
 const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
 const ctx=canvas.getContext('2d');draw(ctx);
 const map=new T.CanvasTexture(canvas);map.colorSpace=T.SRGBColorSpace;
 map.wrapS=map.wrapT=T.RepeatWrapping;map.anisotropy=8;
 return new T.MeshStandardMaterial({name,map,roughness:.76,...surface});
}
export const paint=(name,color,opts={})=>new T.MeshStandardMaterial({name,color,roughness:.64,...opts});
function noise(seed){return ()=>((seed=Math.imul(1664525,seed)+1013904223|0)>>>0)/4294967296;}
export function mottle(ctx,w,h,base,seed=81){
 const image=ctx.createImageData(w,h),p=image.data,rand=noise(seed),t=2*Math.PI;
 for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i+=4){
  const u=t*x/w,v=t*y/h;
  const d=4*Math.sin(u-v)+4*Math.sin(3*u+2*v)+2*Math.cos(4*u-7*v)+5*(rand()-.5);
  for(let c=0;c<3;c++)p[i+c]=base[c]+d;
  p[i+3]=255;
 }
 ctx.putImageData(image,0,0);
}
// White relief tile (P10/P21/P26) and gray veining (P10/P17/P26).
export const backsplash=()=>finishMap('Diamond ceramic tile',128,128,c=>{
 c.fillStyle='#dedbd1';c.fillRect(0,0,128,128);
 for(const [x,y] of [[0,0],[128,0],[0,128],[128,128],[64,64]]){
  c.save();c.translate(x,y);c.rotate(Math.PI/4);
  c.beginPath();c.moveTo(0,-45);
  for(let i=0;i<4;i++){
   c.bezierCurveTo(11,-29,27,-53,34,-35);c.bezierCurveTo(54,-26,29,-11,45,0);
   c.rotate(Math.PI/2);
  }
  c.closePath();c.fillStyle='#efede5';c.fill();c.lineWidth=2;c.strokeStyle='#c7c3b9';c.stroke();c.restore();
 }
});
export const stoneVein=(name,softer=false)=>finishMap(name,512,512,c=>{
 mottle(c,512,512,[235,232,224]);
 const rand=noise(890);
 for(let i=0;i<210;i++){
  const x=rand()*512,y=rand()*512,r=6+rand()*45;
  const g=c.createRadialGradient(x,y,0,x,y,r);
  g.addColorStop(0,`rgba(116,110,101,${.03+rand()*.18})`);g.addColorStop(1,'rgba(116,110,101,0)');
  c.fillStyle=g;c.fillRect(x-r,y-r,r*2,r*2);
 }
 for(const [i,start] of [-90,0,138,330,460,512,650].entries()){
  const trace=()=>{c.beginPath();for(let y=-4;y<=516;y+=4){
   const x=start+y*.51+36*Math.sin(y*.017+i)+8*Math.sin(y*.075+i)+2*Math.sin(y*.243+i);
   if(y===-4)c.moveTo(x,y);else c.lineTo(x,y);
  }};
  trace();c.lineWidth=9;c.strokeStyle='#8f887c24';c.stroke();
  trace();c.lineWidth=i%2?2.5:4;c.strokeStyle=softer?'#77756a3c':'#82796c70';c.stroke();
 }
},{roughness:.38});

// Continuous floor boards observed from kitchen/living and primary bedroom.
// On the upper slab, paint the observed room's existing footprint into the
// material atlas. Non-primary rooms keep the original default finish swatch.
export function floorAtlas(outline,room,defaultSwatch){
 const xs=outline.map(p=>p[0]),zs=outline.map(p=>p[1]);
 const minX=Math.floor(Math.min(...xs)), minZ=Math.floor(Math.min(...zs));
 const spanX=Math.ceil(Math.max(...xs))-minX,spanZ=Math.ceil(Math.max(...zs))-minZ;
 const scale=32,w=spanX*scale,h=spanZ*scale;
 const mat=finishMap(`${room?'Upper':'Ground'} floor · photo finishes`,w,h,c=>{
  if(room){
   const tile=document.createElement('canvas');tile.width=19;tile.height=128;
   const t=tile.getContext('2d');t.translate(0,128);t.scale(1,-1);t.drawImage(defaultSwatch,0,0,19,128);
   c.fillStyle=c.createPattern(tile,'repeat');c.fillRect(0,0,w,h);
   c.beginPath();room.forEach(([x,z],i)=>c[i?'lineTo':'moveTo']((x-minX)*scale,h-(z-minZ)*scale));c.closePath();c.clip();
  }
  const block=document.createElement('canvas');block.width=block.height=256;
  mottle(block.getContext('2d'),256,256,room?[126,96,75]:[138,116,96]);
  c.fillStyle=c.createPattern(block,'repeat');c.fillRect(0,0,w,h);
  if(!room)return; // P10/P17: no strongly visible plank joints downstairs.
  const rand=noise(349);
  for(let x=0;x<w;x+=19){
   let y=-Math.floor(rand()*130);
   while(y<h){const l=90+Math.floor(rand()*120);
    c.fillStyle=rand()>.48?`rgba(57,37,26,${rand()*.20})`:`rgba(217,186,144,${rand()*.21})`;
    c.fillRect(x,y,19,l);c.fillStyle='#36251b0d';c.fillRect(x,y,1,l);c.fillRect(x,y,19,1);y+=l;
   }
  }
 },{roughness:.62});
 return {mat,uv:mesh=>{
  const pos=mesh.geometry.attributes.position, uv=mesh.geometry.attributes.uv;
  for(let i=0;i<pos.count;i++)uv.setXY(i,(pos.getX(i)-minX)/spanX,(pos.getZ(i)-minZ)/spanZ);
  uv.needsUpdate=true;
 }};
}
