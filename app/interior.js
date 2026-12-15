// Interior fit-out generated from the Floor Plan Graphics (FPG) as-built plan.
// Plan coordinates: x = feet along the Bouldin facade, d = feet of depth from the
// front face (scene z = -d). Every object records its source in userData.src:
// 'fpg:...' = read from the measured plan, 'photo:...' = listing photo,
// 'owner:BRIEF-v4#N' = Julianna's correction (logged in pipeline/overrides/liveoak.json).
import * as T from 'three';
import plan from './plan-data.js';
import rooms from './legacy-rooms.js';
import {fitFixture} from './fixture-placement.js';
import {backsplash, stoneVein, paint, finishMap, mottle} from './liveoak-finishes.js';

const m=(c,p={})=>new T.MeshStandardMaterial({color:c,roughness:.7,...p});
const MAT={
 whiteStone:stoneVein('White island stone'),
 whitePaint:finishMap('White painted cabinetry',128,128,c=>{
  c.fillStyle='#edeae3';c.fillRect(0,0,128,128);
  c.strokeStyle='#d1ccc2';c.lineWidth=1.5;c.strokeRect(8,8,112,112);
  c.strokeStyle='#f8f5ed';c.strokeRect(10,10,108,108);
 }),
 vanity:finishMap('Dark painted vanity',256,256,c=>{
  c.fillStyle='#292d40';c.fillRect(0,0,256,256);
  c.fillStyle='#1e2130';c.fillRect(16,22,224,212);
  c.fillStyle='#33374d';c.fillRect(21,29,214,198);
 }),
 vanityTop:stoneVein('Pale vanity stone',true),
 fireSteel:paint('Brushed firebox steel','#a9a7a2',{roughness:.42,metalness:.42}),
 fireWall:finishMap('Charcoal fireplace plaster',256,256,c=>mottle(c,256,256,[51,49,47])),
 clearShower:paint('Clear shower glass','#cdd1ce',{transparent:true,opacity:.10,depthWrite:false,roughness:.12}),
 hood:m('#b8bec0',{roughness:.36,metalness:.66}),
 shelf:m('#34302c'),
 tile:backsplash(),
 porcelain:m('#f4f3ef',{roughness:.25}), cabinet:m('#e9e6de'), counter:m('#f0e8db',{roughness:.35}),
 oak:m('#a97343'), dark:m('#2b2c2b'), steel:m('#9ea3a3',{metalness:.6,roughness:.3}),
 door:m('#f1efe9'), glass:m('#bcd3d0',{transparent:true,opacity:.35,depthWrite:false}),
 tread:m('#b38a5e'), plaster:m('#eeebe4'), sky:m('#dfeef5',{emissive:'#9fc3d6',emissiveIntensity:.35}),
 fire:m('#141414'), screen:m('#0d0f10',{roughness:.2})};

// The worktop owns the plan footprint; optional finishes are inset or attached within it.
function buildIsland(g,put,{x,d,width,depth,top,thickness},{waterfallEnds,seatingSetback,face,panelSource,counterSource}){
 const underside=top-thickness, near=d-depth/2, far=d+depth/2;
 const island=(role,...args)=>{const mesh=put(g,...args);mesh.userData.cabinet={id:'island',label:'Kitchen island',role};return mesh;};
 island('top','Island counter',width,thickness,depth,x,top-thickness/2,d,MAT.whiteStone,counterSource,'counters');
 for(const side of waterfallEnds){
  island('panel','Island waterfall end',thickness,underside,depth,x+side*(width-thickness)/2,
   underside/2,d,MAT.whiteStone,counterSource,'counters').userData.islandRole='waterfall';
 }
 const left=x-width/2+(waterfallEnds.includes(-1)?thickness:.15);
 const right=x+width/2-(waterfallEnds.includes(1)?thickness:.15);
 const front=near+seatingSetback, back=far-.15, skin=.06;
 island('body','Island base',right-left,underside,back-front-skin,(left+right)/2,
  underside/2,(front+skin+back)/2,face,panelSource,'cabinets');
 island('panel','Island seating face',right-left,underside,skin,(left+right)/2,
  underside/2,front+skin/2,face,panelSource,'cabinets').userData.islandRole='seating-face';
}

export function buildInterior(levels,{box,group,setUV=()=>{},preserveFinish=()=>{}},{FF2,upperCeiling=9+4/12}){
 const out=[];
 const put=(g,name,w,h,dd,x,y,d,mat,src,finish)=>{const b=box(g,name,w,h,dd,x,y,-d,mat,finish);b.userData.src=src;b.userData.containmentFixture=true;if(finish==='cabinets')b.userData.cabinet={id:`${g.name}/${name}`,label:`${g.name} · ${name}`,axis:dd>w?'x':'z'};out.push(b);return b;};
 const sourced=(...args)=>{const mesh=put(...args);preserveFinish(mesh);return mesh;};
 const G0=group(levels[0],'Interior fit-out · ground'), G1=group(levels[1],'Interior fit-out · upper');

 // The same measured span cuts the wall and locates its closed leaf.
 plan.floors.forEach((f,i)=>{
  const y=i?FF2:0, g=i?G1:G0;
  for(const door of f.doors){
   const {wall,source,startIn,widthIn,headIn,angle}=door;
   const {ends:[a,b]}=f.interior.find(w=>w.handle===wall);
   const gWall=group(g,`Door · ${source.join('/')}`);
   gWall.userData.editObject=true;gWall.position.set(a[0],y,a[1]);gWall.rotation.y=-Math.atan2(b[1]-a[1],b[0]-a[0]);
   const hinge=group(gWall,'Door hinge');hinge.position.x=startIn/12;hinge.rotation.y=angle;
   const w=widthIn/12,h=headIn/12;
   const leaf=box(hinge,`Door leaf · ${source.join('/')}`,w-.08,h-.06,.125,w/2,h/2,0,MAT.door);
   leaf.userData={src:door.sourceLabel ?? `fpg:${source.join('/')}`,doorLeaf:true};out.push(leaf);
   box(hinge,'Door handle',.1,.1,.3,w-.25,3.1,0,MAT.steel).userData.src=leaf.userData.src;
  }
 });

 // Project an annotated FPG symbol into a fixture without using room-local offsets.
 const fixture=(g,key,name,h,bottom,mat,finish)=>{
  const {bounds:[x,z,X,Z],source,evidence}=plan.fixtures[key];
  return put(g,name,X-x,h,Z-z,(x+X)/2,bottom+h/2,-(z+Z)/2,mat,evidence??`fpg:${source.join('/')}`,finish);
 };
 const bounds=key=>plan.fixtures[key].bounds;
 const detail=(mesh,kind,extra={})=>{mesh.userData.renderFixture={kind,...extra};return mesh;};
 // ---- Ground floor -------------------------------------------------------
 // Kitchen: FPG back run (fridge "R", range), island with sink; photo 011 confirms island parallel to the back run.
 const K=group(G0,'Kitchen');
 const back=-(plan.floors[0].outline[9][1]+plan.floors[0].facadeDepths[8]);
 const side=plan.floors[0].outline[7][0]-plan.floors[0].facadeDepths[7];
 const backFit=(front)=>[back-front,(front+back)/2];
 const sideFit=(front)=>[side-front,(front+side)/2];
 const modules=(mesh,kind,axis,turn)=>{
  if(mesh.material===MAT.whitePaint)preserveFinish(mesh);
  return Object.assign(mesh.userData.cabinet,{modules:kind,axis,turn});
 };
 const cabinetBack=(g,name,w,h,front,x,y,mat,src,finish)=>{const [depth,d]=backFit(front);return put(g,name,w,h,depth,x,y,d,mat,src,finish);};
 const cabinetSide=(g,name,front,h,depth,y,d,mat,src,finish)=>{const [w,x]=sideFit(front);return put(g,name,w,h,depth,x,y,d,mat,src,finish);};
 modules(cabinetBack(K,'Tall pantry cabinet',2.3,8,19.2,9.65,4,MAT.whitePaint,'fpg:40C/41B box x8.5-10.8','cabinets'),'tall','z');
 // The plan gives the refrigerator face, not its concealed depth. Trim the
 // proxy at the wall rather than pulling the face forward into the kitchen.
 const fridgeFront=20.5-1.3, fridgeBack=Math.min(20.5+1.3,back-1/12);
 put(K,'Refrigerator',3.0,6.9,fridgeBack-fridgeFront,12.3,3.45,(fridgeFront+fridgeBack)/2,MAT.steel,'fpg:R symbol (12.2,20.4); rear of proxy limited by room-side wall').userData.appliance={id:'fridge',kind:'fridge'};
 modules(cabinetBack(K,'Back base cabinets',12.7,2.9,19.2,20.25,1.45,MAT.whitePaint,'fpg:back run x13.9-26.6','cabinets'),'base','z');
 cabinetBack(K,'Back counter',12.7,.15,19.125,20.25,2.97,MAT.counter,'fpg:back run','counters').userData.cabinet={id:'Kitchen/Back base cabinets',role:'top'};
 const rangeX=20.4;
 const range=put(K,'Range',2.5,.12,2.1,rangeX,3.08,20.3,MAT.dark,'fpg:range (20.4,20.1)');
 range.userData.appliance={id:'range',kind:'range',floorBase:true,run:{id:'Kitchen/Back base cabinets',bounds:[13.9,26.6],back:-back}};
 // P10/P21/P26 show an exposed chimney, two dark shelves on the return,
 // and light diamond tile. Fit them to the plan walls, never over a sash.
 const cookingEvidence='photo:P10/P21/P26; appearance and inferred fit-out dimensions';
 modules(cabinetBack(K,'Upper cabinets',4.15,3,20.65,15.98,7.35,MAT.whitePaint,cookingEvidence,'cabinets'),'upper','z');
 cabinetBack(K,'Range hood canopy',2.75,.28,20.06,rangeX,5.76,MAT.hood,cookingEvidence);
 cabinetBack(K,'Range hood chimney',.97,4.10,21.05,rangeX,7.95,MAT.hood,cookingEvidence);
 const skin=1/48, tileDepth=1/48;
 const tile=(name,w,h,depth,x,y,d)=>{
  const mesh=put(K,`Diamond tile backsplash ${name}`,w,h,depth,x,y,d,MAT.tile,cookingEvidence);
  setUV(mesh,6,6);return mesh;
 };
 tile('cooking wall',12.7,5.34,tileDepth,20.25,5.715,back-skin-tileDepth/2);
 const returnBand=[9.8,back-skin-tileDepth], window=plan.floors[0].openings[8].find(o=>o.kind==='backsplash');
 const jamb=-(plan.floors[0].outline[8][1]+window.startIn/12), other=jamb-window.widthIn/12;
 const tileReturn=(name,a,b,lo,hi)=>{
  if(b>a&&hi>lo)tile(name,tileDepth,hi-lo,b-a,side-skin-tileDepth/2,(lo+hi)/2,(a+b)/2);
 };
 tileReturn('below window',...returnBand,3.045,window.sillIn/12);
 tileReturn('above window',...returnBand,window.headIn/12,8.385);
 tileReturn('near window',returnBand[0],other,window.sillIn/12,window.headIn/12);
 tileReturn('beyond window',jamb,returnBand[1],window.sillIn/12,window.headIn/12);
 for(const [i,y,d,len] of [[1,5.23,18.5,4.75],[2,6.62,17.75,5.05]])
  put(K,`Floating kitchen shelf ${i}`,1,.16,len,side-skin-tileDepth-.5,y,d,MAT.shelf,cookingEvidence);
 // Fit-out appearance is a profile on the measured worktop, not a new footprint.
 buildIsland(K,sourced,{x:19.2,d:14,width:9.8,depth:3.8,top:3.045,thickness:.15},
  {waterfallEnds:[-1],seatingSetback:.72,face:m('#252b36'),
   panelSource:'P10/P17/P21/P23/P26',counterSource:'FPG island + P10/P26'});
 detail(put(K,'Island sink',2.4,.05,1.5,20.1,3.06,14.4,MAT.steel,'fpg:island sink (20.1,14.6)'), 'sink',{counter:'island',photo:'P10/P26'}).userData.editAssembly={id:'island',label:'Kitchen island'};
 // Owner-requested lighting preview; exact can positions are not surveyed.
 const island=K.children.find(m=>m.userData.cabinet?.id==='island'&&m.userData.cabinet.role==='top');
 island.userData.renderFixture={kind:'ceilingLights',ceiling:10};
 modules(cabinetSide(K,'Counter return',26.6,2.9,9.4,1.45,14.5,MAT.whitePaint,'fpg:481 line = cabinet face x26.6-29.2','cabinets'),'base','x',3);
 cabinetSide(K,'Counter return top',26.525,.15,9.5,2.97,14.5,MAT.counter,'fpg:counter return','counters').userData.cabinet={id:'Kitchen/Counter return',axis:'x',role:'top'};
 // Desk alcove + skylight: photos 006/018 show a built-in desk right of the slider, opposite the fireplace, under a skylight.
 const D=group(G0,'Desk alcove');
 cabinetBack(D,'Built-in desk top',7.6,.18,19.7,4.6,2.45,MAT.oak,'photo:006/018 + owner:BRIEF-v4#17','counters').userData.cabinet={id:'Desk alcove/Desk drawer pedestal',axis:'x',role:'linkedTop'};
 cabinetBack(D,'Desk drawer pedestal',1.6,2.3,19.8,1.5,1.15,MAT.cabinet,'photo:006','cabinets');
 put(D,'Skylight well',4.5,.6,2.4,4.6,9.75,Math.min(20.8,back-1.2-1/12),MAT.plaster,'photo:006 + owner:BRIEF-v4#17');
 put(D,'Skylight glazing',4.2,.06,2.1,4.6,9.48,Math.min(20.8,back-1.2-1/12),MAT.sky,'photo:006 + owner:BRIEF-v4#17');
 // Fireplace: FPG front projection x3.4-11.6 + photo 016 (low rectangular firebox in a dark wall, TV above).
 const F=group(G0,'Fireplace wall');
 // Interior finishes project from the room-side face of the traced exterior wall.
 const {outline,facadeDepths}=plan.floors[0];
 const [a,b]=outline.slice(2,4), center=(a[0]+b[0])/2;
 // Anchor the flat backing to the adjoining room-side return, not the
 // exterior face of the deeper jog. Mount details forward of that backing.
 const datum=facadeDepths[4]-outline[4][1];
 const face=datum+.25, evidence='FPG 7B/7C + P05/P20/P27/P30/P35';
 put(F,'Dark fireplace wall',b[0]-a[0],9.8,.25,center,4.9,datum+.125,MAT.fireWall,evidence);
 put(F,'Low firebox',4.2,1.1,.10,center,1.6,face+.055,MAT.fire,evidence);
 for(const dx of [-2.22,2.22])put(F,'Firebox surround jamb',.24,1.58,.12,center+dx,1.6,face+.07,MAT.fireSteel,evidence);
 for(const dy of [-.67,.67])put(F,'Firebox surround rail',4.20,.24,.12,center,1.6+dy,face+.07,MAT.fireSteel,evidence);
 put(F,'Hearth ledge',b[0]-a[0],.18,.78,center,.09,face+.3,MAT.fireWall,evidence);
 put(F,'TV above fireplace',4.6,2.6,.12,center,5.0,face+.07,MAT.screen,evidence);
 // Powder bath (FPG toilet + vanity between partitions 4C and BA).
 const P=group(G0,'Powder bath');
 detail(put(P,'Toilet bowl',1.4,1.3,2.0,31.2,.65,7.6,MAT.porcelain,'fpg:toilet (31.2,7.4)'),'toilet');
 put(P,'Toilet tank',1.6,1.2,.7,31.2,1.8,6.55,MAT.porcelain,'fpg:toilet');
 put(P,'Vanity',3.0,2.8,1.8,31.2,1.4,13.8,MAT.cabinet,'fpg:vanity (31.2,13.8)','cabinets');
 detail(put(P,'Basin',1.5,.35,1.1,31.2,2.95,13.7,MAT.porcelain,'fpg:basin'),'basin');
 // Coat closet (owner #16) = the FPG nook x33.3-35.9, d5.2-9.0.
 const C=group(G0,'Coat closet');
 put(C,'Closet shelf',1.2,.08,3.4,34.0,5.6,7.1,MAT.cabinet,'owner:BRIEF-v4#16 + fpg nook');
 put(C,'Closet rod',.08,.08,3.4,34.3,5.3,7.1,MAT.steel,'owner:BRIEF-v4#16');
 // Ground bedroom bath (FPG: shower, toilet, vanity) + closet in the bath (owner #15).
 const B=group(G0,'Ground bedroom bath');
 detail(fixture(B,'groundShower','Shower pan',.25,0,MAT.porcelain),'shower',{drop:10,square:true,photo:'P07'});
 put(B,'Shower glass',4.9,7,.06,56.7,3.5,12.45,MAT.clearShower,'fpg:jamb line d12.25-12.67');
 const bathToiletShift=Math.max(0,59.3-(plan.floors[0].outline[5][0]-plan.floors[0].facadeDepths[5]-1/12));
 detail(put(B,'Toilet bowl',2.0,1.3,1.4,58.2-bathToiletShift,.65,11.1,MAT.porcelain,'fpg:toilet (57.9,11.1)'),'toilet');
 put(B,'Toilet tank',.7,1.2,1.6,58.95-bathToiletShift,1.8,11.1,MAT.porcelain,'fpg:toilet');
 sourced(B,'Vanity',1.9,2.8,3.8,58.2,1.4,7.8,[MAT.vanity,MAT.vanity,MAT.vanityTop,MAT.vanity,MAT.vanity,MAT.vanity],'fpg:vanity (58.2,7.8)','cabinets');
 detail(put(B,'Basin',1.1,.35,1.4,58.2,2.95,8.4,MAT.porcelain,'fpg:basin'),'basin',{axis:'x',side:1});
 put(B,'Bath closet shelving',4.4,7,1.8,56.8,3.5,1.7,MAT.cabinet,'owner:BRIEF-v4#15','cabinets');

 // Each pair of consecutive measured nosings bounds one tread.
 const ST=group(levels[0],'Two-flight stair'), {lower,upper,landing,landingSource}=plan.stair;
 // The upper floor is the final riser, not an extra tread inside the hole.
 const rise=FF2/(lower.length+upper.length);
 function flight(rows, level, label){
  rows.slice(0,-1).forEach(({ends:[[x,z],[X]],source},i)=>{
   const next=rows[i+1];
   const Z=next.ends[0][1],top=(level+i)*rise;
   const tread=put(ST,label,X-x,rise,Math.abs(Z-z),(x+X)/2,top-rise/2,-(z+Z)/2,MAT.tread,`fpg:${source}/${next.source}`);
   tread.userData.stairTread=true;
   tread.userData.renderNosingSide=Math.sign(Z-z);
  });
 }
 flight(lower,1,'Lower flight tread');
 const [x,z,X,Z]=landing, yLanding=lower.length*rise;
 put(ST,'Landing',X-x,rise,Z-z,(x+X)/2,yLanding-rise/2,-(z+Z)/2,MAT.tread,`fpg:${landingSource.join('/')}`).userData.stairLanding=true;
 flight(upper,lower.length+1,'Upper flight tread');

 // ---- Upper floor (y = FF2) ----------------------------------------------
 const y=FF2;
 const [dx,dz]=plan.registration.applied.shiftIn.map(v=>v*plan.feetPerUnit);
 const upperFixtures=group(G1,'Upper fixtures');upperFixtures.position.set(dx,0,dz);
 const WB=group(G1,'West bath (primary)');
 detail(fixture(WB,'primaryTub','Freestanding tub',1.9,y,MAT.porcelain),'tub');
 detail(fixture(WB,'primaryShower','Shower pan',.25,y,MAT.porcelain),'shower',{drop:upperCeiling,photo:'P08'});
 const [sx,sz,,sZ]=bounds('primaryShower');
 put(WB,'Shower glass',.06,7,sZ-sz,sx,y+3.5,-(sz+sZ)/2,MAT.glass,'fpg:8B9');
 detail(fixture(WB,'primaryToilet','Toilet bowl',1.3,y,MAT.porcelain),'toilet');
 const [tx,tz,tX]=bounds('primaryToilet');
 put(WB,'Toilet tank',tX-tx,1.2,.7,(tx+tX)/2,y+1.8,-tz-.35,MAT.porcelain,'fpg:81A/81B');
 fixture(WB,'primaryVanity','Vanity',2.8,y,MAT.cabinet,'cabinets');
 detail(put(WB,'Basin',1.08,.35,1.5,16.46,y+2.95,6.26,MAT.porcelain,'fpg:86B/86C/86D'),'basin',{axis:'x',side:1});
 const EB=group(G1,'East bath');
 detail(fixture(EB,'eastTub','Tub',1.8,y,MAT.porcelain),'tub',{alcove:true});
 const [ex,,eX,eZ]=bounds('eastTub');
 put(EB,'Shower glass over tub',eX-ex,6,.06,(ex+eX)/2,y+4.8,-eZ,MAT.glass,'fpg:A70 + owner:BRIEF-v4#23');
 detail(fixture(EB,'eastToilet','Toilet bowl',1.3,y,MAT.porcelain),'toilet');
 const [,etz,etX,etZ]=bounds('eastToilet');
 put(EB,'Toilet tank',.7,1.2,etZ-etz,etX-.35,y+1.8,-(etz+etZ)/2,MAT.porcelain,'fpg:B21/B22');
 preserveFinish(fixture(EB,'eastVanity','Vanity',2.8,y,[MAT.vanity,MAT.vanity,MAT.vanityTop,MAT.vanity,MAT.vanity,MAT.vanity],'cabinets'));
 detail(put(EB,'Basin',1.1,.35,1.5,58,y+2.95,8.7,MAT.porcelain,'fpg:AA9/AAD'),'basin',{axis:'x',side:1});
 const L=group(G1,'Laundry closet');
 fixture(L,'laundry','Washer',3.2,y,MAT.porcelain);
 fixture(L,'laundry','Dryer',3.2,y+3.2,MAT.porcelain);
 const PB=group(G1,'Primary bedroom · registered built-in');
 const builtin=fixture(PB,'primaryBuiltin','Blocky built-in',6.5,y,MAT.oak,'cabinets');
 builtin.userData.src+=' + owner:BRIEF-v4#22 (height provisional)';
 const desk=group(upperFixtures,'Primary bedroom · built-in desk');
 const deskSource='P22: light top and dark support; owner:BRIEF-v4#22; placement and joinery provisional';
 desk.userData={editObject:true,src:deskSource};
 const primary=rooms.floors[1].rooms.find(r=>r.nameSource?.includes('primary suite'));
 const width=4.5,depth=2,underside=2.3,thickness=.16;
 const [deskX,deskZ]=fitFixture(primary.poly,2.4+dx,-9.2+dz,width,depth);
 const xDesk=deskX-dx,dDesk=dz-deskZ;
 put(desk,'Desk top',width,thickness,depth,xDesk,y+underside+thickness/2,dDesk,MAT.porcelain,deskSource,'counters');
 // Keep the knee space open. End panels seat on the floor; the rear
 // stretcher is captured between them rather than drawn through them.
 const panel=.18,inset=.10;
 for(const side of [-1,1])
  put(desk,'Desk base',panel,underside,depth-2*inset,xDesk+side*(width/2-inset-panel/2),y+underside/2,dDesk,MAT.dark,deskSource);
 put(desk,'Desk rear stretcher',width-2*(inset+panel),.20,panel,xDesk,y+underside-.10,dDesk+depth/2-inset-panel/2,MAT.dark,deskSource);
 const LV=group(upperFixtures,'Upstairs living');
 const upperBack=-(plan.floors[1].outline[8][1]+plan.floors[1].facadeDepths[8]-dz),front=7.5;
 modules(put(LV,'Built-in cabinet run',2.1,3.0,upperBack-front,38.1,y+1.5,(front+upperBack)/2,MAT.cabinet,'fpg:central built-in run (38.1,11.3)','cabinets'),'base','x');
 return out;
}
