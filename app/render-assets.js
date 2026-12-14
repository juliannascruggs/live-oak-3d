import {Box3, Color, SRGBColorSpace, RepeatWrapping, TextureLoader, Vector3} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const cache=new Map();
const url=name=>new URL('./data/render/'+name,document.baseURI).href;
function load(name,make){
  if(!cache.has(name))cache.set(name,make(url(name)).catch(e=>{cache.delete(name);throw e;}));
  return cache.get(name);
}
export const skyPhoto=()=>load('day-sky.jpg',u=>new TextureLoader().loadAsync(u));
const tree=dormant=>load(`tree-${dormant?'bare':'leafy'}.glb`,u=>new GLTFLoader().loadAsync(u));
const photo={
  'White oak': ['white_oak_veneer', [1,1]],
  'Marble': ['marble_01', [24/48,36/48]],
};
function texture(name,kind){
  return load(name+'_'+kind+'.jpg',u=>new TextureLoader().loadAsync(u)).then(source=>{
    const tex=source.clone();tex.wrapS=tex.wrapT=RepeatWrapping;tex.anisotropy=8;
    if(kind==='diff')tex.colorSpace=SRGBColorSpace;
    tex.needsUpdate=true;return tex;
  });
}

// Only the render snapshot changes. Placement, user edits, and the editor's
// approved look stay on the original scene. Assets are all embedded in its GLB.
export async function prepareRenderAssets(model){
  const trees=[], surfaces=[];
  model.traverse(node=>{
    if(node.userData.renderTree)trees.push(node);
    if(node.isMesh)surfaces.push(node);
  });
  const releases=[];
  const authored=new Map();
  const glazing=new Map();
  try {
    for(const node of trees){
      const {height,diameter,dormant,seed}=node.userData.renderTree;
      const replacement=(await tree(dormant)).scene.clone(true);
      const bounds=new Box3().setFromObject(replacement),size=bounds.getSize(new Vector3());
      if(Math.min(...size.toArray())<=0)throw Error('Render tree asset has unusable bounds.');
      // Source object origin is the trunk datum; put its lowest bark at grade.
      const width=diameter/Math.max(size.x,size.z);
      replacement.scale.set(width,height/size.y,width);
      replacement.position.y=-bounds.min.y*replacement.scale.y;
      replacement.rotation.y=seed*2.399963229728653;
      replacement.name='Textured broadleaf canopy';
      node.clear();node.add(replacement);
    }
    const surfaceMaterial=mat=>{
      if(mat.transparent && /^(Glazing(?: \d+)?|Clear entry leaf)$/.test(mat.name)){
        if(!glazing.has(mat)){
          const pane=mat.clone();releases.push(pane);
          pane.color.set('#ebf3f7');pane.emissive.set(0x000000);
          pane.opacity=Math.min(.11,mat.opacity);pane.metalness=0;pane.roughness=.12;
          glazing.set(mat,pane);
        }
        return glazing.get(mat);
      }
      const finish=mat.name.replace(/ \d+$/,'');
      if(!photo[finish]||mat.userData.productUrl||!mat.map)return mat;
      if(!authored.has(mat))authored.set(mat,(async()=>{
        const [name,scale]=photo[finish];
        const maps=await Promise.all(['diff','nor_gl','rough'].map(kind=>texture(name,kind)));
        for(const t of maps){t.repeat.fromArray(scale);releases.push(t);}
        const material=mat.clone();releases.push(material);
        material.map=maps[0];material.normalMap=maps[1];material.roughnessMap=maps[2];
        material.color=new Color('#ffffff'); material.normalScale.setScalar(mat.name==='Marble'?.12:.35);
        material.roughness=mat.name==='Marble'?.65:.90;
        material.userData={...material.userData,renderFinish:name};
        return material;
      })());
      return authored.get(mat);
    };
    const changes=await Promise.allSettled(surfaces.map(async n=>{
      const old=n.material;
      n.material=Array.isArray(old)?await Promise.all(old.map(surfaceMaterial)):await surfaceMaterial(old);
    }));
    const failed=changes.find(x=>x.status==='rejected');if(failed)throw failed.reason;
  }catch(e){for(const r of releases)r.dispose();throw e;}
  return ()=>{for(const r of releases)r.dispose();};
}
