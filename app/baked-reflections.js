import {Box3, BufferGeometry, Float32BufferAttribute, Vector3} from 'three';
import {Reflector} from 'three/addons/objects/Reflector.js';

const shader={
 name:'BakedFloorSheen',
 uniforms:{tDiffuse:{value:null},textureMatrix:{value:null},color:{value:null}},
 vertexShader:`
 uniform mat4 textureMatrix;
 varying vec4 reflected;
 varying vec3 worldPoint;
 void main(){
   reflected=textureMatrix*vec4(position,1.);
   worldPoint=(modelMatrix*vec4(position,1.)).xyz;
   gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
 }`,
 fragmentShader:`
 uniform sampler2D tDiffuse;
 varying vec4 reflected;
 varying vec3 worldPoint;
 void main(){
   vec2 uv=reflected.xy/reflected.w;
   float grazing=1.-clamp(normalize(cameraPosition-worldPoint).y,0.,1.);
   float radius=mix(.004,.013,grazing);
   vec3 c=texture2D(tDiffuse,uv).rgb*.4;
   c+=.15*(texture2D(tDiffuse,uv+vec2(radius,0.)).rgb+texture2D(tDiffuse,uv-vec2(radius,0.)).rgb
       +texture2D(tDiffuse,uv+vec2(0.,radius)).rgb+texture2D(tDiffuse,uv-vec2(0.,radius)).rgb);
   float highlights=smoothstep(.18,.8,dot(c,vec3(.2126,.7152,.0722)));
   gl_FragColor=vec4(c,mix(.08,.42,pow(grazing,1.65))*highlights);
   #include <colorspace_fragment>
 }`
};

// Preserve actual footprint, stair cutouts and the baked albedo. One bounded
// low-resolution draw per visible story; never project onto a wall or slab edge.
export function makeFloorReflections(model){
 const planes=[];
 // Call before scaling/parenting the export. glTF world axes are Y-up meters.
 model.updateMatrixWorld(true);
 for(const floor of model.children.filter(n=>n.userData.bakedFloorFinish===true)){
   const bounds=new Box3().setFromObject(floor);
   if(bounds.isEmpty())continue;
   const {y}=bounds.max,{x,z}=bounds.getCenter(new Vector3()),positions=[];
   const a=new Vector3(),b=new Vector3(),c=new Vector3(),ab=new Vector3(),ac=new Vector3();
   floor.traverse(n=>{
     if(!n.isMesh)return;
     const g=n.geometry,p=g.attributes.position,idx=g.index;
     const point=(v,i)=>v.fromBufferAttribute(p,idx?idx.getX(i):i).applyMatrix4(n.matrixWorld);
     for(let i=0;i<(idx?.count??p.count);i+=3){
       point(a,i);point(b,i+1);point(c,i+2);
       if(Math.max(Math.abs(y-a.y),Math.abs(y-b.y),Math.abs(y-c.y))>.002)continue;
       if(ab.subVectors(b,a).cross(ac.subVectors(c,a)).y<=1e-10)continue;
       for(const p of [a,b,c])positions.push(p.x-x,z-p.z,0);
     }
   });
   if(!positions.length)continue;
   const g=new BufferGeometry();g.setAttribute('position',new Float32BufferAttribute(positions,3));
   const ref=new Reflector(g,{shader,textureWidth:384,textureHeight:384,multisample:0,clipBias:.0003});
   ref.name='Baked floor sheen';ref.rotation.x=-Math.PI/2;ref.position.set(x,y+.001,z);
   ref.material.transparent=true;ref.material.depthWrite=false;ref.material.toneMapped=false;
   ref.visible=false;
   const layer=floor.userData.bakedLayer;
   planes.push({ref,layer,bounds});model.add(ref);
 }
 return planes;
}

export function showFloorReflections(planes,camera,metersPerFoot=.3048){
 const eye=camera.position.clone().multiplyScalar(metersPerFoot);
 let active=null;
 for(const p of planes){
   const {min,max}=p.bounds;
   if(eye.y<=max.y+.1 || eye.y>max.y+3.6 || eye.x<min.x-.5 || eye.x>max.x+.5 || eye.z<min.z-.5 || eye.z>max.z+.5)continue;
   if(!active || max.y>active.bounds.max.y)active=p;
 }
 for(const p of planes)p.ref.visible=p===active&&p.ref.parent.children.some(n=>n.visible&&n.userData.bakedLayer===p.layer&&n.userData.bakedFloorFinish);
}
