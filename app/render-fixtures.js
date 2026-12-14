import {Box3, BufferGeometry, Float32BufferAttribute, BoxGeometry, CylinderGeometry, Mesh, MeshStandardMaterial, TubeGeometry, CatmullRomCurve3, Vector3} from 'three';

// Measured box = bounding envelope. Parametric surfaces are rendering recipes,
// not identified product models. Coordinates are local to the surviving source.
export function finishFixtures(parts, releases){
 const material=(name,opts)=>{const m=new MeshStandardMaterial({name,...opts});releases.push(m);return m;};
 const white=material('Glazed ceramic',{color:'#f3f0e9',roughness:.23});
 const steel=material('Brushed stainless steel',{color:'#aeb7ba',metalness:.8,roughness:.29});
 const black=material('Matte fixture hardware',{color:'#373431',metalness:.27,roughness:.43});
 const diffuser=material('Warm opal diffuser',{color:'#fff2d9',emissive:'#fff1d7',emissiveIntensity:1.2,roughness:.45});
 const empty=new BufferGeometry();releases.push(empty);
 empty.setAttribute('position',new Float32BufferAttribute([],3));
 function add(parent,name,g,m,x=0,y=0,z=0){
  releases.push(g);const mesh=new Mesh(g,m);mesh.name=name;mesh.position.set(x,y,z);
  mesh.userData.src=parent.userData.src;parent.add(mesh);return mesh;
 }
 // Rings trace bottom through rim and down into the interior; repeating the
 // first point closes the seam. Use a superellipse for rounded rectangular basins.
 function shell(w,d,rings,exponent=1){
  const g=new BufferGeometry(), verts=[], idx=[], sides=48;
  for(const [y,r] of rings)for(let k=0;k<=sides;k++){
   const a=2*Math.PI*k/sides,c=Math.cos(a),s=Math.sin(a);
   verts.push(w*r/2*Math.sign(c)*Math.abs(c)**exponent,y,d*r/2*Math.sign(s)*Math.abs(s)**exponent);
  }
  for(let j=0;j<rings.length-1;j++)for(let k=0;k<sides;k++){
   const a=j*(sides+1)+k,b=a+sides+1;idx.push(a,b,a+1,b,b+1,a+1);
  }
  g.setAttribute('position',new Float32BufferAttribute(verts,3));g.setIndex(idx);g.computeVertexNormals();
  const normals=g.attributes.normal;
  for(let i=0;i<rings.length;i++){
   const a=i*(sides+1),b=a+sides;
   const n=new Vector3().fromBufferAttribute(normals,a).add(new Vector3().fromBufferAttribute(normals,b)).normalize();
   normals.setXYZ(a,...n.toArray());normals.setXYZ(b,...n.toArray());
  }
  return g;
 }
 function spout(n,w,d,h,recipe,m){
  const alongX=recipe.axis==='x', sign=recipe.side??-1;
  const depth=alongX?w:d, reach=depth*.48, edge=depth*.43;
  const at=(y,s)=>alongX?new Vector3(sign*s,y,0):new Vector3(0,y,sign*s);
  const points=[at(h,edge),at(h+reach*.9,edge),at(h+reach*1.12,edge*.6),at(h+reach*.98,0),at(h+reach*.65,-edge*.26)];
  add(n,'Gooseneck spout',new TubeGeometry(new CatmullRomCurve3(points),22,.034,10,false),m).userData.src=[n.userData.src,recipe.photo].filter(Boolean).join('; ');
  const p=at(h+.025,edge);add(n,'Faucet escutcheon',new CylinderGeometry(.087,.087,.05,20),m,...p.toArray());
 }
 function openWorktop(n,top){
  // Cut a four-piece deck only for a plain parallel box containing the entire sink.
  const t=top?.geometry.parameters,p=n.geometry.parameters;
  if(!t||top.parent!==n.parent||!n.quaternion.equals(top.quaternion)||n.rotation.y!==0||
     n.scale.toArray().some(v=>v!==1)||top.scale.toArray().some(v=>v!==1))return false;
  const x=n.position.x-top.position.x,z=n.position.z-top.position.z;
  const a=x-p.width*.48,b=x+p.width*.48,c=z-p.depth*.48,d=z+p.depth*.48;
  const l=-t.width/2,r=t.width/2,q=-t.depth/2,s=t.depth/2;
  if(a<=l||b>=r||c<=q||d>=s||Math.abs(n.position.y-(top.position.y+t.height/2))>.15)return false;
  const uv=top.geometry.attributes.uv;
  for(const [x0,x1,z0,z1] of [[l,a,q,s],[b,r,q,s],[a,b,q,c],[a,b,d,s]]){
   const g=new BoxGeometry(x1-x0,t.height,z1-z0);
   // Continuous source UVs on both horizontal stone faces, including product maps.
   const u=g.attributes.uv, pos=g.attributes.position;
   for(const f of [2,3])for(let v=4*f;v<4*f+4;v++){
    const u0=uv.getX(4*f+2),u1=uv.getX(4*f+3),v0=uv.getY(4*f+2),v1=uv.getY(4*f);
    const X=(pos.getX(v)+(x1+x0)/2-l)/t.width,Z=(pos.getZ(v)+(z1+z0)/2-q)/t.depth;
    u.setXY(v,u0+(u1-u0)*X,v0+(v1-v0)*(f===2?1-Z:Z));
   }
   add(top,'Worktop around sink',g,top.material,(x1+x0)/2,0,(z1+z0)/2);
  }
  top.geometry=empty;top.isMesh=false;top.raycast=()=>{};return true;
 }
 for(const n of parts){
  const recipe=n.userData.renderFixture;
  if(!recipe||!n.userData.src||n.material.userData?.productUrl)continue;
  let p=n.geometry.parameters;
  if(n.geometry.type!=='BoxGeometry'){
   // Shower pans may be a baked-in face mesh after a finish edit. Derive
   // dimensions without replacing/rewriting that source geometry.
   if(recipe.kind!=='shower')continue;
   const b=new Box3().setFromBufferAttribute(n.geometry.attributes.position), v=b.getSize(new Vector3());
   if(v.y<=0||b.getCenter(new Vector3()).length()>.01)continue;
   p={width:v.x,height:v.y,depth:v.z};
  }
  const {width:w,height:h,depth:d}=p, top=h/2;
  const rim=(name,m,w,d,rings,shape)=>add(n,name,shell(w,d,rings,shape),m);
  const drain=(y,m=steel)=>add(n,'Flush waste fitting',new CylinderGeometry(.07,.07,.014,20),m,0,y,0);
  switch(recipe.kind){
   case 'tub':
    rim('Ceramic bath shell',white,w,d,[[-top,.66],[-top+.10,.74],[-h*.22,.85],[top-.08,.99],[top,1],[top,.93],[top-.065,.9],[-h*.29,.68],[-h*.36,.58],[-h*.36,0]],recipe.alcove?.36:1);
    drain(-h*.36+.015);break;
   case 'toilet':
    rim('Ceramic toilet bowl',white,w,d,[[-top,.51],[-top+.09,.60],[0,.78],[top-.12,1],[top,1],[top,.79],[top-.08,.76],[-h*.08,.49],[-h*.08,0]],.74);
    break;
   case 'basin':
    rim('Ceramic vessel basin',white,w,d,[[-top,.74],[top-.06,.98],[top,1],[top,.88],[-top+.065,.72],[-top+.065,0]],.28);
    spout(n,w,d,top*.7,recipe,recipe.chrome?steel:black);drain(-top+.079);break;
   case 'sink': {
    const counter=n.parent.children.find(m=>m.userData.cabinet?.role==='top'&&m.userData.cabinet.id===recipe.counter);
    const cut=openWorktop(n,counter), bottom=cut?top-.145:-top;
    rim('Stainless sink basin',steel,w,d,[[bottom,0],[bottom,.79],[top-.015,.93],[top,1],[top+.021,1],[top+.021,.965],[top,.92],[bottom+.012,.80],[bottom+.012,0]],.22);
    spout(n,w,d,top,recipe,steel);drain(bottom+.022,black);break;
   }
   case 'shower':
    add(n,'Shower drain',new CylinderGeometry(.20,.20,.012,24),steel,0,top+.008,0);
    if(recipe.drop){
     const y=recipe.drop-h/2;
     add(n,'Ceiling shower arm',new CylinderGeometry(.033,.033,.45,16),steel,0,y-.225,0);
     add(n,'Rain shower head',recipe.square?new BoxGeometry(.73,.045,.73):new CylinderGeometry(.36,.36,.045,32),steel,0,y-.45,0).userData.src=recipe.photo;
     const lamp=add(n,'Recessed shower light',new CylinderGeometry(.19,.19,.03,24),white,0,y-.02,d*.27);
     lamp.userData.src='Owner-requested wet-area lighting preview; position inferred from shower pan and ceiling';
     add(lamp,'Warm diffuser',new CylinderGeometry(.14,.14,.012,24),diffuser,0,-.02,0).userData.renderLamp=430;
    }
    continue;
   case 'ceilingLights': {
    const ceiling=recipe.ceiling-n.position.y;
    for(const x of [-w*.27,w*.27]){
     const lamp=add(n,'Recessed task light',new CylinderGeometry(.22,.22,.036,24),white,x,ceiling-.018,0);
     lamp.userData.src='Owner-requested lighting preview; location inferred from worktop and ceiling';
     add(lamp,'Warm diffuser',new CylinderGeometry(.167,.167,.012,24),diffuser,0,-.022,0).userData.renderLamp=650;
    }
    continue;
   }
   case 'downlight': {
    add(n,'Flush white bezel',new CylinderGeometry(w/2,w/2,h,24),white);
    const bulb=add(n,'Warm diffuser',new CylinderGeometry(w*.38,w*.38,.015,24),diffuser,0,-top-.01,0);
    bulb.userData.renderLamp=recipe.lumens??650;break;
   }
   default:continue;
  }
  n.geometry=empty;n.isMesh=false;n.raycast=()=>{};
 }
}
