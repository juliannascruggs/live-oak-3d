import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {skyPhoto} from './render-assets.js';
import {makeFloorReflections, showFloorReflections} from './baked-reflections.js';
import {MeshBasicMaterial, Color, Fog, CanvasTexture, SRGBColorSpace, EquirectangularReflectionMapping} from 'three';

const layers=new Set(['ground','upper','roof','site']);
function signature(value){
  if(Array.isArray(value)) return value.map(signature);
  if(value&&typeof value==='object')return Object.fromEntries(Object.keys(value).sort().map(k=>[k,signature(value[k])]));
  return value;
}
// Only render-affecting fields bind the snapshot; estimates and history don't.
const fields=['version','house','finishes','objects','scoped','cabinets','removed','surfaceOps','directEdits'];
const canonical = value=>JSON.stringify(signature(Object.fromEntries(fields.map(k=>[k,value[k]]))));
function daylight(){
  const c=document.createElement('canvas'); c.width=1024;c.height=512;
  const ctx=c.getContext('2d'), gradient=ctx.createLinearGradient(0,0,0,c.height);
  for(const [at,color] of [[0,'#537db1'],[.25,'#80add5'],[.48,'#cfdfeb'],[.51,'#c6d4db'],[1,'#a8aca0']])gradient.addColorStop(at,color);
  ctx.fillStyle=gradient;ctx.fillRect(0,0,c.width,c.height);
  const tex=new CanvasTexture(c);tex.colorSpace=SRGBColorSpace;tex.mapping=EquirectangularReflectionMapping;return tex;
}
function dispose(model){
  const tex=new Set();const mats=new Set();
  model.traverse(n=>{if(!n.isMesh)return;n.geometry.dispose();for(const m of [].concat(n.material)){mats.add(m);for(const value of Object.values(m))if(value?.isTexture)tex.add(value);}});
  for(const m of mats)m.dispose();for(const t of tex){t.dispose();t.image?.close?.();}
}
function checkContainer(bytes){
  if(bytes.byteLength<20)throw Error('This is not a baked model file.');
  const v=new DataView(bytes),n=v.getUint32(12,true);
  if(v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==bytes.byteLength||n>bytes.byteLength-20||v.getUint32(16,true)!==0x4e4f534a)throw Error('This is not a baked model file.');
  const j=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,n)));
  if([...j.images??[],...j.buffers??[]].some(row=>row.uri!==undefined))throw Error('The baked model must include all of its textures.');
  if(!j.extensionsUsed?.includes('KHR_materials_unlit'))throw Error('This file does not have baked lighting.');
}
export function wireBakedModel({$,scene,root,renderer,camera,snapshot,floor,status,onEnter}){
  const button=$('baked-view'), input=$('baked-file'), open=$('open-baked');
  let model,source,enabled=false,sky,background,fog,shadows,busy=false,planes=[];
  function visibility(){
    if(!enabled)return;
    if(source!==canonical(snapshot())){toggle(false);status('Design changed. Bake this design again to update the daylight view.');return;}
    for(const n of model.children){const l=n.userData.bakedLayer;if(l)n.visible=l==='roof'?floor()==='both':l==='upper'?floor()!=='ground':true;}
    if(planes.length)showFloorReflections(planes,camera);
  }
  function toggle(on){
    if(on===enabled)return;
    if(on){
      if(source!==canonical(snapshot())){status('This baked model belongs to a different design revision.');return;}
      onEnter();({background,fog}=scene);shadows=renderer.shadowMap.enabled;
      renderer.shadowMap.enabled=false;scene.background=sky??=daylight();scene.fog=new Fog(new Color('#c6d4db'),125,280);root.visible=false;scene.add(model);
      void skyPhoto().then(photo=>{photo.colorSpace=SRGBColorSpace;photo.mapping=EquirectangularReflectionMapping;sky=photo;if(enabled)scene.background=sky;}).catch(()=>{});
    }else{
      model.removeFromParent();scene.background=background;scene.fog=fog;root.visible=true;
      renderer.shadowMap.enabled=shadows;renderer.shadowMap.needsUpdate=true;
    }
    enabled=on;button.setAttribute('aria-pressed',String(on));visibility();
  }
  open.onclick=()=>input.click();
  button.onclick=()=>{toggle(!enabled);};
  async function load(file){
    if(!file||busy)return false;
    busy=true;open.disabled=true;status('Opening baked daylight model…');let candidate;
    try{
      if(file.size>150_000_000)throw Error('This baked model is larger than 150 MB.');
      const bytes=await file.arrayBuffer();checkContainer(bytes);
      const loaded=await new GLTFLoader().parseAsync(bytes,'');candidate=loaded.scene.children[0];
      if(loaded.scene.children.length!==1||!candidate?.userData.bakedSnapshot||!candidate.userData.bakeEngine)throw Error('Choose a baked model returned by the studio renderer.');
      const key=canonical(JSON.parse(candidate.userData.bakedSnapshot));
      if(key!==canonical(snapshot()))throw Error('This baked model belongs to a different design revision.');
      // glTF mesh primitives with different materials (e.g. glass) load as a Group.
      if(!candidate.children.length||!candidate.children.every(n=>layers.has(n.userData.bakedLayer)&&(n.isMesh||n.isGroup&&n.children.length&&n.children.every(p=>p.isMesh)))||!candidate.children.some(n=>n.userData.bakedLayer==='ground'&&n.isMesh))throw Error('The baked model is missing its walkable house layers.');
      candidate.traverse(n=>{if(!n.isMesh)return;for(const mat of [].concat(n.material)){
        if(mat instanceof MeshBasicMaterial)mat.toneMapped=false;
        else if(mat.transparent){mat.depthWrite=false;mat.opacity=Math.min(mat.opacity,.13);}
      }});
      if(enabled)toggle(false);
      for(const {ref} of planes){ref.removeFromParent();ref.geometry.dispose();ref.dispose();}
      if(model)dispose(model);
      model=candidate;source=key;candidate=null;
      // Build against unscaled GLB coordinates; then scale both together.
      planes=makeFloorReflections(model);
      model.scale.multiplyScalar(1/.3048);
      button.hidden=false;toggle(true);
      status('Baked daylight ready. Use Orbit or Walk around.');return true;
    }catch(e){if(candidate)dispose(candidate);status(e.message||'Could not open that baked model.');return false;}
    finally{busy=false;open.disabled=false;}
  }
  input.onchange=()=>{const f=input.files[0];input.value='';void load(f);};
  return {load,visibility,get enabled(){return enabled;}};
}
