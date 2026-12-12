import * as T from 'three';

// Independent visual acceptance ranges, in scene feet. See photo-details.md.
export function check(root, verifiedPermitSlits=[]){
 root.updateMatrixWorld(true);
 const meshes=[];
 root.traverseVisible(o=>{if(o.isMesh)meshes.push(o);});
 const bounds=o=>new T.Box3().setFromObject(o);
 const named=n=>meshes.filter(o=>o.name===n);
 const face=(floor,n)=>root.getObjectByName(floor+' floor').getObjectByName('Facade '+n);
 const glass=face('Ground',5).children.find(o=>o.userData.openingId==='F1-W04-241')?.getObjectByName('Glazing');
 const step=named('Black entry step')[0], landing=named('Entry walkway landing')[0];
 const soffit=named('Carport soffit')[0], cans=named('Recessed carport light');
 const rear=named('Rear screen slat');
 const entryFace=face('Ground',5), upper=face('Upper',3), end=face('Upper',10);
 const panes=upper.children.filter(o=>o.userData.openingId).map(o=>o.getObjectByName('Glazing'));
 const endGlass=end.getObjectByName('Glazing'), endPane=endGlass?.geometry.parameters;
 const wood=upper.children.find(o=>o.userData.wallSolid)?.material.map?.image;
 const rgb=wood?[...wood.getContext('2d').getImageData(32,16,1,1).data].slice(0,3):[];
 const crowns=[...named('Flush stucco parapet'),...named('Upper projecting soffit')].map(o=>bounds(o).max.y);
 const endBand=named('Wood siding band below upper stucco')[0];
 const hood=named('Slim canopy over courtyard-side glazing')[0];
 const boards=named('Front fence board'), plinth=named('Front fence masonry plinth');
 const slit=entryFace.children.find(o=>o.userData.factId==='PHOTO-1-5-1');
 const slitPane=slit?.getObjectByName('Glazing');
 const u1=upper.children.find(o=>o.userData.openingId==='F2-W02-9')?.getObjectByName('Glazing');
 const slider=face('Ground',12).children.find(o=>o.userData.openingKind==='door')?.getObjectByName('Glazing');
 const canopy=entryFace.getObjectByName('Entry canopy');
 const leftJambIn=slitPane&&(slitPane.position.x-slitPane.geometry.parameters.width/2)*12;
 return {
  cornerSlit:{pass:!!(slitPane&&u1&&slider&&canopy&&
   (slit.userData.openingSource==='Permit plan' ? verifiedPermitSlits.includes(slit.userData.openingId) :
    slit.userData.openingSource==='photo-landmark'&&Math.abs(slitPane.geometry.parameters.width*12-20)<=.01)&&
   Math.abs(leftJambIn)<=3&&bounds(slitPane).max.x<bounds(u1).min.x&&
   slit.children.filter(o=>o.name==='Horizontal frame').length===2&&
   Math.abs(bounds(slitPane).max.y-bounds(canopy).min.y)<=.03&&
   bounds(slider).max.x-bounds(slider).min.x<.2&&bounds(slider).max.z<-.1),leftJambIn},
  smoothCarport:{pass:!!soffit&&bounds(soffit).max.x-bounds(soffit).min.x>21&&bounds(soffit).max.z-bounds(soffit).min.z>17&&!named('Exposed carport joist').length&&cans.length===2&&cans.every(m=>m.material.emissiveIntensity>0&&Math.abs(bounds(m).min.y-bounds(soffit).min.y)<.10)},
  realRearScreen:{pass:rear.length>=12&&rear.every(m=>bounds(m).max.z < -15.55&&m.userData.src)&&rear.some(m=>bounds(m).max.x-bounds(m).min.x>13&&bounds(m).max.x<81)},
  visibleDoorAndLowStep:{pass:!!glass&&glass.material[4].transparent&&glass.material[4].opacity>=.15&&glass.material[4].opacity<=.35&&!glass.material[4].depthWrite&&glass.parent.children.filter(m=>m.name==='Vertical frame').length===2&&entryFace.children.filter(o=>o.name.startsWith('entry ·')).length===1&&!!step&&step.geometry.parameters.depth<1.25&&step.geometry.parameters.height<=.22&&bounds(step).min.z<=.05&&Math.abs(bounds(step).max.y-bounds(landing).max.y)<=.20},
  threeCharcoalUpperSashes:{pass:panes.length===3&&panes.every(Boolean)&&new Set(panes.map(m=>m.position.x)).size===3&&rgb.length===3&&Math.max(...rgb)<=58&&rgb[0]-rgb[2]<=11,rgb},
  levelCreamRoofline:{pass:crowns.length===12&&Math.max(...crowns)-Math.min(...crowns)<.01&&!named('Thin dark coping').length,spreadIn:(Math.max(...crowns)-Math.min(...crowns))*12},
  liveOakEndDetail:{pass:!!endPane&&endPane.width/endPane.height>=1&&endPane.width/endPane.height<1.15&&!!endBand&&endBand.material.map.image.height===128&&endBand.userData.claddingModuleIn?.[1]<=8&&!hood&&!end.children.some(o=>o.isMesh&&!o.userData.wallSolid&&o.name!=='Inside finish'&&o.position.z>=0&&o.position.y<3.5)},
  framedFrontFence:{pass:boards.length>=35&&plinth.length>=1&&named('Masonry mailbox return').some(m=>bounds(m).max.x-bounds(m).min.x>1)&&Math.max(...boards.map(o=>bounds(o).max.x))>=10&&boards.every(o=>o.userData.src)&&!named('Privacy fence panel').length},
 };
}
