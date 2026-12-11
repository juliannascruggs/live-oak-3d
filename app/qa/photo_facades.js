// Photo 1–4 observations, tested on actual default-editor meshes. Depths
// are visual minimums in scene feet, not a surveyed elevation schedule.
export function check(root){
 const level=(name,n)=>root.getObjectByName(name).getObjectByName(`Facade ${n}`);
 const ground=n=>level('Ground floor',n), upper=n=>level('Upper floor',n);
 const solids=g=>g.children.filter(o=>o.userData.wallSolid);
 const openings=g=>g.children.filter(o=>o.userData.openingId);
 const sample=(g,x,y)=>solids(g).find(o=>Math.abs(o.position.x-x)<o.geometry.parameters.width/2&&Math.abs(o.position.y-y)<o.geometry.parameters.height/2);
 const pane=o=>o?.getObjectByName('Glazing');
 const count=(o,n)=>o?.children.filter(m=>m.name===n).length;
 const clear=o=>{const m=pane(o)?.material[4];return !!(m?.transparent&&m.opacity>.35&&m.opacity<.85&&m.color.g>.24&&m.roughness<.3);};
 const plank=sample(upper(3),12,4)?.material;
 const panel=sample(ground(5),16,4)?.material;
 const tex=(m,x,y)=>m?.map?.image.getContext('2d').getImageData(x,y,1,1).data.join(',');
 const [r,g,b]=(tex(panel,30,20)??'').split(',').map(Number);
 const shortFace=upper(10);
 const front=openings(upper(3)), short=openings(shortFace)[0], side=openings(upper(4))[0];
 const unverifiedPlate=shortFace.children.some(o=>o.isMesh&&!o.userData.wallSolid&&o.position.y<3.5&&o.position.z>=0&&o.name!=='Inside finish');
 const frame=(n,label,depth,height)=>{const face=upper(n), m=face.getObjectByName(label);return m?.material.name==='white stucco'&&m.geometry.parameters.depth>=depth&&m.geometry.parameters.height>=height&&m.position.z+m.geometry.parameters.depth/2>=depth-.05;};
 const leg=upper(4).getObjectByName('Inset frame return');
 const entryFace=ground(5);
 const entry=openings(entryFace).find(o=>o.name.startsWith('entry ·'));
 const patio=openings(entryFace).find(o=>o.userData.openingId==='V4-patio-window');
 const hood=entryFace.getObjectByName('Patio window canopy');
 const entryCanopy=entryFace.getObjectByName('Entry canopy');
 const entryPane=pane(entry);
 const entryFrame=entry?.children.find(o=>o.name==='Vertical frame');
 const coping=[];
 root.traverse(o=>{if(o.name==='Thin dark coping')coping.push(o);});
 const canopyNames=entryFace.children.filter(o=>/canopy|hood/i.test(o.name)).map(o=>o.name).sort();
 const base=ground(5).getObjectByName('Dark base trim');
 const step=ground(5).getObjectByName('Black entry step');
 const cross=openings(ground(12)).filter(o=>o.name.startsWith('slider ·'));
 const head=ground(12).getObjectByName('Wood siding band below upper stucco');
 const p=pane(short)?.geometry.parameters;
 return {
  photoPanelCladding:{pass:sample(ground(5),7,4)?.material.name==='white stucco'&&r+5<g&&b>=r&&b<=g&&tex(panel,0,16)!==tex(panel,0,80)&&sample(ground(5),26,4)?.material===panel&&sample(ground(6),2,4)?.material===panel},
  photoInsetFrame:{pass:leg?.material.name==='white stucco'&&leg.geometry.parameters.depth>=.7&&leg.geometry.parameters.height>=9&&coping.length===0&&plank?.name==='black wood'&&tex(plank,10,0)!==tex(plank,10,8)&&sample(upper(4),3,4)?.material===plank&&[3,4].every(n=>frame(n,'Upper projecting soffit',.70,.85)&&frame(n,'Overhang edge',.55,1.3))},
  photoUpperWindows:{pass:front.length===3&&pane(front[0])?.position.x<3&&front.every(o=>count(o,'Horizontal frame')===4&&clear(o)&&pane(o).position.y+pane(o).geometry.parameters.height/2<=8)&&clear(side)&&clear(short)&&count(short,'Vertical frame')===3&&p.width/p.height>=.90&&p.width/p.height<=1.15},
  photoEntry:{pass:clear(entry)&&count(entry,'Vertical frame')===2&&entryFrame?.geometry.parameters.width<=.09&&entryPane?.geometry.parameters.width>=2.9&&entryCanopy?.geometry.parameters.height>=.65&&pane(patio)?.geometry.parameters.height>=8.2&&hood?.geometry.parameters.height>=1&&hood.geometry.parameters.depth>=2&&hood.geometry.parameters.width<4.4&&hood.position.x===pane(patio).position.x},
  photoBaseAndExtras:{pass:!unverifiedPlate&&(!base||base.geometry.parameters.height<=.2)&&step?.geometry.parameters.height<=.35&&!ground(5).getObjectByName('Entry landing riser')&&openings(entryFace).length===4&&canopyNames.join('|')==='Entry canopy|Patio window canopy'&&root.getObjectByName('Entry walkway landing')?.geometry.parameters.width<=4.5},
  photoLiveOakGlazing:{pass:sample(ground(10),3,4)?.material.name==='black wood'&&sample(ground(12),3.5,4)?.material.name==='gray block'&&cross.length===2&&cross.every(o=>clear(o)&&count(o,'Vertical frame')>=3)&&head?.material.name==='black wood'&&(head.position.x-head.geometry.parameters.width/2)<=3.75},
 };
}
