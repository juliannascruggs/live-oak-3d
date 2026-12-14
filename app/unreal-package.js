import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {strToU8, zipSync} from 'three/addons/libs/fflate.module.js';
import {unrealFiles} from './unreal-files.js';
import {prepareRenderAssets} from './render-assets.js';
import {Object3D} from 'three';
import {fitFixture} from './fixture-placement.js';

function markHallLighting(model, rooms, floorY) {
  for (const room of rooms.filter(r=>/^(hall(?:way)?|corridor|circulation)(?:\s|$)/i.test(r.name))) {
    if (!room.src) continue;
    const xs=room.poly.map(p=>p[0]),zs=room.poly.map(p=>p[1]);
    const minX=Math.min(...xs),maxX=Math.max(...xs),minZ=Math.min(...zs),maxZ=Math.max(...zs);
    const alongX=maxX-minX>=maxZ-minZ;
    const count=Math.max(1,Math.ceil(Math.max(maxX-minX,maxZ-minZ)/8));
    const spots=new Set();
    for(let i=0;i<count;i++) {
      const t=(i+.5)/count;
      let point;
      try {point=fitFixture(room.poly,minX+(maxX-minX)*(alongX?t:.5),minZ+(maxZ-minZ)*(alongX?.5:t),.35,.35,.45);}
      catch {continue;}
      const [x,z]=point, key=point.map(Math.round).join(',');
      if(spots.has(key))continue;
      spots.add(key);
      const mark=new Object3D();mark.name='Hall lighting anchor';
      mark.position.set(x,floorY(room.level)+5,z);
      mark.userData={bakeHallLumens:1000,src:room.src,lighting:'Inferred ceiling light; bake only'};
      model.add(mark);
    }
  }
}

export async function exportGLB(root, design, prune, {realistic=false, rooms=[], floorY=()=>0, outlines=[]}={}) {
  const model=root.clone(true);
  prune?.(root,model);
  model.scale.multiplyScalar(.3048);
  model.userData={...model.userData,sourceUnits:'feet',exportUnits:'meters',designVersion:design.version,house:design.house,
    finishes:design.finishes,scopedFinishes:design.scoped,cabinets:design.cabinets};
  const objects=new Map(design.objects.map(o=>[o.id,o]));
  const materials=new Map(), names=new Set();
  model.traverse(node=>{
    const item=objects.get(node.userData.objectId);
    if(item)node.userData={...node.userData,type:item.type,label:item.label,dimensionsInches:[item.w,item.d,item.h],
      ...(item.replaces?{replaces:item.replaces}:{}),...(item.productUrl?{productUrl:item.productUrl}:{}),
      ...(item.finish?.productUrl?{finishProductUrl:item.finish.productUrl}:{})};
    if(!node.material)return;
    const rename=(m,index)=>{
      const face=node.userData.finishFaces?.find(f=>node.geometry.groups?.find(g=>g.start===f.start)?.materialIndex===index);
      const surface=node.userData.surface;
      const scoped=node.userData.designFinish??face;
      const spec=scoped?.productUrl?scoped:null;
      const link=item?.productUrl||spec?.productUrl;
      const byLink=materials.get(m)??new Map(); materials.set(m,byLink);
      const key=link||'';
      if(!byLink.has(key)) {
        const clone=m.clone();
        const base=m.name||(surface?`${surface} · ${m.color?'#'+m.color.getHexString():'texture'}`:node.name||node.userData.kind||'Material');
        let name=base;
        for(let i=2;names.has(name);i++)name=`${base} ${i}`;
        names.add(name);clone.name=name;
        if(link)clone.userData.productUrl=link;
        byLink.set(key,clone);
      }
      return byLink.get(key);
    };
    node.material=Array.isArray(node.material)?node.material.map(rename):rename(node.material,0);
  });
  let release;
  try{
    if(realistic){
      markHallLighting(model,rooms,floorY);
      release=await prepareRenderAssets(model,outlines);
    }
    return await new GLTFExporter().parseAsync(model,{binary:true,onlyVisible:false,trs:true});
  }finally{release?.();for(const group of materials.values())for(const mat of group.values())mat.dispose();}
}

export async function unrealZip(root, design, prune, playerStartFeet, labels=[]) {
  const manifest={version:1,scene:'design.glb',units:'meters',playerStartFeet};
  const bytes=await exportGLB(root,design,prune);
  return zipSync({
    'design.glb':new Uint8Array(bytes),
    'manifest.json':strToU8(JSON.stringify(manifest,null,2)),
    'design.json':strToU8(JSON.stringify({...design,requests:[]},null,2)),
    ...(labels.length?{'app/data/labels.jsonl':strToU8(labels.map(r=>JSON.stringify({house:design.house,...r})).join('\n')+'\n')}:{}),
    ...Object.fromEntries(Object.entries(unrealFiles).map(([name,text])=>[name,strToU8(text)]))
  },{level:0});
}
