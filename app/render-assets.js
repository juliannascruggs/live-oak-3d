import {Box3, CanvasTexture, Color, SRGBColorSpace, RepeatWrapping, TextureLoader, Vector3, Matrix3, BufferAttribute} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {addRenderDetail} from './render-detail.js';
import {canopyClearance,fitCanopyPoint} from './canopy-clearance.js';
import {sourcedRenderFinish} from './render-source-finish.js';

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
  'Marble': ['marble_01', [.5,.75]],
  'White island stone': ['white_island', [.5,.75], .10],
  'Diamond ceramic tile': ['diamond_ceramic', [1,1], .2, 1],
  'Warm plaster': ['white_plaster_02', [1,1], .31, 2.5],
  'white stucco': ['white_plaster_02', [1,1], .15, 3],
  'Concrete': ['concrete_floor_02', [1,1], .28],
};
function asphaltAlbedo(source){
  // The track scan is near-black and reddish. Match weathered street asphalt
  // while retaining the scan's aggregate and larger-scale patch variation.
  const c=document.createElement('canvas');c.width=source.image.width;c.height=source.image.height;
  const ctx=c.getContext('2d');ctx.drawImage(source.image,0,0);
  const image=ctx.getImageData(0,0,c.width,c.height), pixels=image.data;
  for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
    const i=4*(y*c.width+x), u=x/c.width, v=y/c.height, t=2*Math.PI;
    const l=.2126*pixels[i]+.7152*pixels[i+1]+.0722*pixels[i+2];
    // Seamless low-frequency repairs and variation behind the photographed aggregate.
    const weather=6*Math.sin(t*(u+v))+4*Math.cos(t*(2*u-v))+2.5*Math.sin(t*(3*u+2*v));
    const seam=Math.abs(Math.sin(t*(2*u+v+.039*Math.sin(t*3*v)+.017*Math.sin(t*13*v))));
    const crack=seam<.017 && Math.cos(t*(v-u))>.25 ? 14*(1-seam/.017) : 0;
    const feather=d=>Math.min(1,Math.max(0,d/.045));
    const edge=.019*Math.sin(t*(3*v+u))+.008*Math.cos(t*13*u);
    const patch=8*feather(u-.42+edge)*feather(.71-u-edge)*feather(v-.2-edge)*feather(.58-v+edge);
    const tire=4*Math.pow(.5+.5*Math.cos(t*(2*v+.09*Math.sin(t*u))),12);
    const value=78+(l-30)*1.08+weather-crack-patch-tire;
    pixels[i]=value;pixels[i+1]=value+1;pixels[i+2]=value+2;
  }
  ctx.putImageData(image,0,0);
  return new CanvasTexture(c);
}
function facadeAlbedo(map){
  // Leave panel/siding joints in place and add restrained mottling to the finish.
  const c=document.createElement('canvas');c.width=512;c.height=256;
  const ctx=c.getContext('2d');ctx.drawImage(map.image,0,0,c.width,c.height);
  const image=ctx.getImageData(0,0,c.width,c.height), pixels=image.data;
  for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){
    const u=2*Math.PI*x/c.width,v=2*Math.PI*y/c.height;
    const delta=2*Math.sin(u+v)+1.2*Math.cos(3*u-2*v)+.8*Math.sin(17*u+13*v);
    const i=4*(c.width*y+x);for(let ch=0;ch<3;ch++)pixels[i+ch]+=delta;
  }
  ctx.putImageData(image,0,0);
  const tex=new CanvasTexture(c);tex.colorSpace=SRGBColorSpace;tex.wrapS=map.wrapS;tex.wrapT=map.wrapT;
  tex.repeat.copy(map.repeat);tex.offset.copy(map.offset);tex.rotation=map.rotation;tex.center.copy(map.center);
  return tex;
}
function texture(name,kind){
  const road=name==='asphalt_track'&&kind==='diff';
  return load(name+'_'+kind+'.jpg',u=>new TextureLoader().loadAsync(u)).then(source=>{
    const tex=road?asphaltAlbedo(source):source.clone();tex.wrapS=tex.wrapT=RepeatWrapping;tex.anisotropy=8;
    if(kind==='diff')tex.colorSpace=SRGBColorSpace;
    tex.needsUpdate=true;return tex;
  });
}

// Only the render snapshot changes. Placement, user edits, and the editor's
// approved look stay on the original scene. Assets are all embedded in its GLB.
export async function prepareRenderAssets(model,outlines=[]){
  model.updateMatrixWorld(true);
  const unit=model.getWorldScale(new Vector3()).x;
  const trees=[], surfaces=[];
  model.traverse(node=>{
    if(node.userData.renderTree)trees.push(node);
    if(node.isMesh)surfaces.push(node);
  });
  const releases=[];
  const authored=new Map();
  const glazing=new Map(), facades=new Map();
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
      const anchor=node.getWorldPosition(new Vector3()).divideScalar(unit);
      const frame=canopyClearance([anchor.x,anchor.z],outlines.flat());
      if(frame){
        replacement.updateWorldMatrix(true,true);
        const parts=[];
        let reach=0;
        replacement.traverse(m=>{
          if(!m.isMesh)return;
          const p=m.geometry.attributes.position, v=new Vector3();
          for(let i=0;i<p.count;i++){
            v.fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld).divideScalar(unit);
            reach=Math.max(reach,(anchor.x-v.x)*frame.n[0]+(anchor.z-v.z)*frame.n[1]);
          }
          parts.push(m);
        });
        if(reach>frame.distance*.94)for(const m of parts){
          const g=m.geometry.clone(), p=g.attributes.position, v=new Vector3();
          const back=m.matrixWorld.clone().invert();
          for(let i=0;i<p.count;i++){
            v.fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld).divideScalar(unit);
            [v.x,v.z]=fitCanopyPoint([v.x,v.z],frame,reach);
            v.multiplyScalar(unit).applyMatrix4(back);p.setXYZ(i,v.x,v.y,v.z);
          }
          g.computeVertexNormals();g.computeBoundingBox();g.computeBoundingSphere();
          m.geometry=g;releases.push(g);
        }
      }
    }
    model.updateMatrixWorld(true);
    const uvClones=[];
    releases.push({dispose:()=>uvClones.forEach(g=>g.dispose())});
    function worldUV(node, feet){
      const geometry=node.geometry.clone();uvClones.push(geometry);node.geometry=geometry;
      const p=geometry.attributes.position,n=geometry.attributes.normal;
      const uv=new BufferAttribute(new Float32Array(p.count*2),2);
      const position=new Vector3(), normal=new Vector3(), nm=new Matrix3().getNormalMatrix(node.matrixWorld);
      for(let i=0;i<p.count;i++){
        position.fromBufferAttribute(p,i).applyMatrix4(node.matrixWorld).divideScalar(.3048*feet);
        normal.fromBufferAttribute(n,i).applyNormalMatrix(nm);
        const level=Math.abs(normal.y)>.65;
        uv.setXY(i,level||Math.abs(normal.z)>.5?position.x:position.z,level?position.z:position.y);
      }
      geometry.setAttribute('uv',uv);
    }
    const paint=new Map();
    const surfaceMaterial=(mat,node)=>{
      const sourceFinish=sourcedRenderFinish(node.userData,mat);
      if(sourceFinish==='paint-white'){
        if(!paint.has(mat)){
          const m=mat.clone();m.map=null;m.normalMap=null;m.roughnessMap=null;
          m.color.set('#eeebe4');m.roughness=.52;
          m.userData={...m.userData,renderFinish:sourceFinish};
          paint.set(mat,m);releases.push(m);
        }
        return paint.get(mat);
      }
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
      if(mat.userData.productUrl)return mat;
      if(mat.map&&['black wood','muted blue-green exterior panel','gray block'].includes(finish)){
        if(!facades.has(mat)){
          const material=mat.clone(), map=facadeAlbedo(mat.map);
          material.map=map;material.roughness=.84;
          material.userData={...material.userData,renderFinish:'weathered '+finish};
          releases.push(material,map);facades.set(mat,material);
        }
        return facades.get(mat);
      }
      const road=node.userData.driveSurface==='street'||node.userData.kind==='street'||node.name==='W Live Oak Street';
      const lawn=node.name==='Neighbor lawn'||node.name==='Context ground'||node.userData.renderSurface==='lawn';
      const curb=node.userData.renderSurface==='curb'||/^(Front|Far) curb$/.test(node.name);
      if(curb && node.geometry.type==='BoxGeometry' && !Array.isArray(node.material)){
        const {width,height,depth}=node.geometry.parameters;
        const g=new RoundedBoxGeometry(width,height,depth,2,Math.min(1/12,height/3,depth/3));
        releases.push(g);node.geometry=g;
      }
      const actual=lawn?['grass_medium_01',[1,1],.24,4]:road?['asphalt_track',[1,1],.6,36]:node.userData.stairTread?['white_oak_veneer',[1,.45],.28]:photo[finish]??
        (finish==='counters · #f0e8db'?photo.Marble:
        /concrete (patio|sidewalk|curb apron)|front curb|far curb|curving corner concrete/i.test(node.name)?['concrete_floor_02',[1,1],.22,6]:null);
      if(!actual)return mat;
      const [name,scale,strength,feet]=actual;
      if(feet&&!Array.isArray(node.material))worldUV(node,feet);
      const key=`${mat.uuid}/${name}`;
      if(!authored.has(key))authored.set(key,(async()=>{
        const maps=await Promise.all(['diff','nor_gl','rough'].map(kind=>texture(name,kind)));
        for(const t of maps){t.repeat.fromArray(scale);releases.push(t);}
        const material=mat.clone();releases.push(material);
        material.map=maps[0];material.normalMap=maps[1];material.roughnessMap=maps[2];
        material.color=new Color('#ffffff'); material.normalScale.setScalar(strength??(name==='marble_01'?.12:.35));
        material.roughness={marble_01:.42,white_oak_veneer:.64,white_plaster_02:.86}[name]??.90;
        material.userData={...material.userData,renderFinish:name};
        return material;
      })());
      return authored.get(key);
    };
    const changes=await Promise.allSettled(surfaces.map(async n=>{
      const old=n.material;
      n.material=Array.isArray(old)?await Promise.all(old.map(m=>surfaceMaterial(m,n))):await surfaceMaterial(old,n);
    }));
    const failed=changes.find(x=>x.status==='rejected');if(failed)throw failed.reason;
    addRenderDetail(model,releases);
  }catch(e){for(const r of releases)r.dispose();throw e;}
  return ()=>{for(const r of releases)r.dispose();};
}
