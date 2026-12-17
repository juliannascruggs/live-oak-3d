import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {addMeasuredSite} from './site-terrain.js';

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
 el('lot-reset').onclick=reset;el('lot-back').onclick=close;
 el('scene-selector').hidden=true;panel.hidden=false;viewport.append(canvas);resize();reset();observer.observe(viewport);
 panel.dataset.ready='true';title.focus();
}
