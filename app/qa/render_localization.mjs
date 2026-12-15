// The browser injects this body after importing the same Three.js as the editor.
const renderer = new T.WebGLRenderer({antialias:false,preserveDrawingBuffer:true});
const camera = new T.PerspectiveCamera(45,1,.08,350);
const scene = qaScene;
const baked = scene.children.find(o=>o.visible&&o.userData.bakedSnapshot);
if (!baked) throw Error('Frozen bake not loaded');
const data = new T.Scene();
const materials = [];
const names = {};
const geometry = new T.ShaderMaterial({
  side:T.DoubleSide, toneMapped:false,
  vertexShader:`varying float z; void main(){vec4 v=modelViewMatrix*vec4(position,1.);z=-v.z;gl_Position=projectionMatrix*v;}`,
  fragmentShader:`varying float z; void main(){float d=floor(z*16384.);gl_FragColor=vec4(floor(d/65536.),mod(floor(d/256.),256.),mod(d,256.),255.)/255.;}`
});
baked.updateMatrixWorld(true);
for (const layer of baked.children) {
  const name=layer.userData.bakedLayer;
  if (!name || !layer.visible) continue;
  layer.traverseVisible(o=>{
    if (!o.isMesh || o.isReflector || [].concat(o.material).every(m=>m.transparent && m.opacity<.5)) return;
    const n = name==='site'?0:materials.length+1;
    const id = new T.ShaderMaterial({side:T.DoubleSide,toneMapped:false,
      uniforms:{rgb:{value:new T.Vector3((n>>16)&255,(n>>8)&255,n&255).divideScalar(255)}},
      vertexShader:`void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader:`uniform vec3 rgb;void main(){gl_FragColor=vec4(rgb,1.);}`});
    const part = new T.Mesh(o.geometry,id);
    part.matrixAutoUpdate=false; part.matrix.copy(o.matrixWorld); data.add(part);
    materials.push([part,id]);
    if(n) names[n]=`${name}: ${o.name||layer.name}`;
  });
}
function setCamera({eye,rotation,intrinsics:k,size:[w,h]}) {
  if (renderer.domElement.width!==w || renderer.domElement.height!==h) renderer.setSize(w,h,false);
  const axis=new T.Vector3(...rotation), angle=axis.length();
  const r=new T.Matrix4().makeRotationAxis(angle?axis.divideScalar(angle):new T.Vector3(1,0,0),angle).transpose();
  camera.position.set(...eye);camera.quaternion.setFromRotationMatrix(r.multiply(new T.Matrix4().makeScale(1,-1,-1)));
  const n=camera.near,f=camera.far;
  camera.projectionMatrix.set(2*k[0][0]/w,-2*k[0][1]/w,1-2*k[0][2]/w,0,
   0,2*k[1][1]/h,2*k[1][2]/h-1,0,0,0,-(f+n)/(f-n),-2*f*n/(f-n),0,0,-1,0);
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
}
window.qaLocalization=(rows,passes)=>{
  if (!rows.length) return names;
  const reflections=[];
  scene.traverseVisible(o=>{if(o.isReflector){o.visible=false;reflections.push(o);}});
  const encode=(ext,q)=>renderer.domElement.toDataURL('image/'+ext,q).split(',')[1];
  try {
    return rows.map(row=>{
      setCamera(row);
      renderer.render(scene,camera);
      const rgb=encode('jpeg',.88);
      if (!passes) return rgb;
      const override=data.overrideMaterial;
      try {
        data.overrideMaterial=geometry;
        renderer.render(data,camera);
        const depth=encode('png');
        data.overrideMaterial=null;
        renderer.render(data,camera);
        return [rgb,depth,encode('png')];
      } finally {data.overrideMaterial=override;}
    });
  } finally {reflections.forEach(o=>o.visible=true);}
};
