// Original geometry; never embed vendor meshes. All coordinates are in feet.
export function makeFront(T, slot, product, style, materials) {
  const g = new T.Group(), {front, glass = front} = materials;
  const w = (product?.actualWidthIn ?? slot.w - .125)/12;
  const h = (product?.actualHeightIn ?? slot.h - .125)/12;
  const t = (product?.thicknessIn ?? .75)/12;
  g.name = 'Parametric front';
  g.userData = {sku:product?.sku ?? null, documentedDimensions:!!(product?.actualWidthIn && product?.actualHeightIn && product?.thicknessIn)};
  const box = (W,H,D,x,y,z,mat=front) => {
    const o=new T.Mesh(new T.BoxGeometry(W,H,D),mat); o.position.set(x,y,z); o.castShadow=o.receiveShadow=true; g.add(o);
  };
  if (['shaker','skinny_shaker','beaded','framed_glass'].includes(style)) {
    const r=Math.min(w/4,h/4,(style==='shaker'?2.25:style==='framed_glass'?1.25:.875)/12);
    for (const sign of [-1,1]) {
      box(w,r,t,0,sign*(h-r)/2,t/2);
      box(r,h-2*r,t,sign*(w-r)/2,0,t/2);
    }
    const glassPanel=style==='framed_glass';
    box(w-2*r,h-2*r,t*(glassPanel?.28:.68),0,0,t*.43,glassPanel?glass:front);
  } else if (style==='fluted') {
    box(w,h,t*.7,0,0,t*.35);
    const count=Math.max(1,Math.round(w*24)), step=w/count;
    for(let i=0;i<count;i++) box(step*.74,h,t*.3,(i+.5)*step-w/2,0,t*.85);
  } else if(style==='integrated_pull') {
    const lip=Math.min(h/5,1/12);
    box(w,h-lip,t,0,-lip/2,t/2);
    box(w,lip,t*.4,0,(h-lip)/2,t*.2);
  } else box(w,h,t,0,0,t/2);
  return g;
}
