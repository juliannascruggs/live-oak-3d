import * as T from 'three';
import {finish,conceptGrasses} from './concept-look.js';
import {terrainHeight} from './site-terrain.js';

// Dimensions below are local feet, Z up, street at negative Y.
export function houseMassing(h,dem){
 const g=new T.Group();g.name=h.name;
 g.position.set(...h.origin,h.base);g.rotation.z=Math.atan2(h.u[1],h.u[0]);
 const W=h.w*h.sx,D=h.d*h.sy;
 const mat=(color,extra={},kind)=>{const m=new T.MeshStandardMaterial({color,roughness:.86,...extra});return kind?finish(m,kind):m;};
 const stone=mat('#c6b198',{},'limestone'),joint=mat('#ae9d86'),stucco=mat('#e6ddcc',{},'stucco'),wood=mat('#956448',{},'wood'),batten=mat('#79533a');
 const metal=mat('#353a3a',{},'roof'),seam=mat('#4a5051',{},'roof'),trim=mat('#262928');
 const glass=mat('#435862',{},'glass'),glass2=mat('#34474d',{},'glass');
 const paving=mat('#ac9e87',{},'paving'),gravel=mat('#9b8e79',{},'paving');
 const plants=[];
 function mesh(geo,m,role){const o=new T.Mesh(geo,m);if(role)o.userData.role=role;o.castShadow=true;o.receiveShadow=true;g.add(o);return o;}
 function box(x,y,z,w,d,k,m,role){if(Math.min(w,d,k)<=.002)return;const o=mesh(new T.BoxGeometry(w,d,k),m,role);o.position.set(x+w/2,y+d/2,z+k/2);return o;}
 function skin(verts,m,role){const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(verts.flat(),3));geo.setIndex([0,1,2,...(verts.length===4?[0,2,3]:[])]);geo.computeVertexNormals();return mesh(geo,m,role);}
 // Planes are double-sided so a sloping panel and its soffit shade correctly.
 const sheet=finish(metal.clone(),'roof');sheet.side=T.DoubleSide;
 const doubled=new Map();
 const infill=(vertices,m)=>{if(!doubled.has(m)){const copy=m.clone();copy.side=T.DoubleSide;copy.onBeforeCompile=m.onBeforeCompile;copy.customProgramCacheKey=m.customProgramCacheKey;doubled.set(m,copy);}return skin(vertices,doubled.get(m));};
 function panel(x0,y0,x1,y1,zAt,axis){
  const points=[[x0,y0],[x1,y0],[x1,y1],[x0,y1]], top=points.map(([x,y])=>[x,y,zAt(x,y)]);
  const o=skin(top,sheet,'roof');o.userData.overhang=.85;o.userData.eave=Math.min(...top.map(p=>p[2]))-.24;
  skin(top.map(([x,y,z])=>[x,y,z-.20]).reverse(),sheet);
  for(let i=0;i<4;i++){const a=top[i],b=top[(i+1)%4];skin([a,b,[b[0],b[1],b[2]-.21],[a[0],a[1],a[2]-.21]],sheet);}
  if(axis==='flat')return;
  const alongX=axis==='x',a=alongX?y0:x0,b=alongX?y1:x1;
  for(let s=a+.4;s<b-.17;s+=1.45){
   const [p,q]=alongX?[[x0,s],[x1,s]]:[[s,y0],[s,y1]];
   skin([p,q,[q[0]+(alongX?0:.045),q[1]+(alongX?.045:0)],[p[0]+(alongX?0:.045),p[1]+(alongX?.045:0)]].map(([x,y])=>[x,y,zAt(x,y)+.062]),seam);
  }
 }
 function wall(x,y,length,z,height,dir,m,openings=[]){
  const [dx,dy]=dir==='front'?[1,0]:dir==='back'?[-1,0]:dir==='right'?[0,1]:[0,-1];
  const nx=dy,ny=-dx;
  const prism=(a,b,w,k,offset,depth,material,role)=>{
   const p=[x+dx*(a+w/2)+nx*offset,y+dy*(a+w/2)+ny*offset];
   return box(p[0]-(dx?w:depth)/2,p[1]-(dx?depth:w)/2,z+b,dx?w:depth,dx?depth:w,k,material,role);
  };
  const bays=openings.map(([u,f,sill,high,kind])=>{
   const privacy=kind==='window'&&h.response?.privacy===dir&&!(h.kind==='court'&&m===stucco);
   if(privacy){sill=Math.max(sill,5.75);high=Math.min(high,2.15);}
   return {a:length*(u-f/2),w:length*f,sill,high,kind,privacy};
  }).sort((a,b)=>a.a-b.a);
  function cladding(a,b,w,k){
   if(w<=.01||k<=.01)return;
   prism(a,b,w,k,-.17,.34,m);
   if(m===wood||m===stucco&&h.kind==='porch'){
    for(let t=Math.ceil((a+.12)/.82)*.82;t<a+w-.1;t+=.82)prism(t,b,.07,k,.018,.04,m===wood?batten:stone);
   }else if(m===stone){
    for(let row=Math.ceil((b+.03)/.83);row*.83<b+k-.03;row++){
     const v=row*.83;prism(a,v,w,.033,.008,.024,joint);
     for(let t=Math.ceil((a+.10-(row%2)*.91)/2.2)*2.2+(row%2)*.91;t<a+w-.1;t+=2.2)prism(t,v,.035,Math.min(.83,b+k-v),.008,.027,joint);
    }
   }
  }
  let head=0;
  for(const {a,w,sill,high,kind,privacy} of bays){
   cladding(head,0,a-head,height);cladding(a,0,w,sill);cladding(a,sill+high,w,height-sill-high);head=a+w;
   if(kind==='passage')continue;
   const door=kind==='door',frame=.11, leaf=door?wood:glass;
   const plate=prism(a,sill,w,high,-.29,.08,leaf,door?'street-entry':privacy?'privacy-window':'window');if(door)plate.userData.facing=dir;
   if(!door)prism(a+w*.58,sill,w*.42,high,-.235,.024,glass2);
   for(const u of [a,a+w-frame])prism(u,sill,frame,high,-.083,.27,trim);
   for(const v of [sill,sill+high-frame])prism(a,v,w,frame,-.083,.27,trim);
   if(!door){if(w>3.1)for(const f of w>6?[.33,.66]:[.58])prism(a+w*f,sill,.08,high,-.10,.17,trim);
    if(high>6)prism(a,sill+high-1.45,w,.08,-.10,.17,trim);
    prism(a-.09,sill-.08,w+.18,.085,.04,.28,m===stone?paving:trim);
    if(h.response?.shade===dir){
     prism(a,sill+high,w,.14,.29,.58,wood,'solar-screen');
     for(let i=0;i<Math.ceil(w/.85);i++)prism(a+w*(i+.5)/Math.ceil(w/.85),sill,.11,high,.29,.54,wood,'solar-screen');
    }
   }else{
    prism(a+w*.72,sill+.16,w*.18,high-.33,-.23,.048,glass2);
    prism(a+w*.56,sill+3.12,.07,.7,-.195,.06,trim);
   }
  }
  cladding(head,0,length-head,height);
 }
 const win=(u,w,s=2.3,k=4.8)=>[u,w,s,k,'window'];
 const door=(u,w)=>[u,w,.14,7.45,'door'];
 const wide=u=>win(u,.31,.32,7.35);
 function volume(x,y,w,d,z,m,F,R,B,L){
  wall(x,y,w,z,10,'front',m,F);wall(x+w,y,d,z,10,'right',m,R);
  wall(x+w,y+d,w,z,10,'back',m,B);wall(x,y+d,d,z,10,'left',m,L);
  box(x,y,z,w,d,.16,paving);
 }
 if(h.kind==='kinney-split'){
  const roof=x=>h.wallHeight+.27+h.pitch*(1-Math.abs(x-W/2)/(W/2+.85));
  const parts=[{...h.front,a:h.landing.start,m:stone},{...h.rear,m:wood}];
  const paver=mat('#b9a68d',{},'paving'), lintel=mat('#654831',{},'wood');
  for(const [i,{a,b,floor,grade,m}] of parts.entries()){
   const z=floor-h.base;
   for(const x of [0,W])wall(x,x===W?a:b,b-a,z,h.wallHeight,x===W?'right':'left',m,[win(.30,.25,1.0,6.9),win(.75,.27,1.0,6.9)]);
   if(i===0){
    // Deep entry under the same roof, rather than a canopy tacked onto the face.
    wall(0,0,W,z+.02,h.wallHeight-.02,'front',stone,[win(.24,.29,.45,6.85),[h.door.x/W,3.7/W,0,7.55,'door'],win(.92,.095,.45,6.85)]);
    // Clear porch bay between the projecting side piers.
    // Timber portal pulls the recessed entry forward without closing the porch.
    const left=h.door.x-3.15,right=h.door.x+3.00;
    for(const x of [left,right-.35])box(x,a,z,.35,.65,7.67,wood);
    box(left,a,z+7.67,right-left,.65,.64,wood);
    for(const x of [0,W-.34])box(x,a,z,.34,-a,h.wallHeight,stone);
   }else{
    wall(0,a,W,z,h.wallHeight,'front',wood,[[h.door.x/W,h.width/W,0,7.2,'passage'],win(.25,.26,7.1,1.55),win(.88,.14,7.1,1.55)]);
    wall(W,b,W,z,h.wallHeight,'back',wood,[wide(.25),wide(.73)]);
   }
   // Each footing terminates independently at original terrain.
   for(let j=0;j<grade.length;j++){
    const [p,q]=[grade[j],grade[(j+1)%grade.length]].map(([e,n,t])=>{const s=e-h.origin[0],r=n-h.origin[1];return [s*h.u[0]+r*h.u[1],s*h.n[0]+r*h.n[1],Math.min(t-h.base-.03,z-.13)];});
    infill([p,q,[q[0],q[1],z],[p[0],p[1],z]],stone);
   }
   const end=i?b+.85:b-.04;
   panel(-.85,a-.85,W/2,end,x=>z+roof(x),'x');panel(W/2,a-.85,W+.85,end,x=>z+roof(x),'x');
   for(const y of [a,b])infill([[0,y,z+h.wallHeight],[W,y,z+h.wallHeight],[W/2,y,z+roof(W/2)-.17]],i?wood:lintel);
   box(0,i?a:0,z-.15,W,i?b-a:h.inside.start,.15,paving,'split-floor');
  }
  const walkTop=(x,y,z)=>new T.Vector3(x,y,z-h.base);
  const x=h.door.x-h.width/2;
  for(let i=1;i<h.walkRows.length;i++)for(let j=0;j<2;j++){
   const a=h.walkRows[i-1],b=h.walkRows[i];
   skin([a[j],a[j+1],b[j+1],b[j]].map(p=>walkTop(...p).toArray()),paver,'grade-walk');
  }
  box(x,h.landing.start,h.landing.top-h.base-.76,h.width,-h.landing.start,.76,paver,'entry-landing');
  for(const [flight,role] of [[h.entry,'entry-step'],[h.inside,'interior-step']])for(const step of flight.steps){
   const low=flight.low-h.base-(role==='entry-step'?.65:.15);
   box(x,step.y,low,h.width,step.depth,step.top-h.base-low,paver,role);
  }
  box(x-.32,h.landing.start,-.85,.30,-h.landing.start,1.95,stone,'porch-seat-wall');
  box(x-.39,h.landing.start,1.10,.44,-h.landing.start,.13,lintel);
  return g;
 }
 const verts=[],faces=[];
 for(const [x,y,z] of h.grade){const a=x-h.origin[0],b=y-h.origin[1];const px=a*h.u[0]+b*h.u[1],py=a*h.n[0]+b*h.n[1];verts.push(px,py,z-h.base-.01,px,py,0);}
 for(let i=0;i<h.grade.length;i++){const a=i*2,b=((i+1)%h.grade.length)*2;faces.push(a,b,a+1,b,b+1,a+1);}
 const f=new T.BufferGeometry();f.setAttribute('position',new T.Float32BufferAttribute(verts,3));f.setIndex(faces);f.computeVertexNormals();
 const stem=mesh(f,mat('#96897a',{side:T.DoubleSide}));stem.name='Terrain-contact foundation';
 const ground=(x,y)=>{if(!dem)return null;const z=terrainHeight(dem,h.origin[0]+x*h.u[0]+y*h.n[0],h.origin[1]+x*h.u[1]+y*h.n[1]);return z===null?null:z-h.base;};
 function steps(x,y,w,landing){
  const low=ground(x+w/2,y-2);if(low===null||low>landing-.17)return;
  const count=Math.min(9,Math.ceil((landing-low)/.57));
  for(let i=0;i<count;i++){const yy=y-(count-i)*.89,k=low+(landing-low)*(i+1)/count,base=ground(x+w/2,yy);
   if(base!==null)box(x,yy,Math.min(base-.18,low-.22),w,.89,k-Math.min(base-.18,low-.22),paving);}
 }
 function plant(x,y,r,seed){
  const at=ground(x,y);if(at===null)return;
  for(let i=0;i<4;i++){const angle=i*2.399+seed,a=r*.52*(i%2);const px=x+Math.cos(angle)*a,py=y+Math.sin(angle)*a,z=ground(px,py);if(z!==null)plants.push([px,py,z,r*(.68+i*.15)]);}
 }
 if(h.kind==='stack'){
  volume(0,0,W,D,0,stone,[door(.27,.14),wide(.70)],[win(.22,.22,1.48,5.95),win(.66,.16,4.8,2.55)],[wide(.25),wide(.73)],[win(.25,.17),win(.76,.18)]);
  const x=2*h.sx,y=3*h.sy,w=25*h.sx,d=27*h.sy;
  volume(x,y,w,d,10,wood,[win(.26,.20,2.1,5.55),win(.69,.28,2.1,5.55)],[win(.27,.18,2.1,5.55),win(.71,.14,3.3,4.35)],[win(.22,.18),win(.68,.24)],[win(.29,.22),win(.73,.13)]);
  const z=X=>20.28+(X-(x-.85))/(w+1.7)*1.61;
  panel(x-.85,y-.85,x+w+.85,y+d+.85,z,'x');
  infill([[x,y,20],[x+w,y,20],[x+w,y,z(x+w)-.16],[x,y,z(x)-.16]],wood);
  infill([[x,y+d,20],[x+w,y+d,20],[x+w,y+d,z(x+w)-.16],[x,y+d,z(x)-.16]],wood);
  for(const X of [x,x+w])infill([[X,y,20],[X,y+d,20],[X,y+d,z(X)-.16],[X,y,z(X)-.16]],wood);
  panel(-.85,-.85,W+.85,D+.85,()=>10.23,'flat');
  // A timber screen breaks up afternoon sun on the upper stair landing.
  if(!h.response?.shade){box(x+w*.13,y-.43,12.07,w*.26,.26,.15,wood);
  box(x+w*.13,y-.43,17.75,w*.26,.26,.15,wood);
  for(let i=0;i<9;i++)box(x+w*(.135+i*.029),y-.42,12.15,.12,.26,5.62,wood);}
  box(W*.12,-.85,7.96,W*.30,1.1,.28,metal);steps(W*.15,0,W*.24,.18);
  for(let i=0;i<6;i++)plant(W*(.51+i*.079),-.48,.52+(i%2)*.2,i);
 }else if(h.kind==='court'){
  const bar=18*h.sy,leg=18*h.sx;
  // One L-shaped shell, two roofs; no party wall drawn through the corner.
  wall(0,0,W,0,10,'front',stone,[door(.32,.105),win(.70,.25,3.7,3.6)]);
  wall(W,0,bar,0,10,'right',stone,[win(.33,.27,2.1,5.3),win(.76,.19,3.4,4)]);
  wall(W,bar,W-leg,0,10,'back',stucco,[win(.50,.81,.32,7.65)]);
  wall(leg,bar,D-bar,0,10,'right',stucco,[win(.27,.37,.29,7.55),win(.75,.36,.29,7.55)]);
  wall(leg,D,leg,0,10,'back',stone,[win(.5,.50,2.35,5.1)]);
  wall(0,D,D,0,10,'left',stone,[win(.18,.13),win(.48,.14,4.4,2.65),win(.79,.18)]);
  box(0,0,0,W,bar,.16,paving);box(0,bar,0,leg,D-bar,.16,paving);
  const z=Y=>10.27+3.3*Math.max(0,1-Math.abs((Y-bar*.5)/(bar*.5+.85)));
  panel(-.85,-.85,W+.85,bar*.5,(x,y)=>z(y),'y');panel(-.85,bar*.5,W+.85,bar+.85,(x,y)=>z(y),'y');
  for(const x of [0,W])for(const [a,b] of [[0,bar*.5],[bar*.5,bar]])
   infill([[x,a,10],[x,b,10],[x,b,z(b)-.16],[x,a,z(a)-.16]],stone);
  panel(-.85,bar+.60,leg+.85,D+.85,()=>10.25,'flat');
  box(W*.24,-.85,7.96,W*.16,1.17,.28,metal);steps(W*.25,0,W*.15,.18);
  // A stepped outdoor room, not scenery borrowed from a different parcel.
  for(let j=0;j<5;j++)for(let i=0;i<5;i++){
   const w=(W-leg)*.78/5,d=(D-bar)*.65/5,x=leg+.4+i*w,y=bar+.4+j*d,b=ground(x+w*.5,y+d*.5);
   if(b!==null)box(x,y,Math.min(b-.24,-.32),w-.055,d-.055,.145-Math.min(b-.24,-.32),paving);
  }
  for(let i=0;i<7;i++)plant(leg+(W-leg)*.89,bar+(D-bar)*(.13+i*.105),.65+(i%3)*.2,i);
  // Seat-height limestone edge and timber bench belong to the concept;
  // the planting is schematic, not a claim about existing trees.
  const bx=leg+(W-leg)*.65,by=bar+(D-bar)*.44,bd=Math.min(6,(D-bar)*.28);
  box(bx,by,.145,1.4,bd,1.28,stone);box(bx-.13,by-.06,1.425,1.63,bd+.12,.14,wood);
 }else{
  const p=9*h.sy;
  volume(0,p,W,D-p,0,stucco,[win(.20,.25,1.3,5.4),door(.48,.135),win(.77,.24,1.3,5.4)],[win(.17,.22,1.32,5.76),win(.53,.19,4.45,2.7),win(.84,.11,2.8,4.6)],[wide(.25),win(.71,.24)],[win(.23,.18),win(.58,.17),win(.83,.14)]);
  const roof=X=>10.23+4.68*Math.max(0,1-Math.abs((X-W*.5)/(W*.5+.85)));
  panel(-.85,p-.55,W*.5,D+.85,roof,'x');panel(W*.5,p-.55,W+.85,D+.85,roof,'x');
  for(const y of [p,D]){
   infill([[0,y,10],[W/2,y,10],[W/2,y,roof(W/2)-.17],[0,y,roof(0)-.17]],stucco);
   infill([[W/2,y,10],[W,y,10],[W,y,roof(W)-.17],[W/2,y,roof(W/2)-.17]],stucco);
   for(let x=.72;x<W-.55;x+=.82){const top=roof(x)-.23;if(top>10.1)box(x,y+(y===p?-.045:0),10,.052,.043,top-10,stone);}
  }
  const canopy=(x,y)=>8.29+(y+.85)/(p+.85)*1.12;
  panel(-.85,-.85,W+.85,p,canopy,'y');
  box(0,0,0,W,p,.20,paving);
  for(let i=1;i<p/.42;i++)box(.03,i*.42,.198,W-.06,.025,.012,gravel);
  box(.2,.35,7.81,W-.4,.46,.56,wood);
  for(const x of [.36,W*.31,W*.65,W-.83]){
   box(x,.42,.2,.47,.47,7.68,wood);box(x-.11,.31,.15,.69,.69,.91,stone);
  }
  for(const [a,b] of [[.66,W*.31],[W*.65+.48,W-.65]]){
   box(a,.45,2.95,b-a,.20,.15,wood);
   for(let x=a+.32;x<b;x+=.48)box(x,.49,.31,.065,.067,2.65,trim);
  }
  steps(W*.34,0,W*.28,.20);
  for(let i=0;i<6;i++)plant(W*[.10,.17,.24,.75,.82,.89][i],-.42,.54+(i%2)*.21,i);
 }
 const planting=conceptGrasses(plants);if(planting)g.add(planting);
 return g;
}
