import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {addMeasuredSite,terrainHeight} from './site-terrain.js';
import {showKinneySection} from './kinney-section.js';
import {proposeHouses} from './house-concepts.js';
import {buildableOverlay,houseMassing} from './house-massing.js';

const currency=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});
const number=new Intl.NumberFormat('en-US');

const el=id=>document.getElementById(id);
export function showLot({house,site},back){
 if(house!==null||!site?.terrain||!site.lot?.length||!Number.isFinite(site.relief_ft))throw Error('Incomplete terrain');
 const panel=el('lot-preview'), viewport=el('lot-viewport');
 const scene=new T.Scene();scene.background=new T.Color('#e9eee6');
 const group=new T.Group();group.rotation.x=-Math.PI/2;scene.add(group);
 const line=addMeasuredSite(T,group,site,site.terrain);line.visible=true;line.material.color.set('#412c14');
 // Size the view to the mapped lot plus surrounding terrain, preserving 1:1 height.
 const bounds=new T.Box3().setFromObject(group),size=bounds.getSize(new T.Vector3()), center=bounds.getCenter(new T.Vector3());
 const span=Math.max(size.x,size.y,size.z),camera=new T.PerspectiveCamera(37,1,span*.001,span*30);
 scene.add(new T.HemisphereLight('#f4f8ff','#817052',2));
 const sun=new T.DirectionalLight('#fff2dc',2.25);sun.position.copy(center).add(new T.Vector3(-.5,.95,-.4).multiplyScalar(span));sun.target.position.copy(center);scene.add(sun,sun.target);
 Object.assign(sun.shadow.camera,{left:-span*.43,right:span*.43,top:span*.43,bottom:-span*.43,near:.1,far:span*3});sun.shadow.camera.updateProjectionMatrix();
 sun.castShadow=true;sun.shadow.mapSize.set(1024,1024);sun.shadow.normalBias=.075;sun.shadow.bias=-.0002;sun.shadow.radius=2.5;
 const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.75));renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
 const controls=new OrbitControls(camera,renderer.domElement);controls.enablePan=false;controls.minDistance=span*.5;controls.maxDistance=span*7;controls.maxPolarAngle=Math.PI*.48;
 const render=()=>renderer.render(scene,camera);
 const reset=()=>{
  camera.fov=37;camera.updateProjectionMatrix();
  const h=houses[active], m=models[active];
  controls.maxPolarAngle=h?.kind==='kinney-split'?Math.PI*.5:Math.PI*.48;
  if(!m){controls.minDistance=span*.5;controls.target.copy(center);camera.position.copy(center).addScaledVector(new T.Vector3(1.05,1.05,1.55),span*Math.max(1,1/camera.aspect));}
  else if(h.kind==='kinney-split'){
   const pos=(x,y,z)=>group.localToWorld(new T.Vector3(h.origin[0]+x*h.u[0]+y*h.n[0],h.origin[1]+x*h.u[1]+y*h.n[1],z));
   const [y,z]=h.section[0];
   const eyeX=h.door.x+Math.min(20,10*camera.aspect);
   const eyeY=y+9;
   const ground=terrainHeight(site.terrain,...h.origin.map((v,i)=>v+h.u[i]*eyeX+h.n[i]*eyeY));
   const eye=(ground??z)+5.35;
   controls.target.copy(pos(h.w*.52,0,eye));
   camera.position.copy(pos(eyeX,eyeY,eye));
   camera.fov=camera.aspect<1?52:31;camera.updateProjectionMatrix();
   // Back up along the street-eye sightline until the entire house and walk fit.
   const back=camera.position.clone().sub(controls.target).normalize();
   camera.lookAt(controls.target);camera.updateMatrix();m.updateWorldMatrix(true,true);
   const right=new T.Vector3(),up=new T.Vector3();camera.matrix.extractBasis(right,up,new T.Vector3());
   const tan=Math.tan(T.MathUtils.degToRad(camera.fov/2))*.90;
   const point=new T.Vector3();let retreat=0;
   m.traverse(o=>{
    if(!o.isMesh)return;
    const a=o.geometry.attributes.position;
    for(let i=0;i<a.count;i++){
     point.fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld).sub(camera.position);
     retreat=Math.max(retreat,point.dot(back)+Math.max(Math.abs(point.dot(right))/(tan*camera.aspect),Math.abs(point.dot(up))/tan,camera.near*2));
    }
   });
   camera.position.addScaledVector(back,retreat);
   controls.minDistance=10;
  }
  else{
   group.updateMatrixWorld(true);
   const b=new T.Box3().setFromObject(m),focus=b.getCenter(new T.Vector3());
   // Show the enclosed outdoor room for the L, street entry for the others.
   const dir=new T.Vector3(h.kind==='court'?1:.68,h.kind==='court'?1.03:-1,h.kind==='court'?.31:.20).transformDirection(m.matrixWorld);
   camera.position.copy(focus).add(dir);camera.lookAt(focus);camera.updateMatrix();
   const r=new T.Vector3(), up=new T.Vector3();camera.matrix.extractBasis(r,up,new T.Vector3());
   const tan=Math.tan(T.MathUtils.degToRad(camera.fov/2));let distance=0;
   const p=new T.Vector3();
   m.traverse(o=>{if(!o.isMesh)return;if(!o.geometry.boundingBox)o.geometry.computeBoundingBox();
    const {min,max}=o.geometry.boundingBox;
    for(const x of [min.x,max.x])for(const y of [min.y,max.y])for(const z of [min.z,max.z]){
     p.set(x,y,z).applyMatrix4(o.matrixWorld).sub(focus);
     distance=Math.max(distance,p.dot(dir)+Math.max(Math.abs(p.dot(r))/(tan*camera.aspect*.90),Math.abs(p.dot(up))/(tan*.86)));
    }
   });
   controls.minDistance=Math.max(7,distance*.36);controls.target.copy(focus);camera.position.copy(focus).addScaledVector(dir,distance);
  }
  controls.update();render();
 };
 const resize=()=>{const {clientWidth:w,clientHeight:h}=viewport;if(!w||!h)return;const aspect=w/h,changed=Math.abs(camera.aspect-aspect)>.02;camera.aspect=aspect;camera.updateProjectionMatrix();renderer.setSize(w,h);if(changed&&active>=0)reset();else render();};
 const observer=new ResizeObserver(resize);
 const title=el('lot-address');title.textContent=site.address;
 el('lot-area').textContent=`${site.lot_area_sqft.toLocaleString('en-US')} sq ft`;
 el('lot-relief').textContent=`${site.relief_ft.toLocaleString('en-US')} ft`;
 el('lot-year').textContent=site.year?` (${site.year})`:'';
 const outline=el('lot-outline');outline.setAttribute('aria-pressed','true');outline.textContent='Lot outline: On';
 let lost=false;
 const close=()=>{
  observer.disconnect();controls.dispose();group.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});sun.shadow.dispose();renderer.dispose();
  canvas.remove();section.replaceChildren();panel.hidden=true;delete panel.dataset.ready;back(lost);
 };
 const canvas=renderer.domElement;
 if(['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('qa-lot'))canvas.qaStreetFrame=()=>{
  const model=models[active],p=new T.Vector3(),result={roof:[],approach:[]};
  camera.updateMatrixWorld();model.updateWorldMatrix(true,true);
  model.traverse(o=>{
   const points=result[o.userData.role==='roof'?'roof':o.userData.role==='grade-walk'?'approach':''];
   if(!points)return;
   const a=o.geometry.attributes.position;
   for(let i=0;i<a.count;i++)points.push(p.fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld).project(camera).toArray());
  });
  return result;
 };
 canvas.setAttribute('aria-label','3D terrain and mapped lot boundary');canvas.setAttribute('role','img');
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;close();},{once:true});
 controls.addEventListener('change',render);outline.onclick=()=>{line.visible=!line.visible;outline.setAttribute('aria-pressed',String(line.visible));outline.textContent=`Lot outline: ${line.visible?'On':'Off'}`;render();};
 const propose=el('lot-propose'),choices=el('lot-choices'),budget=el('lot-budget'),review=el('lot-house-review'),kept=el('lot-house-kept'),message=el('lot-proposal-message'),assumptions=el('lot-assumptions');
 const use=el('lot-use'),undo=el('lot-undo');
 const section=el('lot-section'),views=el('lot-views'),street=el('lot-street-eye'),cut=el('lot-section-view');
 let houses=[],models=[],active=-1,chosen=false,overlay,setbackNote='',legend='',showCut=false;
 function selectView(value){showCut=value;sync();if(!value)reset();}
 street.onclick=()=>selectView(false);cut.onclick=()=>selectView(true);
 function sync(){
  const h=houses[active], pilot=h?.kind==='kinney-split', sectionOn=pilot&&showCut;
  views.hidden=!pilot;section.hidden=!sectionOn;canvas.hidden=!!sectionOn;
  outline.disabled=!!sectionOn;el('lot-reset').disabled=!!sectionOn;
  street.setAttribute('aria-pressed',String(!sectionOn));cut.setAttribute('aria-pressed',String(!!sectionOn));
  if(sectionOn)showKinneySection(section,h,site.year);
  el('lot-mode').textContent=h?`${chosen?'KEPT FOR THIS VISIT':'HOUSE CONCEPT'} · ${h.name.toUpperCase()}`:'TERRAIN ONLY';
  choices.hidden=!houses.length||chosen;review.hidden=!h||chosen;kept.hidden=!chosen;use.hidden=!h||chosen;
  budget.replaceChildren();
  const label=document.createElement('strong');label.textContent=h?'Estimated house cost':'Running budget';budget.append(label);
  budget.append(h?` ${h.range.map(v=>currency.format(v)).join('–')} · House only · estimate${chosen?'':' (preview)'}`:' No design yet');
  canvas.setAttribute('aria-label',h?`3D ${h.name} concept on the mapped terrain`:'3D terrain and mapped lot boundary');
  models.forEach((m,i)=>{m.visible=i===active;choices.children[i+1].setAttribute('aria-pressed',String(i===active));});
  choices.firstElementChild?.setAttribute('aria-pressed',String(active<0));
  if(h){el('lot-house-description').textContent=h.note;el('lot-house-size').textContent=`${number.format(h.sqft)} conditioned sq ft · ${h.stories} ${h.stories===1?'story':'stories'} · ${number.format(h.footprint)} sq ft footprint · ${Math.round(h.coverage*100)}% coverage`;}
  if(overlay)overlay.visible=!h;
  el('lot-setbacks').textContent=(h?'Illustrative placement. See the setback guide in Lot only. ':legend)+setbackNote;
  render();
 }
 function addChoice(name,i){const b=document.createElement('button');b.type='button';b.textContent=name;b.onclick=()=>{if(active===i)return;active=i;sync();reset();};choices.append(b);}
 choices.replaceChildren();propose.hidden=false;message.hidden=true;assumptions.hidden=true;assumptions.querySelector('details').open=false;
 propose.onclick=()=>{
  let plan;
  try{plan=proposeHouses(site);}catch{plan={houses:[],cells:[],estimated:true};}
  propose.hidden=true;assumptions.hidden=false;
  legend=plan.cells.length?'Solid line: mapped lot. Yellow dashes: approximate placement area. ':'';
  setbackNote=`Typical setback assumptions: 25 ft front, 5 ft sides, 10 ft rear${plan.estimated?' · street side estimated':''}. Not a zoning check. Existing buildings, easements, trees and other restrictions aren’t modeled.`;
  if(plan.cells.length){overlay=buildableOverlay(plan.cells,site.terrain);group.add(overlay); }
  if(!plan.houses.length){message.hidden=false;message.textContent='Three concepts didn’t fit this lot under these assumptions. No house or cost was added.';message.tabIndex=-1;message.focus();sync();return;}
  houses=plan.houses;
  addChoice('Lot only',-1);
  models=houses.map((h,i)=>{addChoice(h.name,i);const m=houseMassing(h,site.terrain);group.add(m);return m;});
  active=0;sync();reset();choices.children[1].focus({preventScroll:true});window.scrollTo(0,0);
 };
 use.onclick=()=>{chosen=true;sync();undo.focus({preventScroll:true});};
 undo.onclick=()=>{chosen=false;active=-1;sync();reset();choices.children[0].focus({preventScroll:true});};
 el('lot-reset').onclick=reset;el('lot-back').onclick=close;
 el('scene-selector').hidden=true;panel.hidden=false;viewport.append(canvas);resize();reset();observer.observe(viewport);
 sync();panel.dataset.ready='true';title.focus({preventScroll:true});window.scrollTo(0,0);
}
