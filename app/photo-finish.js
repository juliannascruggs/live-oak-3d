// Apply only to existing material slots. No mesh, geometry, or edit operations.
const roughness={paint:.65,wood:.69,concrete:.82,masonry:.86,tile:.47,stone:.42,metal:.46};
export function applyPhotoFinishes(root, table, targets, preserve=()=>{}) {
 const counts={}, cache=new Map();
 if(table?.version!==1||!table.finishes)return counts;
 root.traverse(mesh=>{
  if(!mesh.isMesh)return;
  const array=Array.isArray(mesh.material), before=array?mesh.material:[mesh.material], next=before.slice();
  let changed=false;
  for(const [target,slots] of targets(mesh,before)){
   if(!Object.hasOwn(table.finishes,target))continue;
   const {color,family}=table.finishes[target]??{};
   if(typeof color!=='string'||!/^#[\da-f]{6}$/i.test(color)||!Object.hasOwn(roughness,family))continue;
   let applied=false;
   for(const i of slots){
    const base=before[i];if(!base?.color||base.transparent)continue;
    const key=`${base.uuid}:${target}`;
    if(!cache.has(key)){
     const mat=base.clone();
     mat.color.set(color);mat.map=null;mat.normalMap=null;mat.roughnessMap=null;
     mat.roughness=roughness[family];mat.name=`Photo finish · ${family}`;
     mat.userData={...mat.userData,photoFinish:target};cache.set(key,mat);
    }
    next[i]=cache.get(key);applied=true;
   }
   if(applied){counts[target]=(counts[target]??0)+1;changed=true;}
  }
  if(changed){mesh.material=array?next:next[0];preserve(mesh);}
 });
 return counts;
}

export function generatedFinishTargets(m,materials){
 const d=m.userData, level=/^floor(\d+)$/.exec(m.parent?.name)?.[1];
 if(level===undefined)return [];
 if(d.kind==='floor'&&d.roomId&&!d.stair)return [[`floor.${level}.${d.roomId}`,[0]]];
 if(d.kind==='fixture'&&d.fixtureId)return [[`fixture.${level}.${d.fixtureId}`,[0]]];
 if(d.kind==='wall'&&d.exterior&&Number.isInteger(d.outerFace))return [['exterior.walls',[d.outerFace]]];
 if(['exterior-shell','upper-shell','story-band'].includes(d.kind))return [['exterior.walls',materials.map((_,i)=>i)]];
 return [];
}

// Legacy model adapter: names locate already-modeled parts, not finishes.
export function legacyFinishTargets(m,materials){
 const n=m.name,p=m.parent?.name, all=materials.map((_,i)=>i);
 const hit=(k,indices=all)=>[[k,indices]];
 if(p==='Kitchen'){
  if(/^(Tall pantry cabinet|Back base cabinets|Upper cabinets|Counter return)$/.test(n))return hit('kitchen.cabinets');
  if(/^Island (counter|waterfall end)$/.test(n))return hit('kitchen.island');
  if(n.startsWith('Diamond tile backsplash'))return hit('kitchen.backsplash');
 }
 if(n==='Floor slab'&&p==='Ground floor')return hit('floor.ground');
 if(n==='Inside finish'&&p==='Facade 10'&&m.parent.parent?.name==='Upper floor')return hit('bedroom.endwall');
 if(n==='Dark fireplace wall'||n==='Hearth ledge')return hit('fireplace.wall');
 if(/^Firebox surround (jamb|rail)$/.test(n))return hit('fireplace.trim');
 if(p==='Ground bedroom bath'&&n==='Vanity')return [['bath.vanity',[0,1,3,4,5]],['bath.top',[2]]];
 if(p?.startsWith('entry · ')&&/^(Vertical|Horizontal) frame$/.test(n))return hit('entry.frame');
 if(n==='Rectangular concrete patio')return hit('courtyard.paving');
 if(n==='Slab control joint')return hit('courtyard.joints');
 if(n==='Wood siding band below upper stucco'||m.userData.surface==='exterior'&&materials.some(a=>a.name==='black wood'))return hit('exterior.dark');
 if(m.userData.surface==='exterior'&&materials.some(a=>a.name==='muted blue-green exterior panel'))return hit('exterior.panel');
 if(n==='Carport fascia')return hit('carport.fascia');
 return [];
}

export async function fetchPhotoFinishes(url){
 try{const response=await fetch(url);return response.ok?await response.json():null;}
 catch{return null;}
}
