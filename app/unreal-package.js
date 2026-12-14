import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {strToU8, zipSync} from 'three/addons/libs/fflate.module.js';
import {unrealFiles} from './unreal-files.js';
import {prepareRenderAssets} from './render-assets.js';

export async function exportGLB(root, design, prune, {realistic=false}={}) {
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
    if(realistic)release=await prepareRenderAssets(model);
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
