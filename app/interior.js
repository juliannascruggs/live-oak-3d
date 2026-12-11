// Interior fit-out generated from the Floor Plan Graphics (FPG) as-built plan.
// Plan coordinates: x = feet along the Bouldin facade, d = feet of depth from the
// front face (scene z = -d). Every object records its source in userData.src:
// 'fpg:...' = read from the measured plan, 'photo:...' = listing photo,
// 'owner:BRIEF-v4#N' = Julianna's correction (logged in pipeline/overrides/liveoak.json).
import * as T from 'three';
import plan from './plan-data.js';

const m=(c,p={})=>new T.MeshStandardMaterial({color:c,roughness:.7,...p});
const MAT={
 porcelain:m('#f4f3ef',{roughness:.25}), cabinet:m('#e9e6de'), counter:m('#f0e8db',{roughness:.35}),
 oak:m('#a97343'), dark:m('#2b2c2b'), steel:m('#9ea3a3',{metalness:.6,roughness:.3}),
 door:m('#f1efe9'), glass:m('#bcd3d0',{transparent:true,opacity:.35,depthWrite:false}),
 tread:m('#b38a5e'), plaster:m('#eeebe4'), sky:m('#dfeef5',{emissive:'#9fc3d6',emissiveIntensity:.35}),
 fire:m('#141414'), screen:m('#0d0f10',{roughness:.2})};

export function buildInterior(levels,{box,group},{FF2}){
 const out=[];
 const put=(g,name,w,h,dd,x,y,d,mat,src,finish)=>{const b=box(g,name,w,h,dd,x,y,-d,mat,finish);b.userData.src=src;out.push(b);return b;};
 const G0=group(levels[0],'Interior fit-out · ground'), G1=group(levels[1],'Interior fit-out · upper');

 // The same measured span cuts the wall and locates its closed leaf.
 plan.floors.forEach((f,i)=>{
  const y=i?FF2:0, g=i?G1:G0;
  for(const door of f.doors){
   const {wall,source,startIn,widthIn,headIn,angle}=door;
   const {ends:[a,b]}=f.interior.find(w=>w.handle===wall);
   const gWall=group(g,`Door · ${source.join('/')}`);
   gWall.position.set(a[0],y,a[1]);gWall.rotation.y=-Math.atan2(b[1]-a[1],b[0]-a[0]);
   const hinge=group(gWall,'Door hinge');hinge.position.x=startIn/12;hinge.rotation.y=angle;
   const w=widthIn/12,h=headIn/12;
   const leaf=box(hinge,`Door leaf · ${source.join('/')}`,w-.08,h-.06,.125,w/2,h/2,0,MAT.door);
   leaf.userData={src:`fpg:${source.join('/')}`,doorLeaf:true};out.push(leaf);
   box(hinge,'Door handle',.1,.1,.3,w-.25,3.1,0,MAT.steel).userData.src=leaf.userData.src;
  }
 });

 // ---- Ground floor -------------------------------------------------------
 // Kitchen: FPG back run (fridge "R", range), island with sink; photo 011 confirms island parallel to the back run.
 const K=group(G0,'Kitchen');
 put(K,'Tall pantry cabinet',2.3,8,2.6,9.65,4,20.5,MAT.cabinet,'fpg:40C/41B box x8.5-10.8','cabinets');
 put(K,'Refrigerator',3.0,6.9,2.6,12.3,3.45,20.5,MAT.steel,'fpg:R symbol (12.2,20.4)');
 put(K,'Back base cabinets',12.7,2.9,2.6,20.25,1.45,20.5,MAT.cabinet,'fpg:back run x13.9-26.6','cabinets');
 put(K,'Back counter',12.7,.15,2.75,20.25,2.97,20.5,MAT.counter,'fpg:back run','counters');
 put(K,'Range',2.5,.12,2.1,20.4,3.08,20.3,MAT.dark,'fpg:range (20.4,20.1)');
 put(K,'Upper cabinets',8,2.5,1.1,22.4,6.6,21.3,MAT.cabinet,'photo:011/013','cabinets');
 put(K,'Island base',9.5,2.9,3.5,19.2,1.45,14.0,MAT.cabinet,'fpg:island (19.2,14.0) + photo:011','cabinets');
 put(K,'Island counter',9.8,.15,3.8,19.2,2.97,14.0,MAT.counter,'fpg:island','counters');
 put(K,'Island sink',2.4,.05,1.5,20.1,3.06,14.4,MAT.steel,'fpg:island sink (20.1,14.6)');
 put(K,'Counter return',2.6,2.9,9.4,27.9,1.45,14.5,MAT.cabinet,'fpg:481 line = cabinet face x26.6-29.2','cabinets');
 put(K,'Counter return top',2.75,.15,9.5,27.9,2.97,14.5,MAT.counter,'fpg:counter return','counters');
 // Desk alcove + skylight: photos 006/018 show a built-in desk right of the slider, opposite the fireplace, under a skylight.
 const D=group(G0,'Desk alcove');
 put(D,'Built-in desk top',7.6,.18,2.4,4.6,2.45,20.9,MAT.oak,'photo:006/018 + owner:BRIEF-v4#17','counters');
 put(D,'Desk drawer pedestal',1.6,2.3,2.2,1.5,1.15,20.9,MAT.cabinet,'photo:006','cabinets');
 put(D,'Skylight well',4.5,.6,2.4,4.6,9.75,20.8,MAT.plaster,'photo:006 + owner:BRIEF-v4#17');
 put(D,'Skylight glazing',4.2,.06,2.1,4.6,9.48,20.8,MAT.sky,'photo:006 + owner:BRIEF-v4#17');
 // Fireplace: FPG front projection x3.4-11.6 + photo 016 (low rectangular firebox in a dark wall, TV above).
 const F=group(G0,'Fireplace wall');
 put(F,'Dark fireplace wall',8.0,9.8,.25,7.5,4.9,.85,MAT.dark,'fpg:fireplace insert (7.5,1.4) + photo:016');
 put(F,'Low firebox',4.2,1.1,.1,7.5,1.6,1.02,MAT.fire,'photo:016 + owner:BRIEF-v4#17');
 put(F,'Hearth ledge',8.0,.5,1.0,7.5,.25,1.45,MAT.plaster,'photo:016');
 put(F,'TV above fireplace',4.6,2.6,.12,7.5,5.0,1.04,MAT.screen,'owner:BRIEF-v4#17');
 // Powder bath (FPG toilet + vanity between partitions 4C and BA).
 const P=group(G0,'Powder bath');
 put(P,'Toilet bowl',1.4,1.3,2.0,31.2,.65,7.6,MAT.porcelain,'fpg:toilet (31.2,7.4)');
 put(P,'Toilet tank',1.6,1.2,.7,31.2,1.8,6.55,MAT.porcelain,'fpg:toilet');
 put(P,'Vanity',3.0,2.8,1.8,31.2,1.4,13.8,MAT.cabinet,'fpg:vanity (31.2,13.8)','cabinets');
 put(P,'Basin',1.5,.35,1.1,31.2,2.95,13.7,MAT.porcelain,'fpg:basin');
 // Coat closet (owner #16) = the FPG nook x33.3-35.9, d5.2-9.0.
 const C=group(G0,'Coat closet');
 put(C,'Closet shelf',1.2,.08,3.4,34.0,5.6,7.1,MAT.cabinet,'owner:BRIEF-v4#16 + fpg nook');
 put(C,'Closet rod',.08,.08,3.4,34.3,5.3,7.1,MAT.steel,'owner:BRIEF-v4#16');
 // Ground bedroom bath (FPG: shower, toilet, vanity) + closet in the bath (owner #15).
 const B=group(G0,'Ground bedroom bath');
 put(B,'Shower pan',4.9,.25,2.4,56.7,.13,13.6,MAT.porcelain,'fpg:shower (56.7,13.8)');
 put(B,'Shower glass',4.9,7,.06,56.7,3.5,12.45,MAT.glass,'fpg:jamb line d12.25-12.67');
 put(B,'Toilet bowl',2.0,1.3,1.4,58.2,.65,11.1,MAT.porcelain,'fpg:toilet (57.9,11.1)');
 put(B,'Toilet tank',.7,1.2,1.6,58.95,1.8,11.1,MAT.porcelain,'fpg:toilet');
 put(B,'Vanity',1.9,2.8,3.8,58.2,1.4,7.8,MAT.cabinet,'fpg:vanity (58.2,7.8)','cabinets');
 put(B,'Basin',1.1,.35,1.4,58.2,2.95,8.4,MAT.porcelain,'fpg:basin');
 put(B,'Bath closet shelving',4.4,7,1.8,56.8,3.5,1.7,MAT.cabinet,'owner:BRIEF-v4#15','cabinets');

 // Each pair of consecutive measured nosings bounds one tread.
 const ST=group(levels[0],'Two-flight stair'), {lower,upper,landing,landingSource}=plan.stair;
 // The upper floor is the final riser, not an extra tread inside the hole.
 const rise=FF2/(lower.length+upper.length);
 function flight(rows, level, label){
  rows.slice(0,-1).forEach(({ends:[[x,z],[X]],source},i)=>{
   const next=rows[i+1], Z=next.ends[0][1],top=(level+i)*rise;
   const tread=put(ST,label,X-x,rise,Math.abs(Z-z),(x+X)/2,top-rise/2,-(z+Z)/2,MAT.tread,`fpg:${source}/${next.source}`);
   tread.userData.stairTread=true;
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
 const WB=group(upperFixtures,'West bath (primary)');
 put(WB,'Freestanding tub',2.4,1.9,5.2,14.2,y+.95,12.3,MAT.porcelain,'fpg:tub (14.2,12.3)');
 put(WB,'Shower pan',4.3,.25,2.8,19.2,y+.13,13.7,MAT.porcelain,'fpg:shower (19.2,13.7)');
 put(WB,'Shower glass',.06,7,2.8,17.05,y+3.5,13.7,MAT.glass,'fpg:shower');
 put(WB,'Toilet bowl',1.4,1.3,2.0,14.2,y+.65,7.9,MAT.porcelain,'fpg:toilet (14.2,7.7)');
 put(WB,'Toilet tank',1.6,1.2,.7,14.2,y+1.8,6.9,MAT.porcelain,'fpg:toilet');
 put(WB,'Vanity',2.1,2.8,5.2,20.2,y+1.4,6.3,MAT.cabinet,'fpg:vanity (20.3,6.3)','cabinets');
 put(WB,'Basin',1.2,.35,1.5,20.1,y+2.95,6.4,MAT.porcelain,'fpg:basin');
 const EB=group(upperFixtures,'East bath');
 put(EB,'Tub',4.5,1.8,2.1,60.3,y+.9,13.9,MAT.porcelain,'fpg:tub (60.3,13.8)');
 put(EB,'Shower glass over tub',2.2,6,.06,59.2,y+4.8,12.8,MAT.glass,'owner:BRIEF-v4#23 (tub + shower)');
 put(EB,'Toilet bowl',2.0,1.3,1.4,61.4,y+.65,11.4,MAT.porcelain,'fpg:toilet (61.5,11.4)');
 put(EB,'Toilet tank',.7,1.2,1.6,62.4,y+1.8,11.4,MAT.porcelain,'fpg:toilet');
 put(EB,'Vanity',1.8,2.8,5.1,61.6,y+1.4,7.6,MAT.cabinet,'fpg:vanity (61.6,7.6)','cabinets');
 put(EB,'Basin',1.1,.35,1.5,61.5,y+2.95,8.9,MAT.porcelain,'fpg:basin');
 const L=group(upperFixtures,'Laundry closet');
 put(L,'Dryer',2.2,3.2,2.3,23.0,y+1.6,4.9,MAT.porcelain,'owner:BRIEF-v4#21 (position beside FPG door, inferred)');
 put(L,'Washer',2.2,3.2,2.3,25.3,y+1.6,4.9,MAT.porcelain,'fpg:appliance square (27.6,4.8) + owner:BRIEF-v4#21');
 put(L,'Laundry shelf',4.8,.1,1.2,24.2,y+5.4,4.4,MAT.cabinet,'owner:BRIEF-v4#21');
 const PB=group(upperFixtures,'Primary bedroom');
 put(PB,'Blocky built-in',3.4,6.5,3.1,13.2,y+3.25,-1.7,MAT.oak,'fpg:X-marked box (13.2,-1.7) + owner:BRIEF-v4#22','cabinets');
 put(PB,'Desk top',4.5,.18,2.0,2.4,y+2.45,9.2,MAT.oak,'owner:BRIEF-v4#22 (position inferred)','counters');
 put(PB,'Desk base',4.3,2.3,1.8,2.4,y+1.15,9.2,MAT.dark,'owner:BRIEF-v4#22');
 const LV=group(upperFixtures,'Upstairs living');
 put(LV,'Built-in cabinet run',2.1,3.0,7.6,38.1,y+1.5,11.3,MAT.cabinet,'fpg:central built-in run (38.1,11.3)','cabinets');
 return out;
}
