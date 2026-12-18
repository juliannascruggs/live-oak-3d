import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';

// Keep semantic meshes addressable for the comparison and section; batch anonymous finish pieces.
export function batchFinishMeshes(group, allowed=new Set()){
 const buckets=new Map();
 for(const o of group.children){
  if(!o.isMesh||o.isInstancedMesh||o.name||o.userData.opening||o.userData.featureId||(o.userData.role&&!allowed.has(o.userData.role)))continue;
  const key=[o.material.id,o.userData.role,Object.keys(o.geometry.attributes).sort().join(),o.castShadow,o.receiveShadow].join(':');
  if(!buckets.has(key))buckets.set(key,[]);
  buckets.get(key).push(o);
 }
 for(const list of buckets.values()){
  if(list.length<2)continue;
  const pieces=list.map(o=>{o.updateMatrix();return (o.geometry.index?o.geometry.toNonIndexed():o.geometry.clone()).applyMatrix4(o.matrix);});
  const geo=mergeGeometries(pieces);pieces.forEach(g=>g.dispose());
  if(!geo)continue;
  const o=new T.Mesh(geo,list[0].material);o.userData={...list[0].userData};o.castShadow=list[0].castShadow;o.receiveShadow=list[0].receiveShadow;
  for(const child of list){group.remove(child);child.geometry.dispose();}
  group.add(o);
 }
}

export const finishProfiles={
 brick:{roughness:.86,detail:.22,scale:10},siding:{roughness:.75,detail:.14,scale:13},shingle:{roughness:.92,detail:.26,scale:15},tile:{roughness:.76,detail:.24,scale:8},
 limestone:{roughness:.88,detail:.24,scale:5.5},wood:{roughness:.66,detail:.33,scale:4.5},
 stucco:{roughness:.91,detail:.135,scale:18},roof:{roughness:.48,metalness:.29,detail:.105,scale:8},
 glass:{roughness:.26,metalness:.38,envMapIntensity:1.7,emissive:new T.Color('#28383a'),emissiveIntensity:.34},paving:{roughness:.87,detail:.25,scale:8},
 ground:{roughness:1,detail:.49,scale:3.8},asphalt:{roughness:1,detail:.24,scale:8},
};
export function lookQuality(touch,dpr){return {shadow:touch?1024:2048,dpr:Math.min(dpr||1,touch?1.25:1.6)};}

// World-space grain also covers generated planes (walls, foundations, terrain) without UV seams.
const noise=`float lookHash(vec3 p){p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
float lookNoise(vec3 p){vec3 i=floor(p), f=fract(p);f=f*f*(3.-2.*f);
return mix(mix(mix(lookHash(i),lookHash(i+vec3(1,0,0)),f.x),mix(lookHash(i+vec3(0,1,0)),lookHash(i+vec3(1,1,0)),f.x),f.y),
mix(mix(lookHash(i+vec3(0,0,1)),lookHash(i+vec3(1,0,1)),f.x),mix(lookHash(i+vec3(0,1,1)),lookHash(i+vec3(1,1,1)),f.x),f.y),f.z);}`;
export function finish(material,kind){
 const {detail,scale,...props}=finishProfiles[kind];Object.assign(material,props);
 if(!detail)return material;
 material.customProgramCacheKey=()=>`concept-finish-${kind}`;
 material.onBeforeCompile=shader=>{
  shader.vertexShader='varying vec3 vLook;\n'+shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\nvLook=(modelMatrix*vec4(transformed,1.)).xyz;');
  const grain=kind==='wood'?'vec3(vLook.x*6.,vLook.y*.22,vLook.z*6.)':'vLook';
  const color=kind==='ground'?'diffuseColor.rgb *= mix(vec3(.74,.83,.68),vec3(1.22,1.20,.94),lookNoise(vLook*.15));':'';
  const stone=kind==='brick'?`float r=floor(vLook.y/.28);float u=vLook.x+vLook.z;float a=fract(vLook.y/.28), b=fract(u/.68+r*.5);float seam=1.-smoothstep(.015,.055,min(min(a,1.-a),min(b,1.-b)));diffuseColor.rgb=mix(diffuseColor.rgb*(.83+.27*lookHash(vec3(r,floor(u/.68+r*.5),0.))),vec3(.42,.38,.33),seam*.72);`:kind==='siding'?`diffuseColor.rgb*=.85+.15*smoothstep(0.,.14,fract(vLook.y/.55));`:kind==='limestone'?`float row=floor(vLook.y/.83);vec2 along=vec2(vLook.x+vLook.z,vLook.x-vLook.z);
   float joint=1.-smoothstep(.018,.045,min(fract(vLook.y/.83),1.-fract(vLook.y/.83)));
   float block=lookHash(vec3(floor((along.x+row*.61)/2.35),row,2.));
   diffuseColor.rgb*=.83+block*.27-joint*.16;`:'';
  shader.fragmentShader=`varying vec3 vLook;\n${noise}\n`+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
   vec3 grain=${grain}*${scale.toFixed(3)};
   float footprint=max(length(dFdx(grain)),length(dFdy(grain)));
   float micro=mix(lookNoise(grain),.5,smoothstep(.5,1.8,footprint));
   float detail=(micro-.5)*.68+(lookNoise(${grain}*.62)-.5)*.32;
   diffuseColor.rgb*=1.+detail*${detail.toFixed(3)};
   ${color}\n${stone}`);
 };
 return material;
}

const skyVertex=`varying vec3 ray;void main(){ray=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
const skyFragment=`varying vec3 ray;void main(){vec3 d=normalize(ray);float y=d.y;
vec3 horizon=vec3(.79,.88,.99), top=vec3(.23,.46,.76);
vec3 c=mix(horizon,top,smoothstep(-.025,.68,y));
c=mix(vec3(.22,.23,.16),c,smoothstep(-.11,.045,y));
float cloud=sin(d.x*18.+d.z*11.+y*19.)*.57+sin(d.x*31.-d.z*23.+y*27.)*.28+sin(d.x*53.+d.z*41.)*.15;
c=mix(c,vec3(.99,.98,.94),smoothstep(.56,.96,cloud)*smoothstep(.035,.13,y)*(1.-smoothstep(.22,.38,y))*.30);
gl_FragColor=vec4(c,1.);
#include <tonemapping_fragment>
#include <colorspace_fragment>
}`;
export function makeConceptSky(renderer,span){
 const material=new T.ShaderMaterial({side:T.BackSide,depthWrite:false,fog:false,vertexShader:skyVertex,fragmentShader:skyFragment});
 const mesh=new T.Mesh(new T.SphereGeometry(1,32,16),material);
 const probe=new T.Scene();probe.add(mesh);mesh.scale.setScalar(40);
 const pmrem=new T.PMREMGenerator(renderer), reflection=pmrem.fromScene(probe,.07,.1,80);pmrem.dispose();
 probe.remove(mesh);mesh.scale.setScalar(span*13);mesh.renderOrder=-10;
 return {mesh,reflection,dispose(){reflection.dispose();material.dispose();mesh.geometry.dispose();}};
}

// Level optical axis + vertical lens shift: roof/wall verticals remain parallel.
// Fit actual architectural bounds, not the decorative landscape, at each aspect ratio.
export function frameHero(camera,model,h,lateral=h.kind==='court'?.72:.42,side=h.kind==='court'?1:-1){
 model.updateWorldMatrix(true,true);
 const bounds=new T.Box3();model.traverse(o=>{if(!o.isMesh||o.userData.role==='concept-plant')return;
  o.geometry.computeBoundingBox();bounds.union(o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld));});
 const center=bounds.getCenter(new T.Vector3()), size=bounds.getSize(new T.Vector3());
 const dir=new T.Vector3(lateral,side,0).transformDirection(model.matrixWorld);dir.y=0;dir.normalize();
 const eye=bounds.min.y+Math.max(5.5,size.y*.37), target=new T.Vector3(center.x,eye,center.z);
 const right=new T.Vector3(0,1,0).cross(dir),tan=Math.tan(T.MathUtils.degToRad(camera.fov/2));
 const p=new T.Vector3();let distance=0;
 for(const x of [bounds.min.x,bounds.max.x])for(const y of [bounds.min.y,bounds.max.y])for(const z of [bounds.min.z,bounds.max.z]){
  p.set(x,y,z).sub(target);distance=Math.max(distance,p.dot(dir)+Math.max(Math.abs(p.dot(right))/(tan*camera.aspect*.88),Math.abs(y-center.y)/(tan*.79)));}
 camera.position.copy(target).addScaledVector(dir,distance);
 const gate=1000, fullW=gate*camera.aspect;
 const shift=T.MathUtils.clamp((center.y-eye)/(distance*tan)*.5+.02,-.26,.26)*gate;
 camera.setViewOffset(fullW,gate,0,-shift,fullW,gate);
 return {target,distance};
}

// An instanced tuft: tapered and bent individual blades; no alpha cards or external assets.
export function conceptGrasses(points){
 if(!points.length)return null;
 const vertices=[],pattern=(n)=>((Math.sin(n*74.7+19)*43758.5453)%1+1)%1;
 for(let i=0;i<21;i++){
  const a=i*2.39996,r=.32*Math.sqrt(pattern(i+1)),x=Math.cos(a),y=Math.sin(a),h=.43+pattern(i+54)*.92;
  const w=.025+.019*pattern(i+63),bend=.19+pattern(i+98)*.47;
  const root=new T.Vector3(x*r,y*r,0),mid=new T.Vector3(x*(r+bend*.39),y*(r+bend*.39),h*.62),tip=new T.Vector3(x*(r+bend),y*(r+bend),h);
  const width=new T.Vector3(-y*w,x*w,0),l=root.clone().sub(width),rr=root.clone().add(width),m=mid.clone().sub(width),n=mid.clone().add(width);
  vertices.push(...l,...rr,...m,...m,...rr,...n,...m,...n,...tip);
 }
 const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(vertices,3));geo.computeVertexNormals();
 const mat=new T.MeshStandardMaterial({side:T.DoubleSide,roughness:1});
 const mesh=new T.InstancedMesh(geo,mat,points.length),dummy=new T.Object3D(),c=new T.Color();
 const colors=['#68714b','#879060','#8c8050','#5e6841','#a89962'];
 points.forEach(([x,y,z,s],i)=>{dummy.position.set(x,y,z-.04);dummy.rotation.z=i*2.39996;dummy.scale.set(s,s,s);dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);mesh.setColorAt(i,c.set(colors[i%5]));});
 mesh.computeBoundingSphere();mesh.receiveShadow=true;mesh.castShadow=true;mesh.userData.role='concept-plant';return mesh;
}
