import {proposalPlan} from './proposal-plan.js';
import * as T from 'three';
import {finish,conceptGrasses} from './concept-look.js';
import {terrainHeight} from './site-terrain.js';

// Dimensions below are local feet, Z up, street at negative Y.
export function houseMassing(h,dem){
 const g=new T.Group();g.name=h.name;
 g.position.set(...h.origin,h.base);g.rotation.z=Math.atan2(h.u[1],h.u[0]);
 const W=h.w*h.sx,D=h.d*h.sy;
 const mat=(color,extra={},kind)=>{const m=new T.MeshStandardMaterial({color,roughness:.86,...extra});return kind?finish(m,kind):m;};
 const stone=mat('#d1c1a6',{},'limestone'),joint=mat('#ae9d86'),stucco=mat('#e6ddcc',{},'stucco'),wood=mat('#956448',{},'wood'),batten=mat('#79533a');
 const metal=mat('#353a3a',{},'roof'),seam=mat('#4a5051',{},'roof'),trim=mat('#262928');
 if(h.look){
  const l=h.look,wall=l.palette[0]?.hex,accent=l.palette[1]?.hex,edge=l.palette[2]?.hex;
  const cladding={limestone:['#cabb9e','limestone'],brick:['#aa5f49','brick'],cedar:['#a8754f','wood'],stucco:['#e6ddcc','stucco'],'fiber cement':['#808181','siding']}[l.cladding];
  const recolor=(m,c,k)=>{if(c)m.color.set(c);if(k)finish(m,k);};
  if(cladding){recolor(stone,wall||cladding[0],cladding[1]);recolor(stucco,wall||cladding[0],cladding[1]);recolor(joint,wall||cladding[0]);joint.color.multiplyScalar(.82);}
  else if(wall){stone.color.set(wall);stucco.color.set(wall);}
  const trimStyle={cedar:['#a8754f','wood'],painted:['#e3dbce','stucco'],metal:['#626465','roof']}[l.trim];
  if(trimStyle||accent){recolor(wood,accent||trimStyle[0],trimStyle?.[1]);batten.color.copy(wood.color).multiplyScalar(.8);}
  const roofStyle={metal:['#353a3a','roof'],shingle:['#53524e','shingle'],tile:['#9d5f4b','tile']}[l.roof];
  if(roofStyle){recolor(metal,roofStyle[0],roofStyle[1]);seam.color.copy(metal.color).multiplyScalar(1.16);finish(seam,roofStyle[1]);}
  recolor(trim,{black:'#202426',bronze:'#6d5442',white:'#eeeae0'}[l.frames]||edge);
  if(edge&&l.frames){joint.color.set(edge).lerp(stone.color,.7);batten.color.set(edge).lerp(wood.color,.72);}
 }
 const glass=mat('#435862',{},'glass'),glass2=mat('#34474d',{},'glass');
 const paving=mat('#ac9e87',{},'paving'),gravel=mat('#9b8e79',{},'paving');
 const ground=(x,y)=>{if(!dem)return null;const z=terrainHeight(dem,h.origin[0]+x*h.u[0]+y*h.n[0],h.origin[1]+x*h.u[1]+y*h.n[1]);return z===null?null:z-h.base;};
 const plants=[];
 function mesh(geo,m,role){const o=new T.Mesh(geo,m);if(role)o.userData.role=role;o.castShadow=true;o.receiveShadow=true;g.add(o);return o;}
 function box(x,y,z,w,d,k,m,role){if(Math.min(w,d,k)<=.002)return;const o=mesh(new T.BoxGeometry(w,d,k),m,role);o.position.set(x+w/2,y+d/2,z+k/2);return o;}
 function skin(verts,m,role){const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(verts.flat(),3));geo.setIndex([0,1,2,...(verts.length===4?[0,2,3]:[])]);geo.computeVertexNormals();return mesh(geo,m,role);}
 // Planes are double-sided so a sloping panel and its soffit shade correctly.
 const sheet=finish(metal.clone(),{shingle:'shingle',tile:'tile'}[h.look?.roof]||'roof');sheet.side=T.DoubleSide;
 const doubled=new Map();
 const infill=(vertices,m)=>{if(!doubled.has(m)){const copy=m.clone();copy.side=T.DoubleSide;copy.onBeforeCompile=m.onBeforeCompile;copy.customProgramCacheKey=m.customProgramCacheKey;doubled.set(m,copy);}return skin(vertices,doubled.get(m));};
 function panel(x0,y0,x1,y1,zAt,axis,gesture){
  const points=[[x0,y0],[x1,y0],[x1,y1],[x0,y1]], top=points.map(([x,y])=>[x,y,zAt(x,y)]);
  const o=skin(top,sheet,'roof');o.userData.gesture=gesture;o.userData.overhang=.85;o.userData.eave=Math.min(...top.map(p=>p[2]))-.24;
  skin(top.map(([x,y,z])=>[x,y,z-.20]).reverse(),sheet,'roof-skin');
  for(let i=0;i<4;i++){const a=top[i],b=top[(i+1)%4];skin([a,b,[b[0],b[1],b[2]-.21],[a[0],a[1],a[2]-.21]],sheet,'roof-skin');}
  if(axis==='flat'||h.look?.roof==='shingle'||h.look?.roof==='tile')return;
  const alongX=axis==='x',a=alongX?y0:x0,b=alongX?y1:x1;
  for(let s=a+.4;s<b-.17;s+=1.45){
   const [p,q]=alongX?[[x0,s],[x1,s]]:[[s,y0],[s,y1]];
   skin([p,q,[q[0]+(alongX?0:.045),q[1]+(alongX?.045:0)],[p[0]+(alongX?0:.045),p[1]+(alongX?.045:0)]].map(([x,y])=>[x,y,zAt(x,y)+.062]),seam,'roof-skin');
  }
 }
 const plan=h.plan??proposalPlan(h);
 const facade=[];g.userData.planFacade=facade;
 let wallIndex=0;
 function wall(x,y,length,z,height,dir,m,openings=[]){
  const wallId=wallIndex++;
  const [dx,dy]=dir==='front'?[1,0]:dir==='back'?[-1,0]:dir==='right'?[0,1]:[0,-1];
  const nx=dy,ny=-dx;
  const prism=(a,b,w,k,offset,depth,material,role)=>{
   const p=[x+dx*(a+w/2)+nx*offset,y+dy*(a+w/2)+ny*offset];
   return box(p[0]-(dx?w:depth)/2,p[1]-(dx?depth:w)/2,z+b,dx?w:depth,dx?depth:w,k,material,role);
  };
  const bays=openings.map(([u,f,sill,high,kind],i)=>{
   const privacy=kind==='window'&&h.response?.privacy===dir&&!(h.kind==='court'&&m===stucco);
   if(privacy){sill=Math.max(sill,5.75);high=Math.min(high,2.15);}
   return {a:length*(u-f/2),w:length*f,sill,high,kind,privacy,id:`window:${wallId}:${i}`};
  }).sort((a,b)=>a.a-b.a);
  for(const b of bays){
   if(b.kind!=='window')continue;
   b.originalArea=b.w*b.high;
   const edit=h.openingEdits?.[b.id];
   if(edit){b.a+=(b.w-edit.width)/2;b.w=edit.width;b.high=edit.height;}
  }
  for(let i=0;i<bays.length;i++){
   const b=bays[i];if(b.kind!=='window')continue;
   const center=b.a+b.w/2,left=i?bays[i-1].a+bays[i-1].w+.5:.5,right=i+1<bays.length?bays[i+1].a-.5:length-.5;
   const maxWidth=Math.max(b.w,2*Math.min(center-left,right-center)),maxHeight=Math.max(b.high,height-b.sill-.5);
   b.opening={id:b.id,width:b.w,height:b.high,sill:b.sill,maxWidth,maxHeight,originalArea:b.originalArea,side:dir,floor:z>=9?2:1};
  }
  facade.push({a:[x,y],b:[x+dx*length,y+dy*length],z,depth:.34,openings:bays.map(b=>({start:b.a,width:b.w,kind:b.kind,sill:b.sill}))});
  function cladding(a,b,w,k){
   if(w<=.01||k<=.01)return;
   prism(a,b,w,k,-.17,.34,m,'wall');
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
  for(const {a,w,sill,high,kind,privacy,opening} of bays){
   cladding(head,0,a-head,height);cladding(a,0,w,sill);cladding(a,sill+high,w,height-sill-high);head=a+w;
   if(kind==='passage')continue;
   const door=kind==='door',frame=.11, leaf=door?wood:glass;
   const role=door?'street-entry':privacy?'privacy-window':'window';
   const start=g.children.length;
   const plate=prism(a,sill,w,high,-.29,.08,leaf,role);if(door)plate.userData.facing=dir;else if(opening)plate.userData.primaryOpening=true;
   if(!door)prism(a+w*.58,sill,w*.42,high,-.235,.024,glass2,role);
   for(const u of [a,a+w-frame])prism(u,sill,frame,high,-.083,.27,trim);
   for(const v of [sill,sill+high-frame])prism(a,v,w,frame,-.083,.27,trim);
   if(!door){if(w>3.1)for(const f of w>6?[.33,.66]:[.58])prism(a+w*f,sill,.08,high,-.10,.17,trim);
    if(high>6)prism(a,sill+high-1.45,w,.08,-.10,.17,trim);
    prism(a-.09,sill-.08,w+.18,.085,.04,.28,m===stone?paving:trim);
    if(h.response?.shade===dir&&!(h.kind==='court'&&m===stucco&&dir==='back')){
     prism(a,sill+high,w,.14,.29,.58,wood,'solar-screen');
     for(let i=0;i<Math.ceil(w/.85);i++)prism(a+w*(i+.5)/Math.ceil(w/.85),sill,.11,high,.29,.54,wood,'solar-screen');
    }
   }else{
    prism(a+w*.72,sill+.16,w*.18,high-.33,-.23,.048,glass2,'door-detail');
    prism(a+w*.56,sill+3.12,.07,.7,-.195,.06,trim);
   }
   if(opening)for(const o of g.children.slice(start)){o.userData.opening=opening;}
  }
  cladding(head,0,length-head,height);
 }
 function arrivalEdge(x,y,z,w,d,k,m,material){
  box(x,y,z,w,d,k,m,'arrival-edge').userData.finish=material;
 }
 function siteWorks(){
  // Site objects are registered in parcel coordinates, not house coordinates.
  for(const original of h.features??[]){
   const f=original.turned?{...original,width:original.depth,depth:original.width}:original;
   const delta=f.point.map((v,i)=>v-h.origin[i]),cx=delta[0]*h.u[0]+delta[1]*h.u[1],cy=delta[0]*h.n[0]+delta[1]*h.n[1];
   const x=cx-f.width/2,y=cy-f.depth/2,z=f.top-h.base,first=g.children.length;
   if(f.feature==='pool'){
    const water=mat('#388fa6',{roughness:.18,metalness:.25});
    box(x,y,z-.07,f.width,f.depth,.07,water,'pool').userData.water=true;
    for(const [a,b,w,d] of [[x-2,y-2,f.width+4,2],[x-2,y+f.depth,f.width+4,2],[x-2,y,2,f.depth],[x+f.width,y,2,f.depth]])box(a,b,z-.12,w,d,.30,paving,'pool');
   }else if(f.feature==='patio'){
    box(x,y,z-.25,f.width,f.depth,.25,paving,'patio');
    for(let a=2;a<f.width;a+=2)box(x+a-.025,y,z,.05,f.depth,.012,joint,'patio');
    for(let b=2;b<f.depth;b+=2)box(x,y+b-.025,z,f.width,.05,.012,joint,'patio');
   }else{
    box(x,y,z-.45,f.width,f.depth,.45,wood,'deck');
    for(let a=.45;a<f.width;a+=.45)box(x+a-.018,y,z,.036,f.depth,.015,batten,'deck');
    for(const a of [x+.25,x+f.width-.65])for(const b of [y+.25,y+f.depth-.65]){const low=ground(a,b);if(low!==null)box(a,b,low,.4,.4,z-low,wood,'deck');}
   }
   for(const o of g.children.slice(first)){o.userData.featureId=f.id;o.userData.feature=f.feature;}
  }
  for(const {x,y,w,d,z,grade} of h.terrace??[]){
   box(x,y,z-.14,w,d,.14,paving,'terrace');
   for(let i=0;i<grade.length;i++){
    const a=grade[i],b=grade[(i+1)%grade.length];
    skin([a,b,[b[0],b[1],z-.13],[a[0],a[1],z-.13]],stone,'terrace');
   }
   const court=h.kind==='court',split=h.kind==='kinney-split';
   const end=court?y+d-.9:y+.3, run=split?Math.min(5,w-.7):Math.min(4.8,w-.6);
   box(x+.3,end,z,run,.58,1.32,stone,'terrace');
   box(x+.22,end-.04,z+1.32,run+.16,.68,.14,wood,'terrace');
   plant(x+w-.95,y+.85,.63,1);
  }
  const s=h.shadeCanopy;
  if(s){
   const {x,y,w,d,z,face}=s;
   const courtBack=h.kind==='court'&&face==='back';
   if(!courtBack){
    box(x,y,z,w,d,.23,metal,'overhang');
    box(x+.025,y+.025,z-.12,w-.05,d-.05,.12,wood,'overhang');
    const side=face==='left'||face==='right', count=Math.max(2,Math.ceil((side?d:w)/4));
    for(let i=0;i<=count;i++){
     const t=.14+(i/count)*(side?d-.4:w-.4);
     box(x+(side?0:t),y+(side?t:0),z-.25,side?w:.11,side?.11:d,.14,trim,'overhang');
    }
   }
  }
 }
 const win=(u,w,s=2.3,k=4.8)=>[u,w,s,k,'window'];
 const door=(u,w)=>[u,w,.14,7.45,'door'];
 const wide=u=>win(u,.31,.32,7.35);
 if(h.kind==='kinney-split'){
  const streetWidth=h.streetRoomWidth, recess=h.door.y, porch=h.landing.start;
  const parts=[{...h.front,m:stone},{...h.rear,m:wood}];
  const paver=mat('#b9a68d',{},'paving'), lintel=mat('#654831',{},'wood');
  for(const [i,{a,b,floor,grade,m}] of parts.entries()){
   const z=floor-h.base, width=i?W:streetWidth, ridge=width*(i?.66:.46), crest=i?h.pitch:3.25;
   const roof=x=>z+h.wallHeight+.21+(h.flatRoof?0:crest)*(1-Math.abs(x-ridge)/(x<ridge?ridge+.85:width-ridge+.85));
   if(i===0){
    wall(0,0,width,z+.02,h.wallHeight-.02,'front',stone,[win(.51,.72,.46,7.1)]);
    wall(0,b,b,z,h.wallHeight,'left',stone,[win(.30,.25,1.0,6.9),win(.75,.27,1.0,6.9)]);
    wall(width,0,recess,z,h.wallHeight,'right',stone);
    wall(W,recess,b-recess,z,8.16,'right',wood,[win(.50,.44,1.05,6.65)]);
    wall(width,recess,W-width,z,8.16,'front',wood,[[(h.door.x-width)/(W-width),4/(W-width),.02,7.55,'door']]);
    const lip=8.36;
    panel(width,porch-.28,W+.48,b-.07,()=>z+lip,'flat','entry-canopy');
    box(width,porch,z+lip-.38,W-width+.43,recess-porch,.17,wood,'porch');
    arrivalEdge(W-.63,porch,z-.16,.63,2.30,lip-.13,stone,'limestone');
    box(W-.32,porch+2.26,z,.25,recess-porch-2.26,2.05,stone,'porch-seat-wall');
    box(width,porch,z-.16,W-width,recess-porch,.16,paving,'entry-landing');
    box(0,0,z-.15,width,recess,.15,paving,'split-floor');
    box(0,recess,z-.15,W,h.inside.start-recess,.15,paving,'split-floor');
    // Close the raised street-room edge above the lower part of the roof.
    box(width-.22,recess,z+lip-.19,.22,b-recess,h.wallHeight-lip+.19,stone);
   }else{
    for(const x of [0,W])wall(x,x===W?a:b,b-a,z,h.wallHeight,x===W?'right':'left',m,[win(.30,.25,1.0,6.9),win(.75,.27,1.0,6.9)]);
    wall(0,a,W,z,h.wallHeight,'front',wood,[[h.door.x/W,h.width/W,0,7.2,'passage'],win(.25,.26,7.1,1.55),win(.88,.14,7.1,1.55)]);
    wall(W,b,W,z,h.wallHeight,'back',wood,[wide(.25),wide(.73)]);
    box(0,a,z-.15,W,b-a,.15,paving,'split-floor');
   }
   for(let j=0;j<grade.length;j++){
    const [p,q]=[grade[j],grade[(j+1)%grade.length]].map(([e,n,t])=>{const s=e-h.origin[0],r=n-h.origin[1];return [s*h.u[0]+r*h.u[1],s*h.n[0]+r*h.n[1],Math.min(t-h.base-.03,z-.13)];});
    infill([p,q,[q[0],q[1],z],[p[0],p[1],z]],stone).userData.role='plinth';
   }
   const end=i?b+.85:b-.04,start=i?a-.85:-.85;
   panel(-.85,start,ridge,end,roof,'x','offset-ridge');
   panel(ridge,start,width+(i?.85:0),end,roof,'x','offset-ridge');
   for(const y of [a,b]){
    const eave=z+h.wallHeight;
    infill([[0,y,eave],[ridge,y,eave],[ridge,y,roof(ridge)-.17],[0,y,roof(0)-.17]],i&&y===a?glass:lintel);
    infill([[ridge,y,eave],[width,y,eave],[width,y,roof(width)-.17],[ridge,y,roof(ridge)-.17]],i&&y===a?glass:lintel);
   }
  }
  const walkTop=(x,y,z)=>new T.Vector3(x,y,z-h.base);
  const x=h.door.x-h.width/2;
  for(let i=1;i<h.walkRows.length;i++)for(let j=0;j<2;j++){
   const a=h.walkRows[i-1],b=h.walkRows[i];
   skin([a[j],a[j+1],b[j+1],b[j]].map(p=>walkTop(...p).toArray()),paver,'grade-walk');
  }
  for(const [flight,role] of [[h.entry,'entry-step'],[h.inside,'interior-step']])for(const step of flight.steps){
   const low=flight.low-h.base-(role==='entry-step'?.65:.15);
   box(x,step.y,low,h.width,step.depth,step.top-h.base-low,paver,role);
  }
  interiors();siteWorks();garage();const planting=conceptGrasses(plants);if(planting)g.add(planting);return g;
 }
 function interiors(){
  const plaster=mat('#ece6dc'),fixture=mat('#b8afa0');
  for(const l of plan.levels){
   if(l.id===0&&l.stairs&&h.kind!=='kinney-split'&&plan.levels.length===2){
    const [x,y,w,d]=l.stairs,z=plan.levels[1].z,vertical=d>w;
    const run=(vertical?d:w)-3,wide=(vertical?w:d)/2;
    for(let i=0;i<9;i++)for(let flight=0;flight<2;flight++){
     const j=flight?8-i:i,at=run*j/9,top=z*(flight*9+i+1)/18;
     box(x+(vertical?flight*wide:at),y+(vertical?at:flight*wide),l.z,vertical?wide:run/9,vertical?run/9:wide,top,plaster,'interior-stair');
    }
    box(x+(vertical?0:run),y+(vertical?run:0),l.z+z/2-.2,vertical?w:3,vertical?3:d,.2,plaster,'interior-stair');
   }
   if(l.id>0&&h.kind!=='kinney-split')for(const [x,y,w,d] of l.footprint){
    const a=l.stairs;if(!a){box(x,y,l.z-.16,w,d,.16,paving,'upper-floor');continue;}
    const [u,v,p,q]=a;
    for(const r of [[x,y,w,v-y],[x,v,u-x,q],[u+p,v,x+w-u-p,q],[x,v+q,w,y+d-v-q]])box(r[0],r[1],l.z-.16,r[2],r[3],.16,paving,'upper-floor');
   }
   for(const w of l.partitions){
    const dx=w.b[0]-w.a[0],dy=w.b[1]-w.a[1],len=Math.hypot(dx,dy);
    const part=(a,b,z,height)=>{if(b-a<.001)return;const o=box(dx?Math.min(w.a[0]+dx*a/len,w.a[0]+dx*b/len):w.a[0]-.25,dy?Math.min(w.a[1]+dy*a/len,w.a[1]+dy*b/len):w.a[1]-.25,l.z+.16+z,dx?b-a:.5,dy?b-a:.5,height,plaster,'interior-partition');o.userData.planRoom=w.room;};
    if(w.door){const {start,width}=w.door;part(0,start,0,8);part(start+width,len,0,8);part(start,start+width,7,1);}else part(0,len,0,8);
   }
   for(const r of l.rooms)for(const f of r.fixtures){const o=box(f.rect[0],f.rect[1],l.z+.17,f.rect[2],f.rect[3],f.kind==='shower'?.14:f.kind==='toilet'?1.5:3,fixture,'interior-fixture');o.userData.planRoom=r.id;}
  }
 }
 function garage(){
  if(!h.garage)return;
  const x=W+1,z=h.garageBase-h.base;
  const edges=h.garageGrade.map(([a,b,c])=>[(a-h.origin[0])*h.u[0]+(b-h.origin[1])*h.u[1],(a-h.origin[0])*h.n[0]+(b-h.origin[1])*h.n[1],c-h.base-.02]);
  edges.forEach((p,i)=>{const q=edges[(i+1)%edges.length];infill([p,q,[q[0],q[1],z],[p[0],p[1],z]],stone);});
  box(x,0,z,12,22,.15,paving,'garage');
  box(x,0,z+.15,12,.22,8.1,wood,'garage');
  for(let i=1;i<8;i++)box(x+.8,-.02,z+i*.87,10.4,.07,.075,batten,'garage');
  box(x,0,z+.15,.28,22,8.1,stone,'garage');box(x+11.72,0,z+.15,.28,22,8.1,stone,'garage');box(x,21.72,z+.15,12,.28,8.1,stone,'garage');
  box(x-.50,-.50,z+8.25,13,23,.28,metal,'garage');
 }
 const verts=[],faces=[];
 for(const [x,y,z] of h.grade){const a=x-h.origin[0],b=y-h.origin[1];const px=a*h.u[0]+b*h.u[1],py=a*h.n[0]+b*h.n[1];verts.push(px,py,z-h.base-.01,px,py,0);}
 for(let i=0;i<h.grade.length;i++){const a=i*2,b=((i+1)%h.grade.length)*2;faces.push(a,b,a+1,b,b+1,a+1);}
 const f=new T.BufferGeometry();f.setAttribute('position',new T.Float32BufferAttribute(verts,3));f.setIndex(faces);f.computeVertexNormals();
 const stem=mesh(f,finish(mat('#b2a185',{side:T.DoubleSide}),'limestone'));stem.name='Terrain-contact foundation';stem.userData.role='plinth';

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
 // A real outdoor threshold subtracted from the first-floor outline. The
 // street wall and the side of the living room hold a clear door axis.
 function entryLoggia(width,depth){
  const doorWidth=Math.min(4.25,width-1.2);
  const at=h.entryShift===-1?.40:h.entryShift===1?.66:.53;
  wall(0,depth,width,0,10,'front',wood,[door(at,doorWidth/width)]);
  // Warm pale stone cheek catches light and leads to a clear timber threshold.
  box(.66,0,0,1.22,depth,.92,stone);
  box(.64,.02,.9,1.26,depth-.04,.14,paving);
  box(width*.87,depth-.035,3.65,.12,.12,2.22,mat('#ebcb93',{emissive:0xe0a560,emissiveIntensity:.57}));
  arrivalEdge(0,0,0,.66,depth,8.55,stone,'limestone');
  box(0,0,0,width,depth,.12,paving);
  box(.62,0,8.22,width-.62,depth,.24,wood);
  steps(width*at-doorWidth*.61,0,doorWidth*1.22,.12);
 }
 function glazing(x,y,w,z,height,m=glass){
  facade.push({a:[x,y],b:[x+w,y],z:10,depth:.27,openings:[{start:0,width:w,kind:'window',sill:.22}]});
  box(x,y,z,w,.10,height,m,'window');
  for(let j=0;j<=3;j++)box(x+w*j/3-.055,y-.06,z,.11,.22,height,trim);
  for(const v of [z,z+height-.11])box(x,y-.06,v,w,.22,.11,trim);
 }
 if(h.kind==='hill'){
  const x=h.courtX, c=h.courtWidth, t=h.courtDepth, r=x+c, H=10.25, R=12.55, setback=t*.33;
  // One continuous hovering plane makes the arrival court a room, not a gap.
  panel(-.85,-.85,W+.85,D+.85,()=>h.flatRoof?R-.34:R,'flat','court-canopy');
  box(-.72,-.72,R-(h.flatRoof?.66:.32),W+1.44,D+1.44,.12,wood,'overhang');
  const top=h.flatRoof?R-.66:R-.32;
  const lintel=(a,b,w,d)=>box(a,b,H,w,d,top-H,trim,'wall');
  wall(0,0,x,0,H,'front',stone,[win(.53,.59,6.55,2.35)]);
  wall(0,D,D,0,H,'left',stone,[win(.48,.30,6.55,2.25)]);
  wall(x,0,t,0,H,'right',stone,[win(.53,.77,.26,8.9)]);
  wall(r,setback,W-r,0,H,'front',wood,[win(.48,.52,4.9,3.45)]);
  wall(W,setback,D-setback,0,H,'right',wood,[win(.68,.51,1.3,6.35)]);
  wall(r,t,t-setback,0,H,'left',wood,[win(.49,.75,.28,8.45)]);
  const at=h.entryShift===-1?.30:h.entryShift===1?.70:.47;
  const dw=3.45/c;
  wall(x,t,c,0,H,'front',wood,[door(at,dw),...(at<.5?at<.4?[win(.75,.32,.27,7.32)]:[win(.81,.20,.27,7.32)]:[win(.21,.27,.27,7.32)])]);
  wall(W,D,W,0,H,'back',stone,[win(.29,.45,.2,8.9),win(.76,.38,.2,8.9)]);
  for(const p of [[0,0,x,.25],[0,0,.27,D],[x-.24,0,.24,t],[r,setback,W-r,.25],[r,setback,.24,t-setback],[W-.24,setback,.24,D-setback],[x,t,c,.24],[0,D-.24,W,.24]])lintel(...p);
  box(0,0,0,x,D,.15,paving);box(r,setback,0,W-r,D-setback,.15,paving);box(x,t,0,c,D-t,.15,paving);
  box(x,0,0,c,t,.14,paving,'arrival-court');
  g.children.filter(o=>o.userData.role==='wall').forEach(o=>{if(o.material?.color===stone.color)o.userData.role='limestone-pavilion';else if(o.material?.color===wood.color)o.userData.role='cedar-wing';});
  if(!h.courtPlantingOff){
  const first=g.children.length;
  const bx=x+c*.72,bw=c*.23;
  box(bx,1.12,.14,bw,t*.44,.58,stone,'terrace');box(bx+.13,1.23,.70,bw-.26,t*.44-.22,.07,gravel,'terrace');
  box(r+.4,.1,.18,W-r-.8,setback-.27,.32,stone,'terrace');
  box(r+.58,.26,.48,W-r-1.16,setback-.59,.08,gravel,'terrace');
  for(let i=0;i<7;i++){
   const px=bx+bw*(.25+(i%2)*.42),py=1.59+i*(t*.44-.9)/6;
   plants.push([px,py,.77,.50+(i%3)*.18]);
   plants.push([r+(W-r)*(.22+i*.09),setback*.53,.54,.47+(i%3)*.25]);
  }
  for(const part of g.children.slice(first))part.userData.role='court-planting';
  }
  for(const px of [x+.22,r-.21])box(px-.09,.24,.13,.18,.20,top-.13,trim,'overhang');
  const pathX=x+c*.09,pathW=c*.56;
  const low=ground(pathX+pathW/2,-8);
  if(low!==null&&low<.11){
   const n=Math.ceil((.14-low)/.55);
   if(n<=10)for(let i=0;i<n;i++){
    const y=-8+i*8/n,z=low+(.14-low)*(i+1)/n;
    const z0=Math.min(z-.12,...[ground(pathX,y),ground(pathX+pathW,y),ground(pathX,y+8/n),ground(pathX+pathW,y+8/n)].filter(q=>q!==null))-.13;
    box(pathX,y,z0,pathW,8/n,z-z0,paving,'entry-step');
   }
  }
  for(let i=0;i<9;i++)plant(x*.13+i*x*.09,-.62,.56+(i%2)*.21,i);
  interiors();siteWorks();garage();const planting=conceptGrasses(plants);if(planting)g.add(planting);return g;
 }
 if(h.kind==='stack'){
  const recess=h.recess,depth=h.entryDepth;
  entryLoggia(recess,depth);
  wall(recess,0,W-recess,0,10,'front',stone,[win(.55,.73,.28,8.25)]);
  wall(W,0,D,0,10,'right',stone,[win(.22,.22,1.48,5.95),win(.66,.16,4.8,2.55)]);
  wall(W,D,W,0,10,'back',stone,[wide(.25),wide(.73)]);
  wall(0,D,D-depth,0,10,'left',stone,[win(.25,.17),win(.76,.18)]);
  // The return is on the living side, not across the walking axis.
  wall(recess,depth,depth,0,10,'left',stone);
  box(0,depth,0,W,D-depth,.16,paving);box(recess,0,0,W-recess,depth,.16,paving);
  if(h.stories===1){panel(-.85,-.85,W+.85,D+.85,()=>10.24,'flat','flat-roof');interiors();siteWorks();garage();return g;}
  const [ux,uy,uw,ud]=h.levels[1]??[2,1,31,43],x=ux*h.sx,y=uy*h.sy,w=uw*h.sx,d=ud*h.sy;
  const top=X=>19.48+(h.flatRoof?0:(X-(x-.85))/(w+1.7)*2.48),end=x+w;
  const H=9.15, lounge=w*.65, jamb=end-lounge;
  wall(x,y,w-lounge,10,H,'front',wood,[win(.51,.47,5.16,2.65)]);
  glazing(jamb,y, lounge,10.22,H-.26);
  box(jamb,y,10,lounge,.27,.23,wood);
  wall(end,y,d,10,H,'right',wood,[win(.18,.23,.29,7.95),win(.69,.14,4.7,2.8)]);
  wall(end,y+d,w,10,H,'back',wood,[wide(.28),win(.74,.25)]);
  wall(x,y+d,d,10,H,'left',wood,[win(.27,.18,2.1,5.55),win(.71,.14,3.3,4.35)]);
  for(const Y of [y,y+d]){
   const from=Y===y?jamb:end;
   infill([[x,Y,10+H],[from,Y,10+H],[from,Y,top(from)-.18],[x,Y,top(x)-.18]],wood);
   if(Y===y){
    infill([[jamb,Y,10+H-.03],[end,Y,10+H-.03],[end,Y,top(end)-.18],[jamb,Y,top(jamb)-.18]],glass);
    box(jamb,y-.10,10+H-.13,lounge,.22,.16,trim);
   }
  }
  for(const X of [x,end])infill([[X,y,10+H],[X,y+d,10+H],[X,y+d,top(X)-.18],[X,y,top(X)-.18]],wood);
  panel(x-.85,y-.85,end+.85,y+d+.85,top,h.flatRoof?'flat':'x',h.flatRoof?'flat-roof':'rising-shed');
  // Three thin perimeter strips connect to the actual upper walls; no roof across its floor.
  panel(-.85,-.85,W+.85,y,()=>10.24,'flat');
  panel(-.85,y,x,y+d,()=>10.24,'flat');panel(end,y,W+.85,y+d,()=>10.24,'flat');
  panel(-.85,y+d,W+.85,D+.85,()=>10.24,'flat');
  for(let i=0;i<5;i++)plant(W*(.45+i*.105),-.58,.51+(i%2)*.2,i);
 }else if(h.kind==='court'){
  const bar=18*h.sy,leg=18*h.sx, recess=h.recess,depth=h.entryDepth;
  const back=bar-h.courtShade;
  entryLoggia(recess,depth);
  wall(recess,0,W-recess,0,10,'front',stone,[win(.65,.46,5.8,2.55)]);
  wall(recess,depth,depth,0,10,'left',stone);
  wall(W,0,back,0,10,'right',stone,[win(.34,.33,2.2,5.5),win(.77,.19,4.2,3.35)]);
  wall(W,back,W-leg,0,10,'back',stucco,[win(.50,.88,.32,7.65)]);
  wall(leg,back,D-back,0,10,'right',stucco,[win(.27,.37,.29,7.55),win(.75,.36,.29,7.55)]);
  wall(leg,D,leg,0,10,'back',stone,[win(.5,.50,2.35,5.1)]);
  wall(0,D,D-depth,0,10,'left',stone,[win(.18,.13),win(.48,.14,4.4,2.65),win(.79,.18)]);
  box(0,depth,0,W,back-depth,.16,paving);box(recess,0,0,W-recess,depth,.16,paving);box(0,back,0,leg,D-back,.16,paving);
  const e=.85,fold=(x,y)=>h.flatRoof?10.28:10.28+3.62*(y+e)/(bar+2*e)-.12*(x+e)/(W+2*e);
  const extra=h.shadeCanopy?.face==='back'?Math.max(0,h.shadeCanopy.depth-h.courtShade-e):0;
  panel(-e,-e,W+e,bar+e,fold,h.flatRoof?'flat':'y',h.flatRoof?'flat-roof':'court-fold');
  for(const [x,end] of [[0,bar],[W,back]])infill([[x,0,10],[x,end,10],[x,end,fold(x,end)-.17],[x,0,fold(x,0)-.17]],stone);
  infill([[0,0,10],[W,0,10],[W,0,fold(W,0)-.17],[0,0,fold(0,0)-.17]],stone);
  infill([[0,bar,10],[leg,bar,10],[leg,bar,fold(leg,bar)-.17],[0,bar,fold(0,bar)-.17]],wood);
  infill([[leg,back,10],[W,back,10],[W,back,fold(W,back)-.17],[leg,back,fold(leg,back)-.17]],glass);
  skin([[leg,back,fold(leg,back)-.23],[leg,bar+.76,fold(leg,bar+.76)-.23],[W,bar+.76,fold(W,bar+.76)-.23],[W,back,fold(W,back)-.23]],wood,'court-soffit');
  for(let i=0;i<=5;i++){
   const x=leg+(W-leg)*i/5;box(x-.044,back,10,.088,.16,fold(x,back)-10.18,trim);
  }
  if(h.shadeCanopy?.face==='back'){
   const t=h.shadeCanopy,y=bar+e;
   skin([[t.x,back,fold(t.x,back)-.242],[t.x,y+extra,fold(t.x,y+extra)-.242],[t.x+t.w,y+extra,fold(t.x+t.w,y+extra)-.242],[t.x+t.w,back,fold(t.x+t.w,back)-.242]],wood,'overhang');
   if(extra>.005)panel(t.x,y,t.x+t.w,y+extra,fold,h.flatRoof?'flat':'y','court-fold');
  }
  // The roof continues above the court glazing instead of hiding it behind slats.
  box(W-.53,bar-.15,.14,.25,.31,fold(W,bar)-.4,trim);
  panel(-.85,bar,leg+.85,D+.85,()=>10.25,'flat');
  for(let i=0;i<5;i++)plant(W-.61,bar+(D-bar)*(.13+i*.14),.64+(i%3)*.2,i);
 }else{
  const p=h.porchDepth??9*h.sy,ridge=W*.35;
  wall(0,p,W,0,10,'front',stucco,[win(.205,.31,.42,7.05),door(h.entryShift===-1?.47:h.entryShift===1?.70:.62,Math.min(4.2,W*.21)/W),win(.87,.16,2.5,4.95)]);
  wall(W,p,D-p,0,10,'right',stucco,[win(.16,.23,.4,7.28),win(.55,.19,4.45,2.7),win(.84,.11,2.8,4.6)]);
  wall(W,D,W,0,10,'back',stucco,[wide(.25),win(.71,.24)]);
  wall(0,D,D-p,0,10,'left',stucco,[win(.23,.18),win(.58,.17),win(.83,.14)]);
  const roof=x=>10.4+(h.flatRoof?0:4.5)*(1-Math.abs(x-ridge)/(x<ridge?ridge+.85:W-ridge+.85));
  panel(-.85,-.85,ridge,D+.85,roof,'x','asymmetric-gable');
  panel(ridge,-.85,W+.85,D+.85,roof,'x','asymmetric-gable');
  for(const y of [p,D]){
   infill([[0,y,10],[ridge,y,10],[ridge,y,roof(ridge)-.17],[0,y,roof(0)-.17]],wood);
   infill([[ridge,y,10],[W,y,10],[W,y,roof(W)-.17],[ridge,y,roof(ridge)-.17]],wood);
  }
  box(0,0,0,W,p,.15,paving,'porch');box(0,p,0,W,D-p,.15,paving);
  arrivalEdge(0,0,0,.58,p,10.24,stucco,'plaster');
  box(W-.68,0,0,.68,p,10.24,stucco);
  box(.57,0,9.59,W-1.25,p,.35,wood);
  box(.58,.42,.15,Math.min(4.8,W*.22),1.73,1.38,stone);
  box(.58,.42,1.53,Math.min(4.8,W*.22),1.77,.13,wood);
  for(let i=0;i<6;i++)box(W*.78+i*W*.031,.35,1.24,.09,.33,8.43,wood);
  steps(W*.50,0,W*.25,.15);
  for(let i=0;i<4;i++)plant(W*[.08,.16,.83,.94][i],-.58,.54+(i%2)*.21,i);
 }
 if(h.stories===2&&h.kind!=='stack'){
  const x=2.5,y=h.kind==='porch'?h.porchDepth??9*h.sy:2,w=W-5,d=(h.kind==='court'?18*h.sy:D)-4,z=10.1,H=9;
  // A recessed upper volume; its floor area shares the estimator's dimensions.
  const px=h.kind==='porch'?Math.min(y+2,D-d-1):y;
  wall(x,px,w,z,H,'front',wood,[win(.31,.40,.58,6.9),win(.75,.24,1.94,5.4)]);
  wall(x+w,px,d,z,H,'right',wood,[win(.50,.36,1.94,5.4)]);
  wall(x+w,px+d,w,z,H,'back',wood,[win(.50,.55,.58,6.9)]);
  wall(x,px+d,d,z,H,'left',wood,[win(.50,.36,1.94,5.4)]);
  panel(x-.4,px-.4,x+w+.4,px+d+.4,()=>z+H+.27,'flat','upper-roof');
 }
 interiors();siteWorks();garage();
 const planting=conceptGrasses(plants);if(planting)g.add(planting);
 return g;
}
