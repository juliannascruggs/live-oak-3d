// Shared between the room finish, product card, and estimate. Non-straight wood
// previews use equal cut lengths; variable-length cartons are not parquet kits.
export const floorPatternOptions=p=>p?.tile?['grid','staggered']:['staggered','straight','herringbone','chevron'];
export const floorPattern=(p,pattern)=>floorPatternOptions(p).includes(pattern)?pattern:floorPatternOptions(p)[0];
export const floorWaste=pattern=>['herringbone','chevron'].includes(pattern)?.15:.10;
export function floorRepeat(p,pattern){
 const kind=floorPattern(p,pattern), cut=4*p.w;
 if(kind==='herringbone')return {kind,w:2*cut,l:2*cut,cut};
 if(kind==='chevron')return {kind,w:Math.SQRT2*cut,l:p.w*Math.SQRT2,cut};
 return {kind,w:(p.w+(p.grout??0))*(kind==='staggered'?4:1),l:p.l+(p.grout??0)};
}

export function drawFloorPattern(image,p,pattern){
 const {kind,w,l}=floorRepeat(p,pattern), c=document.createElement('canvas');
 c.width=512;c.height=512;
 const ctx=c.getContext('2d');
 const crop=p.grainCrop??(p.id.endsWith('003')?[.025,.465,.95,.073]:[.035,.38,.93,.16]);
 const src=crop.map((n,i)=>n*(i%2?image.height:image.width));
 const face=document.createElement('canvas');face.width=512;face.height=128;
 const f=face.getContext('2d');f.drawImage(image,...src,0,0,512,128);
 const bx=512/w,bz=512/l;
 ctx.scale(bx,bz);
 function plank(x,z,len,width,rotate=false,flip=false){
  ctx.save();ctx.translate(x,z);
  if(rotate){ctx.translate(width,0);ctx.rotate(Math.PI/2);}
  if(flip){ctx.translate(len,0);ctx.scale(-1,1);}
  ctx.drawImage(face,0,0,len,width);
  ctx.fillStyle=p.tile?'#c4c1bb':'#33241466';
  const seam=p.tile?1/8:1/32;
  ctx.fillRect(0,0,len,seam);ctx.fillRect(0,0,seam,width);
  ctx.restore();
 }
 if(kind==='herringbone'){
  for(let i=-8;i<8;i++)for(let j=-2;j<=2;j++){
   const a=i*p.w,b=j*w;
   plank(a+b,a,4*p.w,p.w,false,Boolean(i&1));
   plank(a+b,a+p.w,4*p.w,p.w,true,Boolean(i&1));
  }
 }else if(kind==='chevron'){
  for(const side of [0,1])for(let j=-5;j<=5;j++){
   const half=w/2, start=j*l+(side?half:0);
   ctx.save();ctx.translate(side*half,start);ctx.transform(1,side?-1:1,0,1,0,0);
   plank(0,0,half,l);ctx.restore();
  }
 }else{
  const pitch=p.w+(p.grout??0);
  for(let i=0;i<Math.round(w/pitch);i++){
   const shift=kind==='staggered'?l*(p.tile?(i%2)/3:[0,.326,.674,.162][i]):0;
   for(const z of [shift-l,shift])plank(i*pitch,z,l,pitch,true,Boolean(i&1));
  }
 }
 return c;
}
