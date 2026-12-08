import * as T from 'three';
import {createHouse,entryWindows,plan} from '../model.js';

export function check(){
 const scene=new T.Group(), {roof,car,site,levels}=createHouse(scene);
 scene.updateMatrixWorld(true);
 const ray=new T.Raycaster(), down=new T.Vector3(0,-1,0);
 const cast=(x,z,objects)=>{ray.set(new T.Vector3(x,60,z),down);return ray.intersectObjects(objects,true)[0]?.object;};
 function inside(x,z,p){return p.reduce((hit,[a,b],i)=>{const [c,d]=p[(i+1)%p.length];return (b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a?!hit:hit;},false);}
 const floors=plan.floors.map(({outline})=>{
  let hits=0,samples=0;
  for(let x=-.23;x<74;x+=.5)for(let z=-28.13;z<4.5;z+=.5)if(inside(x,z,outline)){
   samples++;if(cast(x,z,[roof,car])?.userData.roofSurface || cast(x,z,[roof])?.name==='Drainage roof')hits++;
  }
  return {hits,samples};
 });
 const openingCounts={};let built=0;
 for(const level of levels)level.traverse(o=>{if(o.userData.openingId){openingCounts[o.userData.facade]=(openingCounts[o.userData.facade]||0)+1;built++;}});
 const expected={};for(const f of plan.floors)for(const list of Object.values(f.openings))for(const o of list)if(o.facade)expected[o.facade]=(expected[o.facade]||0)+1;
 for(const o of entryWindows)expected[o.facade]=(expected[o.facade]||0)+1;
 const driveSurfaces=[];for(const group of [site,car])group.traverse(o=>{if(o.userData.driveSurface)driveSurfaces.push(o);});
 let drivewayHits=0;
 const zs=Array.from({length:61},(_,i)=>-.25+i*.3);
 for(const z of zs){const m=cast(71,z,driveSurfaces);if(['driveway','street','carport'].includes(m?.userData.driveSurface))drivewayHits++;}
 const first=cast(71,zs[0],driveSurfaces)?.userData.driveSurface,last=cast(71,zs.at(-1),driveSurfaces)?.userData.driveSurface;
 const featureNames=['Black entry step','Exposed carport joist','Gray carport wall','Northwest corner support','Stepped concrete walk','Projecting white stucco fireplace','Upper projecting soffit','Chain-link mesh','Masonry mailbox wall','Courtyard string lights','Neighbor tree'];
 const missing=featureNames.filter(name=>!scene.getObjectByName(name));
 const carMeshes=[];car.traverse(o=>{if(o.isMesh)carMeshes.push(o);});
 const northOpen=!carMeshes.some(o=>o.name==='Privacy fence panel'||o.name==='Horizontal slat'||(o.geometry.type==='BoxGeometry'&&o.geometry.parameters.height>3&&o.geometry.parameters.depth>8));
 const upperMaterials=new Set();levels[1].traverse(o=>{if(o.userData.surface==='exterior')upperMaterials.add(o.material);});
 const materialNames=[...upperMaterials].map(m=>m.name).sort();
 const blueOpaque=[];scene.traverse(o=>{if(o.userData.surface!=='exterior')return;const {r,g,b}=o.material.color;if(b>r*1.12&&b>g*1.08)blueOpaque.push(o.name);});
 return {northOpen:{pass:northOpen},upperMaterials:{pass:materialNames.join('|')==='black wood|white stucco',materialNames},noBlueExterior:{pass:!blueOpaque.length,blueOpaque},photoFeatures:{pass:!missing.length,missing},roof:{pass:floors.every(r=>r.hits===r.samples),floors},openings:{pass:built>0&&Object.keys({...openingCounts,...expected}).every(k=>openingCounts[k]===expected[k]),built,openingCounts,expected},driveway:{pass:drivewayHits===zs.length&&first==='carport'&&last==='street',hits:drivewayHits,samples:zs.length,first,last}};
}
