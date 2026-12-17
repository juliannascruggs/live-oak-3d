import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {addMeasuredSite} from './site-terrain.js';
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
 const sun=new T.DirectionalLight('#ffefce',2.5);sun.position.set(-1,1,-.45);scene.add(sun);
 const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.75));
 const controls=new OrbitControls(camera,renderer.domElement);controls.enablePan=false;controls.minDistance=span*.5;controls.maxDistance=span*7;controls.maxPolarAngle=Math.PI*.48;
 const render=()=>renderer.render(scene,camera);
 const reset=()=>{controls.target.copy(center);camera.position.copy(center).addScaledVector(new T.Vector3(1.05,1.05,1.55),span*Math.max(1,1/camera.aspect));controls.update();render();};
 const resize=()=>{const {clientWidth:w,clientHeight:h}=viewport;if(!w||!h)return;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h);render();};
 const observer=new ResizeObserver(resize);
 const title=el('lot-address');title.textContent=site.address;
 el('lot-area').textContent=`${site.lot_area_sqft.toLocaleString('en-US')} sq ft`;
 el('lot-relief').textContent=`${site.relief_ft.toLocaleString('en-US')} ft`;
 el('lot-year').textContent=site.year?` (${site.year})`:'';
 const outline=el('lot-outline');outline.setAttribute('aria-pressed','true');outline.textContent='Lot outline: On';
 let lost=false;
 const close=()=>{
  observer.disconnect();controls.dispose();group.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});renderer.dispose();
  viewport.replaceChildren();panel.hidden=true;delete panel.dataset.ready;back(lost);
 };
 const canvas=renderer.domElement;canvas.setAttribute('aria-label','3D terrain and mapped lot boundary');canvas.setAttribute('role','img');
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;close();},{once:true});
 controls.addEventListener('change',render);outline.onclick=()=>{line.visible=!line.visible;outline.setAttribute('aria-pressed',String(line.visible));outline.textContent=`Lot outline: ${line.visible?'On':'Off'}`;render();};
 const propose=el('lot-propose'),choices=el('lot-choices'),budget=el('lot-budget'),review=el('lot-house-review'),kept=el('lot-house-kept'),message=el('lot-proposal-message'),assumptions=el('lot-assumptions');
 const use=el('lot-use'),undo=el('lot-undo');
 let houses=[],models=[],active=-1,chosen=false;
 function sync(){
  const h=houses[active];
  el('lot-mode').textContent=h?`HOUSE CONCEPT · ${h.name.toUpperCase()}`:'TERRAIN ONLY';
  choices.hidden=!houses.length||chosen;review.hidden=!h||chosen;kept.hidden=!chosen;use.hidden=!h||chosen;
  budget.replaceChildren();
  const label=document.createElement('strong');label.textContent='Running budget';budget.append(label);
  budget.append(h?` ${h.range.map(v=>currency.format(v)).join('–')} · House only · estimate${chosen?'':' (preview)'}`:' No design yet');
  canvas.setAttribute('aria-label',h?`3D ${h.name} concept on the mapped terrain`:'3D terrain and mapped lot boundary');
  models.forEach((m,i)=>{m.visible=i===active;choices.children[i+1].setAttribute('aria-pressed',String(i===active));});
  choices.firstElementChild?.setAttribute('aria-pressed',String(active<0));
  if(h){el('lot-house-description').textContent=h.note;el('lot-house-size').textContent=`${number.format(h.sqft)} conditioned sq ft · ${h.stories} ${h.stories===1?'story':'stories'} · ${number.format(h.footprint)} sq ft footprint · ${Math.round(h.coverage*100)}% coverage`;}
  render();
 }
 function addChoice(name,i){const b=document.createElement('button');b.type='button';b.textContent=name;b.onclick=()=>{active=i;sync();};choices.append(b);}
 choices.replaceChildren();propose.hidden=false;message.hidden=true;assumptions.hidden=true;assumptions.querySelector('details').open=false;
 propose.onclick=()=>{
  let plan;
  try{plan=proposeHouses(site);}catch{plan={houses:[],cells:[],estimated:true};}
  propose.hidden=true;assumptions.hidden=false;
  el('lot-setbacks').textContent=`${plan.cells.length?'Solid line: mapped lot. Yellow dashes: approximate placement area. ':''}Typical setback assumptions: 25 ft front, 5 ft sides, 10 ft rear${plan.estimated?' · street side estimated':''}. Not a zoning check. Existing buildings, easements, trees and other restrictions aren’t modeled.`;
  if(plan.cells.length)group.add(buildableOverlay(plan.cells,site.terrain));
  if(!plan.houses.length){message.hidden=false;message.textContent='Three concepts didn’t fit this lot under these assumptions. No house or cost was added.';message.tabIndex=-1;message.focus();render();return;}
  houses=plan.houses;
  addChoice('Lot only',-1);
  models=houses.map((h,i)=>{addChoice(h.name,i);const m=houseMassing(h);group.add(m);return m;});
  // Frame the lot once; browsing alternatives never changes the camera.
  const parcelSize=Math.max(...[0,1].map(axis=>Math.max(...site.lot.map(p=>p[axis]))-Math.min(...site.lot.map(p=>p[axis]))));
  controls.minDistance=parcelSize*.55; camera.position.lerp(controls.target,.36);controls.update();
  active=0;sync();choices.children[1].focus({preventScroll:true});
 };
 use.onclick=()=>{chosen=true;sync();undo.focus({preventScroll:true});};
 undo.onclick=()=>{chosen=false;active=-1;sync();choices.children[0].focus({preventScroll:true});};
 el('lot-reset').onclick=reset;el('lot-back').onclick=close;
 el('scene-selector').hidden=true;panel.hidden=false;viewport.append(canvas);resize();reset();observer.observe(viewport);
 sync();panel.dataset.ready='true';title.focus();
}
