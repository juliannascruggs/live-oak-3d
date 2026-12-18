import {proposalPlan} from './proposal-plan.js';
import {drawProposalPlan} from './proposal-plan-ui.js';
import {lookupZoning,zoningText} from './austin-zoning.js';
import {DEFAULT_PROGRAM,readBrief,budgetVerdict,money} from './buyer-program.js';
import {keepDesign,keptURL} from './kept-designs.js';
import {matchLook,lookNote} from "./match-look.js";
import {lotPhoto} from './lot-photo.js';
import {batchFinishMeshes,conceptGrasses,finish,frameHero,lookQuality,makeConceptSky} from './concept-look.js';
import {houseCost,houseTradeoffs} from './house-comparison.js';
import {projectBudget,shopItemLine} from './project-budget.js';
import {products as shopProducts} from './shop-catalog.js';
import {siteContext,nearest} from './lot-context.js';
import {makeContext,placeStudySun} from './lot-context-scene.js';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {Line2} from 'three/addons/lines/Line2.js';
import {LineGeometry} from 'three/addons/lines/LineGeometry.js';
import {LineMaterial} from 'three/addons/lines/LineMaterial.js';
import {addMeasuredSite,terrainHeight} from './site-terrain.js';
import {lotSurface} from './lot-daylight.js';
import {showKinneySection} from './kinney-section.js';
import {featureRing} from './point-words.js';
import {proposeHouses,refineHouse,nearbyPoolRadius,poolTapCheck} from './house-concepts.js';
import {buildableOverlay,houseMassing} from './house-massing.js';
import {bloomRequest,groundBloom,bloomAtTap,bloomIdea,bloomColors,bloomName,addLotBloom} from './lot-bloom.js';

const currency=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});
const number=new Intl.NumberFormat('en-US');

const el=id=>document.getElementById(id);
export function showLot(bundle,back,kept){
 const {house,site}=bundle;
 if(house!==null||!site?.terrain||!site.lot?.length||!Number.isFinite(site.relief_ft))throw Error('Incomplete terrain');
 const panel=el('lot-preview'), viewport=el('lot-viewport');
 const scene=new T.Scene();scene.background=new T.Color('#e9eee6');
 const group=new T.Group();group.rotation.x=-Math.PI/2;scene.add(group);
 const parcel=addMeasuredSite(T,group,site,site.terrain);
 // Keep both strokes on the same mapped path and depth-test them against buildings.
 const path=Array.from(parcel.geometry.attributes.position.array,(v,i)=>i%3===2?v+.15:v);
 const line=new T.Group();
 for(const [color,linewidth,renderOrder] of [['#263221',5,1],['#fff2a0',2.8,2]]){
  const stroke=new Line2(new LineGeometry().setPositions([...path,...path.slice(0,3)]),
   new LineMaterial({color,linewidth,transparent:true,fog:false,toneMapped:false,depthWrite:false}));
  stroke.renderOrder=renderOrder;line.add(stroke);
 }
 group.remove(parcel);parcel.geometry.dispose();parcel.material.dispose();group.add(line);
 // Size the view to the mapped lot plus surrounding terrain, preserving 1:1 height.
 const bounds=new T.Box3().setFromObject(group),size=bounds.getSize(new T.Vector3()), center=bounds.getCenter(new T.Vector3());
 const c=siteContext(site), context=makeContext(c,site);group.add(context.group);
 const terrain=group.children.find(o=>o.userData.kind==='terrain');
 const surface=lotSurface(terrain,site,path);
 const mapLabel=el('lot-map-label');
 mapLabel.textContent=`Lot · ${site.lot_area_sqft>=4356?`${number.format(Math.round(site.lot_area_sqft/435.6)/100)} ac`:`${number.format(site.lot_area_sqft)} sq ft`}`;
 const worldAnchor=group.localToWorld(surface.anchor.clone()),labelPoint=new T.Vector3();
 function labelLot(){
  const show=line.visible&&active<0&&!canvas.hidden;
  labelPoint.copy(worldAnchor).project(camera);
  mapLabel.hidden=!show||Math.abs(labelPoint.x)>.84||Math.abs(labelPoint.y)>.86||Math.abs(labelPoint.z)>1;
  if(!mapLabel.hidden){mapLabel.style.left=`${(labelPoint.x+1)*50}%`;mapLabel.style.top=`${(1-labelPoint.y)*50}%`;}
 }
 const styled=new Set();context.group.traverse(o=>{if(styled.has(o.material)||!o.isMesh)return;
  if(o.userData.role==='mapped-pavement'){styled.add(o.material);finish(o.material,'asphalt');}
  if(o.userData.role==='mapped-street-edge'){styled.add(o.material);finish(o.material,'paving');}
 });
 batchFinishMeshes(context.group,new Set(["mapped-pavement","mapped-street-edge","mapped-centerline","mapped-building","recorded-tree"]));
 const span=Math.max(size.x,size.y,size.z),camera=new T.PerspectiveCamera(37,1,span*.001,span*30);
 scene.add(new T.HemisphereLight('#f4f7ff','#9b8868',1.10));
 const sun=new T.DirectionalLight('#fff3df',2.60);sun.position.copy(center).add(new T.Vector3(-.5,.95,-.4).multiplyScalar(span));sun.target.position.copy(center);scene.add(sun,sun.target);
 Object.assign(sun.shadow.camera,{left:-span*.43,right:span*.43,top:span*.43,bottom:-span*.43,near:.1,far:span*3});sun.shadow.camera.updateProjectionMatrix();
 let season='summer';
 const solar=()=>{placeStudySun(sun,center,span,c,season);sun.shadow.needsUpdate=true;};solar();
 sun.castShadow=true;sun.shadow.autoUpdate=false;sun.shadow.normalBias=.075;sun.shadow.bias=-.0002;sun.shadow.radius=2.5;
 const renderer=new T.WebGLRenderer({antialias:true});
 const quality=lookQuality(matchMedia('(pointer:coarse)').matches||innerWidth<640,devicePixelRatio);
 renderer.setPixelRatio(quality.dpr);renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;
 renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.04;renderer.outputColorSpace=T.SRGBColorSpace;
 sun.shadow.mapSize.set(quality.shadow,quality.shadow);
 const sky=makeConceptSky(renderer,span);sky.mesh.position.copy(center);scene.add(sky.mesh);
 scene.environment=sky.reflection.texture;scene.environmentIntensity=.32;
 // Keep a neutral distant fade; at the lot camera the ground retains its daylight color.
 scene.fog=new T.Fog('#e9eee6',span*3,span*10);
 const controls=new OrbitControls(camera,renderer.domElement);controls.enablePan=false;controls.minDistance=span*.5;controls.maxDistance=span*7;controls.maxPolarAngle=Math.PI*.48;
 let pending=null,frames=0,restoreQuality=null,interacting=false,userOrbit=false;
 controls.addEventListener("start",()=>{userOrbit=true;});controls.addEventListener("end",()=>{userOrbit=false;});
 const render=()=>{if(pending===null)pending=requestAnimationFrame(()=>{pending=null;highlight.visible=!!hovered&&!canvas.hidden&&(!draft||draft.op?.type==='resize');try{if(marker.visible){const distance=camera.position.distanceTo(marker.getWorldPosition(new T.Vector3()));marker.scale.setScalar(Math.max(1.5,distance*Math.tan(T.MathUtils.degToRad(camera.fov/2))*30/Math.max(1,viewport.clientHeight)));}renderer.render(scene,camera);labelLot();frames++;}finally{highlight.visible=false;}});};
 const interactiveRender=()=>{
  if(!interacting){interacting=true;renderer.setPixelRatio(Math.min(quality.dpr,.65));}
  clearTimeout(restoreQuality);
  restoreQuality=setTimeout(()=>{interacting=false;renderer.setPixelRatio(quality.dpr);render();},140);
  render();
 };
 let surroundings=false, bloomFocus=false, bloomReturn=null;
 const siteView=()=>{
   bloomFocus=false;bloomReturn=null;
  photoView.invalidate();
  surroundings=true;siteButton.setAttribute('aria-pressed','true');street.setAttribute('aria-pressed','false');
  controls.target.copy(center);controls.minDistance=span*.3;
  const lotSpan=Math.max(...site.lot.map(p=>Math.hypot(p[0]-center.x,p[1]+center.z)))*2;
  camera.clearViewOffset();camera.fov=37;camera.updateProjectionMatrix();
  camera.position.copy(center).addScaledVector(new T.Vector3(.12,1.75,.65),lotSpan*Math.max(1,1/camera.aspect));
  controls.update();render();
 };
 const reset=()=>{
   bloomFocus=false;bloomReturn=null;
  photoView.invalidate();
  surroundings=false;siteButton.setAttribute('aria-pressed','false');street.setAttribute('aria-pressed',String(!showCut));
  camera.clearViewOffset();camera.fov=37;camera.updateProjectionMatrix();
  const h=houses[active], m=models[active];
  controls.maxPolarAngle=h?.kind==='kinney-split'?Math.PI*.5:Math.PI*.48;
  if(!m){
   const target=new T.Box3().setFromBufferAttribute(line.children[0].geometry.attributes.instanceStart).applyMatrix4(group.matrixWorld).getCenter(new T.Vector3());
   const back=new T.Vector3(.65,.90,1).normalize(),right=new T.Vector3(0,1,0).cross(back).normalize(),up=back.clone().cross(right);
   const tan=Math.tan(T.MathUtils.degToRad(camera.fov/2))*.78,p=new T.Vector3();let distance=span*.55;
   for(let i=0;i<path.length;i+=3){p.set(path[i],path[i+1],path[i+2]).applyMatrix4(group.matrixWorld).sub(target);
    distance=Math.max(distance,p.dot(back)+Math.max(Math.abs(p.dot(right))/(tan*camera.aspect),Math.abs(p.dot(up))/tan));}
   controls.minDistance=span*.28;controls.target.copy(target);camera.position.copy(target).addScaledVector(back,distance);
  }
  else if(h.kind==='kinney-split'){
   const pos=(x,y,z)=>group.localToWorld(new T.Vector3(h.origin[0]+x*h.u[0]+y*h.n[0],h.origin[1]+x*h.u[1]+y*h.n[1],z));
   const [y,z]=h.section[0];
   const door=[h.origin[0]+h.u[0]*h.door.x,h.origin[1]+h.u[1]*h.door.x];
   const edge=c.street.mode==='edge'?nearest(door,c.street.paths).point:null;
   const lane=edge&&nearest(edge,c.street.centerline).point;
   const offset=edge&&lane?Math.hypot(lane[0]-edge[0],lane[1]-edge[1]):0;
   // View from across the mapped strip. The far half of the street is not inferred as geometry.
   const across=offset>1?lane.map((v,i)=>v+(v-edge[i])*Math.min(14/offset,2)):lane;
   const eyePoint=across&&terrainHeight(site.terrain,...across)!==null?across:lane;
   const zLane=eyePoint&&terrainHeight(site.terrain,...eyePoint);
   if(lane&&Number.isFinite(zLane)&&context.counts.pavement){
    const eye=zLane+5.35;
    camera.position.copy(group.localToWorld(new T.Vector3(...eyePoint,eye)));
    controls.target.copy(pos(h.w*.52,0,eye+.32));
    camera.fov=camera.aspect<1?48:39;camera.updateProjectionMatrix();
    controls.minDistance=10;controls.maxPolarAngle=Math.PI*.515;
    controls.update();render();return;
   }
   const eyeX=h.door.x+Math.min(20,10*camera.aspect);
   const eyeY=y+9;
   const ground=terrainHeight(site.terrain,...h.origin.map((v,i)=>v+h.u[i]*eyeX+h.n[i]*eyeY));
   const eye=(ground??z)+5.35;
   controls.target.copy(pos(h.w*.52,0,eye+.32));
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
   camera.fov=camera.aspect<1?48:36;
   group.updateMatrixWorld(true);
   const occluders=context.group.children.filter(o=>o.userData.role==='mapped-building');
   const rays=new T.Raycaster();
   const candidates=h.kind==='hill'?[[-.27,-1],[.3,-1],[-.65,-1],[.65,-1]]:h.kind==='court'?[[.72,1],[1,.2],[-.35,-1],[.35,-1],[-.75,.45]]:[[.42,-1],[-.42,-1],[.7,.5],[-.7,.5]];
   let best;
   for(const [lateral,side] of candidates){
    const {target,distance}=frameHero(camera,m,h,lateral,side);
    const sight=target.clone().sub(camera.position).normalize();
    const horizontal=new T.Vector3().crossVectors(sight,camera.up).normalize();
    const obscured=[-6,0,6].filter(x=>{
     const point=target.clone().addScaledVector(horizontal,x),ray=point.sub(camera.position);
     rays.set(camera.position,ray.clone().normalize());rays.far=ray.length()*.94;
     return rays.intersectObjects(occluders,false).length>0;
    }).length;
    if(!best||obscured<best.obscured)best={lateral,side,obscured};
    if(!obscured)break;
   }
   const {target,distance}=frameHero(camera,m,h,best.lateral,best.side);
   controls.minDistance=Math.max(7,distance*.36);controls.target.copy(target);
  }
  controls.update();render();
 };
 const resize=()=>{if(canvas.hidden)return;const {clientWidth:w,clientHeight:h}=viewport;if(!w||!h)return;const aspect=w/h,changed=Math.abs(camera.aspect-aspect)>.02;camera.aspect=aspect;if(camera.view?.enabled&&changed){const v=camera.view;camera.setViewOffset(v.fullHeight*aspect,v.fullHeight,0,v.offsetY,v.fullHeight*aspect,v.height);}camera.updateProjectionMatrix();if(canvas.width!==Math.floor(w*renderer.getPixelRatio())||canvas.height!==Math.floor(h*renderer.getPixelRatio()))renderer.setSize(w,h);if(changed&&bloomFocus&&(draft?.bloom||houses[active]?.bloom))frameBloom(draft?.house.bloom??houses[active].bloom);else if(changed&&active<0){if(surroundings)siteView();else reset();}else render();};
 const observer=new ResizeObserver(()=>{resize();if(!cues.hidden)flashParts();});
 const title=el('lot-address');title.textContent=site.address;
 el('lot-area').textContent=`${site.lot_area_sqft.toLocaleString('en-US')} sq ft`;
 el('lot-relief').textContent=`${site.relief_ft.toLocaleString('en-US')} ft`;
 el('lot-year').textContent=site.year?` (${site.year})`:'';
 const outline=el('lot-outline');outline.setAttribute('aria-pressed','true');outline.textContent='Lot outline: On';
 let lost=false;
 const info=document.createElement('details'), summary=document.createElement('summary'), copy=document.createElement('p'), sunButton=document.createElement('button'), siteButton=document.createElement('button');
 info.id='lot-site-context';summary.textContent='Site context & sources';info.append(summary,copy);
 const streetName=c.street.name?` (${c.street.name})`:'';
 copy.textContent=['Yellow outline: mapped lot, not a survey.',context.counts.street&&c.street.mode==='edge'?`Dark strip: City mapped street edge${streetName}, ${c.street.date??'date not supplied'}, to the mapped centerline; light strip marks a schematic verge at the mapped edge. Sidewalk and access unverified.`:context.counts.street&&c.street.mode==='centerline'?`Dark dashes: City street centerline${streetName}; pavement edge unverified.`:'Street edge not shown; frontage is approximate.',context.counts.buildings?'Pale masses: City historic footprints (2021 layer); heights are mapped estimates or a 12 ft placeholder. Not current buildings or views.':'Neighbor footprints not shown; surroundings unverified.',context.counts.trees?'Tree locations: City public tree records (March 2020). Size and species are illustrative; private trees unverified.':c.treesStatus==='missing'?'No nearby City public tree records returned. Private trees unverified.':'City tree records not shown. Private trees unverified.',c.sun?'Sun modeled for 4 pm Austin time near each solstice. House shadows only; no energy or tree-shade prediction.':'Sun data unavailable; lighting is illustrative.','Concept planting is illustrative, not an inventory or a landscape plan.',c.partial?'Some mapped records were omitted by the source.':''].filter(Boolean).join(' ');
 sunButton.type='button';sunButton.id='lot-sun';
 function sunLabel(){sunButton.textContent=`Sun: ${season} afternoon`;sunButton.setAttribute('aria-label',`Sun: ${season} afternoon. Switch to ${season==='summer'?'winter':'summer'}.`);}
 siteButton.type='button';siteButton.id='lot-context-view';siteButton.textContent='View surroundings';siteButton.onclick=()=>{siteView();syncRefinement();};
 sunLabel();sunButton.onclick=()=>{photoView.invalidate();season=season==='summer'?'winter':'summer';solar();sunLabel();render();};
 el('lot-reset').parentElement.after(info);if(c.sun)el('lot-reset').after(sunButton);if(c.street.paths.length||context.counts.buildings||context.counts.trees)el('lot-reset').after(siteButton);
 const close=()=>{
  zoningAbort.abort();planOpen=false;roomIds=[];clearRefinement();photoView.close();
  if(pending!==null)cancelAnimationFrame(pending);clearTimeout(restoreQuality);
  info.remove();sunButton.remove();siteButton.remove();
  observer.disconnect();barObserver?.disconnect();controls.dispose();group.traverse(o=>{o.geometry?.dispose();o.material?.dispose();});mapLabel.hidden=true;surface.dispose();sky.dispose();sun.shadow.dispose();renderer.dispose();
  hideCues();highlightMaterial.dispose();canvas.remove();section.replaceChildren();panel.hidden=true;delete panel.dataset.ready;back(lost);
 };
 const canvas=renderer.domElement;
 if(['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('qa-lot')){
 canvas.qaOrbitRate=async()=>{
  const start=performance.now(), count=frames, position=camera.position.clone();
  const offset=position.clone().sub(controls.target), axis=new T.Vector3(0,1,0);
  for(let i=0;i<40;i++){
   camera.position.copy(controls.target).add(offset.clone().applyAxisAngle(axis,(i+1)*.003));controls.update();interactiveRender();
   await new Promise(requestAnimationFrame);
   renderer.getContext().finish();
  }
  const fps=(frames-count)*1000/(performance.now()-start);
  camera.position.copy(position);controls.update();render();return {fps,frames:frames-count,calls:renderer.info.render.calls,backend:renderer.getContext().getParameter(renderer.getContext().getExtension("WEBGL_debug_renderer_info")?.UNMASKED_RENDERER_WEBGL??renderer.getContext().RENDERER)};
 };
 canvas.qaPointWords=()=>{
  const model=draft?.model??models[active],p=new T.Vector3(),result={camera:[camera.position.toArray(),controls.target.toArray(),camera.fov],features:{},windows:{},points:[]};
  if(!model)return result;scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);
  const project=p=>{const v=p.clone().project(camera);return [(v.x+1)/2,(1-v.y)/2];};
  model.traverse(o=>{
   if(!o.isMesh)return;const d=o.userData;
   if(d.primaryOpening){result.windows[d.opening.id]={...d.opening,screen:project(o.getWorldPosition(p))};}
   if(d.featureId)(result.features[d.featureId]??=[]).push({role:d.feature,water:!!d.water,box:new T.Box3().setFromObject(o).getSize(new T.Vector3()).toArray(),screen:project(o.getWorldPosition(p))});
  });
  for(const xy of [[25,110],[95,110],[25,45],[5,110],[95,45]]){const z=terrainHeight(site.terrain,...xy);if(z!==null)result.points.push(project(group.localToWorld(new T.Vector3(...xy,z))));}
  return result;
 };
 canvas.qaStreetFrame=()=>{
  const model=models[active],p=new T.Vector3(),result={roof:[],approach:[],frames,camera:[camera.position.toArray(),controls.target.toArray(),camera.fov]};
  if(!model)return result;
  camera.updateMatrixWorld();model.updateWorldMatrix(true,true);
  model.traverse(o=>{
   const points=result[o.userData.role==='roof'?'roof':o.userData.role==='grade-walk'?'approach':''];
   if(!points)return;
   const a=o.geometry.attributes.position;
   for(let i=0;i<a.count;i++)points.push(p.fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld).project(camera).toArray());
  });
  return result;
 };
 }
 canvas.setAttribute('aria-label','3D terrain and mapped lot boundary');canvas.setAttribute('role','img');
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true;close();},{once:true});
 controls.addEventListener('change',()=>{if(userOrbit){hideCues();hover(null);photoView.invalidate();interactiveRender();}else render();});outline.onclick=()=>{photoView.invalidate();line.visible=!line.visible;surface.setOutline(line.visible);outline.setAttribute('aria-pressed',String(line.visible));outline.textContent=`Lot outline: ${line.visible?'On':'Off'}`;render();};
 const propose=el('lot-propose'),choices=el('lot-choices'),budget=el('lot-budget'),review=el('lot-house-review'),message=el('lot-proposal-message'),assumptions=el('lot-assumptions');
 const lotOnly=el('lot-only'),compareLink=el('lot-compare-link');
 const table=choices.querySelector('table');let choiceButtons=[];
 const coarse=matchMedia('(pointer:coarse)').matches;
 const barBox=el('lot-budget-bar'),next=el('lot-next'),tryAnother=el('lot-try'),budgetToggle=el('lot-budget-toggle'),gestureHint=el('lot-gesture-hint');let hintSeen=false;
 const section=el('lot-section'),views=el('lot-views'),street=el('lot-street-eye'),cut=el('lot-section-view');
 let placementCells=[];let houses=[],models=[],active=-1,chosen=false,overlay,setbackNote='',legend='',showCut=false;
 const programForm=el('lot-program'),programOpen=el('lot-program-open'),zoningCard=el('lot-zoning-card');
 const programIds={beds:'beds',baths:'baths',sqft:'target',stories:'stories',garage:'garage',style:'style',finish:'finish',must:'must',cap:'cap',land:'land'};
 let program=kept?.design?.program, rules=kept?.design?.rules, zoning=kept?.design?.zoning;
 let zoningPending=null;
 const zoningAbort=new AbortController();
 programForm.reset();programForm.hidden=true;programOpen.textContent='Program & budget';programOpen.setAttribute('aria-expanded','false');
 zoningCard.hidden=true;zoningCard.querySelector('details').open=false;
 const programInput=k=>el(`lot-${programIds[k]}`);
 const fillProgram=(values)=>{for(const [k,v] of Object.entries(values)){const input=programInput(k);if(k==='garage')input.checked=v;else input.value=v??'';}};
 fillProgram(program??DEFAULT_PROGRAM);
 el('lot-brief-status').textContent='';
 function toggleProgram(open){programForm.hidden=!open;programOpen.setAttribute('aria-expanded',String(open));programOpen.textContent=open?'Hide program & budget':'Program & budget';if(open)el('lot-program-title').scrollIntoView({block:'nearest'});}
 programOpen.onclick=()=>toggleProgram(programForm.hidden);
 el('lot-brief-read').onclick=()=>{
  const values=readBrief(el('lot-brief').value);fillProgram(values);
  el('lot-brief-status').textContent=Object.keys(values).length?'Fields filled below. Check them before finding designs.':'No fields recognized. Fill in the details below.';
 };
 programForm.onsubmit=async e=>{
  e.preventDefault();if(zoningPending)return;
  const nextProgram=Object.fromEntries(Object.keys(programIds).map(k=>{const input=programInput(k);return [k,k==='garage'?input.checked:input.type==='number'?input.value===''?null:input.valueAsNumber:k==='stories'?Number(input.value):input.value.trim()];}));
  const submit=el('lot-program-submit');submit.disabled=true;submit.textContent='Checking City zoning…';
  zoningCard.hidden=false;el('lot-zoning').textContent='Checking the City zoning map…';
  zoningPending=lookupZoning(site,AbortSignal.any([zoningAbort.signal,AbortSignal.timeout(9000)]));
  try{const result=await zoningPending;if(zoningAbort.signal.aborted)return;
   el('lot-zoning').textContent=zoningText(result);
   if(result.status!=='mapped')return;
   if(!['edge','centerline'].includes(c.street.mode)){el('lot-zoning').textContent=zoningText(result)+' Mapped street frontage is missing; zoning-screened concepts aren’t available.';return;}
   program=nextProgram;zoning=result;rules={...result,streetPaths:c.street.centerline.length?c.street.centerline:c.street.paths};
   keptId=null;savedSignature=null;projectPanel.open=false;history.length=0;
   if(new URL(location.href).searchParams.has('design')){const u=new URL(location.href);u.searchParams.delete('design');window.history.replaceState(null,'',u);}
   toggleProgram(false);loadProposals();
  }finally{zoningPending=null;if(!zoningAbort.signal.aborted){submit.disabled=false;submit.textContent='Find designs';}}
 };
 let keptId=kept?.id,savedSignature=null;
 const keepRow=el('lot-keep-row'),keep=el('lot-keep'),keepStatus=el('lot-keep-status');
 const signature=()=>JSON.stringify({active,houses,history});
 function syncKeep(){
  keepRow.hidden=active<0||!!draft||open;
  const saved=!!keptId&&savedSignature===signature();
  keep.textContent=saved?'Keep this design':keptId?'Save changes to kept design':'Keep this design';
  keep.disabled=saved;
  const discarded=receipt==='discarded';
  keepStatus.hidden=discarded;
  keepStatus.textContent=saved?'Saved on this browser':keptId?'Changes not saved · this browser only':'Not saved · this browser only';
 }
 keep.onclick=()=>{
  if(active<0||draft)return;
  try{keptId=keepDesign(keptId,{bundle,active,houses,history,program,rules,zoning,estimate:budgetFor(active).total});savedSignature=signature();}
  catch{keepStatus.hidden=false;keepStatus.textContent='Couldn’t save in this browser. Your design is still open.';return;}
  window.history.replaceState(null,'',keptURL(keptId));
  if(receipt==='discarded'){receipt='';status.textContent='';}
  hideCues();syncRefinement();fitDock();
 };
 let planOpen=false,planLevel=0,roomIds=[];
 const planButton=el('lot-plan-open'),planBox=el('lot-plan-box'),planSvg=el('lot-plan-svg');
 function drawPlan(){
  const h=draft?.house??houses[active],model=draft?.model??models[active];
  planButton.hidden=!h||!!draft||showCut;
  if(planOpen)el('lot-photo-model').setAttribute('aria-pressed','false');
  planButton.setAttribute('aria-pressed',String(planOpen));
  el('lot-plan-tip').textContent=draft?'Preview · not applied':open?'':'Tap a room to describe a change';
  planBox.hidden=!planOpen||!h;
  if(planBox.hidden)return;
  const plan=h.plan??proposalPlan(h,program);planLevel=Math.min(planLevel,plan.levels.length-1);
  el('lot-plan-level').textContent=`${h.name} · Floor ${planLevel+1} of ${plan.levels.length} · ${Math.round(plan.levels[planLevel].gross).toLocaleString()} sq ft on this floor`;
  el('lot-plan-level-prev').disabled=planLevel===0||!!draft;
  el('lot-plan-level-next').disabled=planLevel===plan.levels.length-1||!!draft;
  el('lot-plan-note').textContent=`Whole house: ${plan.beds} bed · ${plan.baths} bath${plan.partial?' · some requested rooms do not fit':''}${plan.stairMissing?' · stair fit unresolved':''} · Schematic, not construction documents`;
  drawProposalPlan(planSvg,plan,model?.userData.planFacade??[],planLevel,roomIds,(room,multi)=>{
   if(draft)return;
   roomIds=multi?[...new Set([...roomIds,room.id])].slice(-2):[room.id];
   selectedTarget={kind:'room',id:roomIds[0],other:roomIds[1]};selected=roomIds.map(id=>plan.levels[planLevel].rooms.find(r=>r.id===id)?.name).join(' + ');spot=null;lockedMesh=null;hovered=null;
   text.value='';status.textContent='';suggestions.hidden=true;openRefinement();fitDock();
   planSvg.querySelector(`[data-room="${room.id}"]`)?.focus({preventScroll:true});
  });
 }
 function leavePlan(){planOpen=false;roomIds=[];clearRefinement();photoView.to3D();sync();resize();}
 function switchLevel(delta){if(draft)return;roomIds=[];clearRefinement();planLevel+=delta;drawPlan();}
 el('lot-plan-level-prev').onclick=()=>switchLevel(-1);el('lot-plan-level-next').onclick=()=>switchLevel(1);
 planButton.onclick=()=>{if(draft)return;if(planOpen){leavePlan();return;}clearRefinement();planOpen=true;planLevel=0;photoView.to3D();sync();fitDock();};
 const photoView=lotPhoto(renderer,scene,camera,canvas,()=>showCut||draft?null:houses[active],showing=>{canvas.hidden=planOpen||showing||!!(houses[active]?.kind==='kinney-split'&&showCut);if(!canvas.hidden)render();syncRefinement();});
 const modelButton=el('lot-photo-model'),photoButton=el('lot-photo-start');
 const modelAction=modelButton.onclick,photoAction=photoButton.onclick;
 modelButton.onclick=()=>{if(planOpen)leavePlan();else modelAction();};
 photoButton.onclick=()=>{if(planOpen)leavePlan();photoAction();};
 function selectView(value){planOpen=false;roomIds=[];clearRefinement();showCut=value;photoView.invalidate();sync();if(!value)reset();}
 street.onclick=()=>selectView(false);cut.onclick=()=>selectView(true);
 function sync(){
  const h=houses[active], pilot=h?.kind==='kinney-split', sectionOn=pilot&&showCut;
  views.hidden=!pilot;section.hidden=!sectionOn;photoView.sync();
  siteButton.disabled=!!sectionOn;sunButton.disabled=!!sectionOn;outline.disabled=!!sectionOn;el('lot-reset').disabled=!!sectionOn;
  street.setAttribute('aria-pressed',String(!sectionOn&&!surroundings));cut.setAttribute('aria-pressed',String(!!sectionOn));
  if(sectionOn)showKinneySection(section,h,site.year);
  el('lot-mode').textContent=h?`${chosen?'EDITING':'HOUSE CONCEPT'} · ${h.name.toUpperCase()}`:'TERRAIN ONLY';
  if(h)panel.dataset.house='';else delete panel.dataset.house;
  choices.hidden=!houses.length;review.hidden=!h;
  el('lot-cost-scope').textContent=program?'Priced estimate includes the house (with finishes), site work, water and sewer, permits, design and contingency. '+(program.land!==null?'Your entered land price is included.':'Land is not priced; enter a price to compare against your all-in budget.')+' Open the breakdown for unpriced work and other exclusions.':'House only excludes site work, utilities, permits, design fees, land and contingency. Priced project estimate adds site work, water and sewer lines, permits, design fees and contingency; it still excludes land, electric and gas service, survey and tree work.';
  panel.toggleAttribute('data-program-study',!!program);
  budget.replaceChildren();
  const label=document.createElement('strong');label.textContent=h?`${h.name} · House-only estimate`:'Running budget';budget.append(label);
  budget.append(h?` ${totalText(budgetFor(active).houseTotal)}`:' No design yet');
  if(h){const p=budgetFor(active),total=document.createElement('span');total.id='lot-budget-project';const amt=document.createElement('span');amt.className='lot-money';amt.textContent=totalText(p.total);total.append('Project so far (excludes unpriced work) ',amt);const ex=document.createElement('small');ex.id='lot-budget-excludes';ex.textContent=(program&&program.land!==null?'Includes entered land price · ':(program?'Land price not entered · ':'Land not included · '))+' ';const see=document.createElement('a');see.href='#lot-project';see.id='lot-budget-see';see.textContent=projectPanel.open?'Hide breakdown':'What’s in this number?';see.setAttribute('aria-controls','lot-project');see.setAttribute('aria-expanded',String(projectPanel.open));const label=o=>{see.textContent=o?'Hide breakdown':'What’s in this number?';see.setAttribute('aria-expanded',String(o));};see.onclick=e=>{e.preventDefault();if(projectPanel.open){projectPanel.open=false;label(false);return;}projectPanel.open=true;label(true);projectPanel.querySelector('summary').focus({preventScroll:true});};ex.append(see);total.append(ex);budget.append(total);}
  drawProject();
  budgetToggle.hidden=!h;
  if(h){const p=budgetFor(active);const lines=document.createElement('span');lines.className='lot-budget-headlines';for(const value of [`House: ${totalText(p.houseTotal)}`,`Project estimate: ${totalText(p.total)}`]){const row=document.createElement('span');row.textContent=value;lines.append(row);}budgetToggle.replaceChildren(lines);budgetToggle.setAttribute('aria-controls','lot-project');budgetToggle.setAttribute('aria-label',`What’s in this number? House-only estimate ${totalText(p.houseTotal)}. Project so far ${totalText(p.total)}, excluding unpriced work. ${budgetToggle.getAttribute('aria-expanded')==='true'?'Hide':'Show'} details.`);}
  else{budgetToggle.setAttribute('aria-expanded','false');barBox.classList.remove('lot-open');}
  canvas.setAttribute('aria-label',h?`3D ${h.name} concept on the mapped terrain`:'3D terrain and mapped lot boundary');
  sun.shadow.needsUpdate=true;
  models.forEach((m,i)=>{m.visible=i===active;choiceButtons[i]?.setAttribute('aria-pressed',String(i===active));});
  lotOnly.hidden=compareLink.hidden=choices.hidden;lotOnly.setAttribute('aria-pressed',String(active<0));
  for(const row of table.rows)Array.from(row.cells).slice(1).forEach((cell,i)=>cell.classList.toggle('lot-active',i===active));
  if(h){el('lot-house-description').textContent=h.note;el('lot-house-size').textContent=`${number.format(h.sqft)} conditioned sq ft · ${h.stories} ${h.stories===1?'story':'stories'} · ${number.format(h.footprint)} sq ft footprint · ${Math.round(h.coverage*100)}% coverage`;}
  const response=el('lot-context-response');
  const roles=new Set();models[active]?.traverse(o=>roles.add(o.userData.role));
  const side=k=>({front:'street side',back:'rear',left:'left side (from the street)',right:'right side (from the street)'}[k]);
  const facts=h?[h.response.street==='edge'?`Entry faces the mapped street edge${streetName}.`:h.response.street==='centerline'?`Entry faces the mapped street centerline${streetName}; pavement edge unverified.`:'Entry uses approximate frontage.',roles.has('privacy-window')?`Higher windows on the ${side(h.response.privacy)} face a nearby mapped building.`:'',roles.has('solar-screen')?`Timber screens on the ${side(h.response.shade)} respond to modeled summer afternoon sun.`:'',h.response.treeClear?'Placement keeps the roof clear of City-recorded tree points; roots and canopy are unverified.':'']:[];
  const brief=el('lot-house-program');brief.hidden=!h||!program;
  if(!brief.hidden)brief.textContent=programLine(h)+' · '+budgetVerdict(budgetFor(active).total,program);
  response.hidden=!facts.length;response.textContent=facts.join(' ');
  if(overlay)overlay.visible=!h;
  el('lot-setbacks').textContent=(h?'See the setback guide in Lot only. ':legend)+setbackNote;
  syncRefinement();render();
 }
 function selectConcept(i){if(active===i)return;planOpen=false;roomIds=[];clearRefinement();chosen=false;active=i;showCut=false;photoView.invalidate();sync();reset();flashParts();}
 lotOnly.onclick=()=>selectConcept(-1);
 el('lot-return').onclick=()=>{compareLink.focus({preventScroll:true});window.scrollTo({top:0,behavior:'instant'});};
 compareLink.onclick=e=>{e.preventDefault();el('lot-compare-scroll').scrollLeft=0;const title=el('lot-compare-title');title.focus({preventScroll:true});window.scrollTo({top:scrollY+title.getBoundingClientRect().top-barBox.offsetHeight-6,behavior:'instant'});};
 const tbody=table.tBodies[0],thead=table.tHead;
 function programLine(h){const p=h.plan??proposalPlan(h,program);return `Drawn rooms: ${p.beds} bed / ${p.baths} bath · ${number.format(h.sqft)} conditioned sq ft · ${h.stories} ${h.stories===1?'story':'stories'}${p.partial?' · fewer rooms than requested':''}${program?.stories&&program.stories!==h.stories?' · different story count':''}${program?.sqft&&Math.abs(h.sqft-program.sqft)>program.sqft*.12?' · different size':''}${program?.garage&&!h.garage?' · garage did not fit':h.garage?' · one-car garage':''}`;}
 function buildComparison(){
  thead.replaceChildren();tbody.replaceChildren();choiceButtons=[];
  const head=thead.insertRow();
  function header(row,label,scope){const th=document.createElement('th');th.scope=scope;th.textContent=label;row.append(th);return th;}
  header(head,'Concept','col');
  const rows=['House-only estimate','Priced project estimate','Privacy','Outdoor space','Slope fit'].map(label=>{const row=tbody.insertRow();header(row,label,'row');return row;});
  const programRow=program?tbody.insertRow():null;if(programRow)header(programRow,'Program fit','row');
  table.style.setProperty('--compare-width',`${92+houses.length*190}px`);
  // All thumbnails use the same lot camera, scale and light, without carrying its pose into the live 3D view.
  group.updateMatrixWorld(true);
  const thumbCamera=new T.PerspectiveCamera(37,2.4,span*.001,span*30);
  const focus=new T.Box3();for(const model of models)focus.expandByObject(model);
  const target=focus.getCenter(new T.Vector3()), range=focus.getSize(new T.Vector3()).length();
  thumbCamera.position.copy(target).addScaledVector(new T.Vector3(.5,.62,.78).normalize(),range*1.58);thumbCamera.lookAt(target);
  context.group.visible=false;line.visible=false;surface.setOutline(false);if(overlay)overlay.visible=false;
  const preview=new T.WebGLRenderTarget(288,120,{colorSpace:T.SRGBColorSpace}), buffer=new Uint8Array(288*120*4), thumb=document.createElement('canvas');
  thumb.width=288;thumb.height=120;const ctx=thumb.getContext('2d'),pixels=ctx.createImageData(288,120);
  try{houses.forEach((h,i)=>{
   const th=header(head,'','col'),img=document.createElement('img');img.alt='';img.width=288;img.height=120;
   models.forEach((m,j)=>m.visible=i===j);
   sun.shadow.needsUpdate=true;renderer.setRenderTarget(preview);renderer.render(scene,thumbCamera);renderer.readRenderTargetPixels(preview,0,0,288,120,buffer);
   for(let y=0;y<120;y++)pixels.data.set(buffer.subarray((119-y)*1152,(120-y)*1152),y*1152);
   ctx.putImageData(pixels,0,0);img.src=thumb.toDataURL();
   const b=document.createElement('button');b.type='button';b.textContent=h.name;b.onclick=()=>selectConcept(i);th.append(b,img);choiceButtons.push(b);
   let windows=false;models[i].traverse(o=>{windows ||= o.userData.role==='privacy-window';});
   const p=budgetFor(i);rows[0].insertCell().textContent=totalText(p.houseTotal);
   const rate=document.createElement('small');rate.textContent=`$${h.rate.join('–$')}/sq ft · ${number.format(h.sqft)} sq ft base + roof and covered entry allowances`+(h.look?`; ${lookNote(h)}`:'');rows[0].lastElementChild.append(rate);
   const cell=rows[1].insertCell();cell.textContent=totalText(p.total);
   const why=document.createElement('small');why.textContent=`${program?.land!=null?'Includes entered land price':'Land not priced'}${p.unpriced.some(l=>l.startsWith('Existing structures'))?' · excludes demolition':''}${program?' · excludes power, gas, survey and tree work':''}${h.bloom?' · Bloom power and footing excluded':''}`;cell.append(why);
   if(program){const verdict=document.createElement('small');verdict.className='lot-fit-line';verdict.textContent=`Likely ${money(p.total.likely)} · ${budgetVerdict(p.total,program)}`;cell.append(verdict);
    const fitCell=programRow.insertCell();fitCell.textContent=programLine(h);const detail=document.createElement('small');
    detail.textContent=`${h.height.toFixed(1)} ft tall · ${Math.ceil(h.metrics.roof)} sq ft screened building cover · ${Math.ceil(h.metrics.impervious)} sq ft screened impervious${rules.gross?` · ${Math.ceil(h.metrics.gross)} sq ft screened gross floor area`:''}. Schematic plan; construction and code review needed.`;fitCell.append(detail);
   }
   houseTradeoffs(h,site,windows).forEach((copy,j)=>rows[j+2].insertCell().textContent=copy);
  });}finally{renderer.setRenderTarget(null);preview.dispose();context.group.visible=true;line.visible=outline.getAttribute('aria-pressed')==='true';surface.setOutline(line.visible);}
 }
 thead.replaceChildren();tbody.replaceChildren();propose.hidden=false;message.hidden=true;assumptions.hidden=true;assumptions.querySelector('details').open=false;
 propose.onclick=()=>{
  loadProposals();
 };
 function loadProposals(saved){
  clearRefinement();photoView.invalidate();models.forEach(free);models=[];houses=[];active=-1;showCut=false;
  if(overlay){free(overlay);overlay=null;}
  message.hidden=true;
  let plan;
  try{plan=proposeHouses(site,{rules,program});}catch{plan={houses:[],cells:[],estimated:true};}
  propose.hidden=true;assumptions.hidden=false;
  legend=plan.cells.length?'Solid line: mapped lot. Yellow dashes: approximate placement area. ':'';
  setbackNote=`Typical setback assumptions: 25 ft front, 5 ft sides, 10 ft rear${plan.estimated?' · street side estimated':''}. Not a zoning check. Mapped context is approximate. Verify easements, trees and other restrictions separately.`;
  if(program){
   zoningCard.hidden=false;el('lot-zoning').textContent=zoningText(zoning);
   legend=plan.cells.length?'Yellow dashes: mapped setback envelope (approximate). ':'';
   setbackNote='Early feasibility screen, not a survey or approval. Proposed roof and modeled paving were screened against the mapped limits.';
  }
  placementCells=plan.cells;
  if(plan.cells.length){overlay=buildableOverlay(plan.cells,site.terrain);group.add(overlay); }
  if(!saved&&!plan.houses.length){message.hidden=false;message.textContent=program?'None of the one-home concepts fit this parcel screen. Review frontage or try a different lot; no estimate was added.':'No concept fit this lot under these assumptions. No house or cost was added.';message.tabIndex=-1;message.focus();sync();return;}
  houses=saved?.houses??plan.houses;
  if(saved)history.push(...saved.history);
  models=houses.map(makeModel);
  active=saved?.active??0;chosen=!!saved;
  if(program&&houses.length<3){message.hidden=false;message.textContent=`${houses.length} ${houses.length===1?'concept fits':'concepts fit'} the mapped screen. Options that crossed a limit were left out.`;}
  if(saved)savedSignature=signature();
  buildComparison();sync();resize();reset();flashParts();if(!saved)compareLink.focus({preventScroll:true});window.scrollTo(0,0);
 }
 function makeModel(h){
   const m=houseMassing(h,site.terrain);batchFinishMeshes(m,new Set(["grade-walk","window","privacy-window","entry-step","interior-step","plinth","terrace","overhang"]));group.add(m);
   if(h.kind==='kinney-split'){
    // Small proposed tufts flank the modeled approach, not the mapped street/verge.
    const plants=[];
    for(let j=1;j<h.walkRows.length-1;j+=2){
     const row=h.walkRows[j];
     for(const [edge,sign] of [[row[0],-1],[row[2],1]]){
      const [x,y]=edge;const xx=x+sign*(.72+(j%3)*.18);
      const xy=h.origin.map((q,i)=>q+h.u[i]*xx+h.n[i]*y);
      const z=terrainHeight(site.terrain,...xy);
      if(z!==null){
       // Ray parity against the parcel; allow a small margin for the mature grass tuft.
       const inside=(e,n)=>site.lot.reduce((ok,a,i)=>{const b=site.lot[(i+1)%site.lot.length];return ((a[1]>n)!==(b[1]>n)&&e<(b[0]-a[0])*(n-a[1])/(b[1]-a[1])+a[0])?!ok:ok;},false);
       if([[.55,0],[-.55,0],[0,.55],[0,-.55]].every(([a,b])=>inside(xy[0]+a,xy[1]+b)))plants.push([xx,y,z-h.base,.47+(j%5)*.085]);
      }
     }
    }
    const planting=conceptGrasses(plants);if(planting)m.add(planting);
   }
   addLotBloom(m,h);
   return m;
 }
 // On phones the estimate is one tappable line; details open below it (desktop always shows them).
 budgetToggle.onclick=()=>{projectPanel.open=!projectPanel.open;if(projectPanel.open)projectPanel.querySelector('summary').focus({preventScroll:true});};
 // "Try another design" leaves editing and returns to the side-by-side concepts.
 tryAnother.onclick=()=>{planOpen=false;roomIds=[];clearRefinement();photoView.to3D();chosen=false;sync();compareLink.click();};
 const form=el('lot-refine-form'), text=el('lot-refine-text'), trigger=el('lot-refine-open'), target=el('lot-refine-target');
 const suggestions=el('lot-refine-suggestions');
 const status=el('lot-refine-status'), decision=el('lot-refine-decision'), undoEdit=el('lot-refine-undo'), apply=el('lot-refine-apply');
 const lookEditor=matchLook(()=>{hideShop();open=false;spot=null;selected='';selectedTarget=null;lockedMesh=null;hovered=null;syncRefinement();},look=>{const h=houses[active];if(!h||draft||showCut)return;const next={...h,look};Object.assign(next,houseCost(next));createDraft(h,{house:next,label:'Matched look'});});
 const history=[];let draft=null,receipt='',spot=null,selected='',selectedTarget=null,lockedMesh=null,press=null,open=false,pointers=new Set();
 const marker=new T.Mesh(new T.RingGeometry(.62,1,48),new T.MeshBasicMaterial({color:0xffffff,side:T.DoubleSide,depthTest:false,depthWrite:false}));
 marker.visible=false;marker.renderOrder=9;group.add(marker);
 const poolGhost=new T.LineLoop(new T.BufferGeometry(),new T.LineBasicMaterial({color:0x175ec0,depthTest:false,transparent:true,opacity:.85}));poolGhost.visible=false;poolGhost.renderOrder=8;group.add(poolGhost);
 const markerCore=new T.Mesh(new T.CircleGeometry(.61,32),new T.MeshBasicMaterial({color:0x175ec0,side:T.DoubleSide,depthTest:false,depthWrite:false}));markerCore.renderOrder=10;marker.add(markerCore);
 const free=m=>{m.removeFromParent();const materials=new Set();m.traverse(o=>{o.geometry?.dispose();if(o.material&&o.userData.role!=='lot-bloom')materials.add(o.material);});materials.forEach(m=>m.dispose());};
 const totalText=t=>`${currency.format(t.low)}–${currency.format(t.high)}`;
 // Committed budget for concept i: measured from the concept as first proposed, listing applied changes.
 function budgetFor(i,house=houses[i],extra){
  const past=history[i]??[],base=past.length?past[0].before:house;
  const shopPick=l=>/^Shop this: /.test(l);
  return projectBudget(site,house,{base,program,changes:[...past.map(x=>x.label),...(extra?[extra]:[])].filter(l=>!shopPick(l)&&l!=='Bloom sculpture')});
 }
 const barObserver=new ResizeObserver(()=>requestAnimationFrame(()=>{if(!barBox.isConnected||panel.hidden)return;panel.style.setProperty('--lot-bar-h',`${Math.ceil(barBox.getBoundingClientRect().height)+8}px`);if(draft)sizeDecision();
  else if(!open&&!keepRow.hidden)sizeApplied();}));barObserver.observe(barBox);
 const projectPanel=el('lot-project'),projectTable=el('lot-project-table'),projectPreview=el('lot-project-preview');
 el('lot-budget-back').onclick=()=>{projectPanel.open=false;viewport.scrollIntoView({block:'start',behavior:'instant'});(planOpen?planButton:trigger).focus({preventScroll:true});};
 projectPanel.addEventListener('toggle',()=>{
  budgetToggle.setAttribute('aria-expanded',String(projectPanel.open));
  el('lot-budget-back').hidden=!projectPanel.open;
  const see=el('lot-budget-see');if(see){see.textContent=projectPanel.open?'Hide breakdown':'What’s in this number?';see.setAttribute('aria-expanded',String(projectPanel.open));}
  if(projectPanel.open&&!projectPanel.hidden){
   // Anchor the summary below the actual pinned bar, not the center of the tall details panel.
   requestAnimationFrame(()=>{if(projectPanel.open){const top=projectPanel.getBoundingClientRect().top+scrollY-barBox.getBoundingClientRect().height-8;window.scrollTo({top:Math.max(0,top),behavior:'instant'});}});
  }
 });
 function drawProject(){
  const h=houses[active],scope=el('lot-budget-scope'),pendingBudget=el('lot-budget-decision');
  projectPanel.hidden=scope.hidden=!h;pendingBudget.hidden=!draft||!h;
  if(!h)return;
  const p=budgetFor(active),body=projectTable.tBodies[0];body.replaceChildren();let group='';
  const demo=p.lines.find(l=>l.id==='demolition');
  const excluded=[...(program?.land!=null?[]:['land']),...(!demo?.priced?['demolition']:[]),'power/gas','survey','trees',...(h.bloom||draft?.bloom?['Bloom power & footing']:[])];
  scope.textContent=`Applied design + site & fees. Not included: ${excluded.join(', ')}. ${program?'Early zoning screen.':'Not a zoning check.'}`;
  scope.title=`House and site allowances, permits, design and contingency; ${program?'early zoning screen':'not a zoning check'}.`;
  if(draft){
   const next=budgetFor(active,draft.house,draft.label).total;
   const lo=next.low-p.total.low,hi=next.high-p.total.high;
   pendingBudget.textContent=`Preview ${totalText(next)} · ${lo===hi?(lo?signed(lo):'no change'):`${signed(lo)} low / ${signed(hi)} high`}`;
  }else pendingBudget.textContent='';
  for(const l of p.lines){
   if(l.group!==group){group=l.group;const g=body.insertRow();g.className='lot-project-group';const th=document.createElement('th');th.colSpan=2;th.scope='rowgroup';th.textContent=group;g.append(th);}
   const row=body.insertRow();row.dataset.line=l.id;const th=document.createElement('th');th.scope='row';th.textContent=l.label;
   const basis=document.createElement('small');basis.textContent=l.basis+' ';
   if(l.source){const a=document.createElement('a');Object.assign(a,{href:l.source,target:'_blank',rel:'noopener noreferrer',textContent:'Source ↗'});basis.append(a);}
   if(l.creditSource){const a=document.createElement('a');Object.assign(a,{href:l.creditSource,target:'_blank',rel:'noopener noreferrer',textContent:' · Allowance source ↗'});basis.append(a);}
   th.append(basis);row.append(th);
   const td=row.insertCell();
   if(!l.priced)td.textContent='Not priced';
   else if(l.low===l.high)td.textContent=currency.format(l.low);
   else td.textContent=`${currency.format(l.low)}–${currency.format(l.high)}`;
  }
  const subtotal=el('lot-house-reconcile');
  const change=p.lines.find(l=>l.id==='changes'),original=p.lines.find(l=>l.id==='house'),rooms=p.lines.filter(l=>l.id.startsWith('room:'));
  subtotal.hidden=!change.low&&!change.high&&!rooms.length;
  subtotal.textContent=subtotal.hidden?'':`House only after applied edits: ${totalText(p.houseTotal)}. House construction as proposed: ${totalText(original)}. Applied edits: ${spread(p.houseTotal.low-original.low,p.houseTotal.high-original.high)}.`;
  el('lot-project-total').textContent=totalText(p.total);
  el('lot-project-likely-row').hidden=!program;el('lot-project-likely').textContent=program?money(p.total.likely):'';
  el('lot-project-summary').textContent=`What’s in this number? · ${h.name}`;
  el('lot-project-excluded').textContent=`Not included: ${p.excluded.join(', ')}.${program?' *Likely is the midpoint of the priced range, not a quote.':''}`;
  if(draft&&draft.index===active){const next=budgetFor(active,draft.house,draft.label);projectPreview.hidden=false;if(draft.shop)shopPrice(projectPreview,'Not applied yet',p.total,next.total,{line:next.lines.find(l=>l.id===`shop:${draft.shop}`)});else projectPreview.textContent=`Preview, not applied: priced project estimate ${totalText(next.total)} (${spread(next.total.low-p.total.low,next.total.high-p.total.high)}).`;}
  else{projectPreview.hidden=true;projectPreview.textContent='';}
 }
 const cues=el('lot-part-cues');let cueTimer,hovered=null;
 const highlightMaterial=new T.MeshBasicMaterial({color:0x77e5ab,transparent:true,opacity:.38,depthWrite:false,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2});
 const highlight=new T.Mesh(undefined,highlightMaterial);highlight.matrixAutoUpdate=false;highlight.visible=false;highlight.renderOrder=8;scene.add(highlight);
 const hideCues=()=>{clearTimeout(cueTimer);cues.hidden=true;cues.replaceChildren();};
 const hover=hit=>{
  if(draft?.op?.type==='resize')return;
  const mesh=hit?.point?null:hit?.mesh??(open?lockedMesh:null);
  canvas.style.cursor=hit?'pointer':'';
  if(mesh===hovered)return;
  hovered=mesh;
  if(mesh){highlight.geometry=mesh.geometry;highlight.matrix.copy(mesh.matrixWorld);highlight.matrixWorldNeedsUpdate=true;}
  render();
 };
 const partName=role=>({'arrival-court':'Arrival court','court-planting':'Court planting','limestone-pavilion':'Limestone pavilion','cedar-wing':'Cedar wing','roof':'Roof','roof-skin':'Roof','plinth':'Stone plinth','terrace':'Terrace','overhang':'Overhang','street-entry':'Door','door-detail':'Door','entry-landing':'Porch','upper-floor':'Upper floor','garage':'Garage','court-soffit':'Courtyard terrace','window':'Windows','privacy-window':'Windows','wall':'Walls','porch':'Porch','concept-plant':'Landscaping'})[role];
 const partRay=new T.Raycaster(),partNdc=new T.Vector2();
 function pickPart(x,y){
  partRay.setFromCamera(partNdc.set(x*2-1,1-y*2),camera);
  const hit=partRay.intersectObject(models[active],true).find(hit=>hit.object.isMesh);
  const ground=partRay.intersectObject(terrain)[0];
  const neighbor=partRay.intersectObjects(context.group.children.filter(o=>o.userData.role==='mapped-building'))[0];
  if(neighbor&&neighbor.distance<Math.min(hit?.distance??Infinity,ground?.distance??Infinity))return null;
  if(hit&&(!ground||hit.distance<ground.distance+.04)){
   const data=hit.object.userData,role=data.role,name=partName(role)||'House';
   if(role==='lot-bloom'){const b=houses[active].bloom;return {name:'Bloom',point:b.point,z:b.z};}
   if(data.opening){const o=data.opening;return {name:`Window · ${o.side} · ${o.floor===2?'upper':'ground'} · ${o.width.toFixed(1)} × ${o.height.toFixed(1)} ft`,mesh:hit.object,target:{kind:'window',id:o.id,opening:o}};}
   if(data.featureId)return {name:data.feature[0].toUpperCase()+data.feature.slice(1),mesh:hit.object,target:{kind:'feature',id:data.featureId,feature:data.feature}};
   if(role==='concept-plant'){
    const p=group.worldToLocal(hit.point.clone());return {name,point:[p.x,p.y],z:terrainHeight(site.terrain,p.x,p.y)??p.z};
   }
   return {name,mesh:hit.object};
  }
  if(!ground)return null;
  const p=group.worldToLocal(ground.point.clone());
  const inside=site.lot.reduce((ok,a,i)=>{const b=site.lot[(i+1)%site.lot.length];return ((a[1]>p.y)!==(b[1]>p.y)&&p.x<(b[0]-a[0])*(p.y-a[1])/(b[1]-a[1])+a[0])?!ok:ok;},false);
  return inside?{name:'Lot spot',point:[p.x,p.y],z:p.z,target:{kind:'lot',point:[p.x,p.y]}}:null;
 }
 function flashParts(){
  hideCues();if(!models[active]||showCut||canvas.hidden||draft)return;
  scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);
  const byPart=new Map(),v=new T.Vector3();
  const candidate=(name,projection)=>{
   const x=(projection.x+1)/2,y=(1-projection.y)/2;
   if(x<.10||x>.90||y<.06||y>.87||Math.abs(projection.z)>1||(name==='Windows'?pickPart(x,y)?.target?.kind!=='window'&&pickPart(x,y)?.name!==name:pickPart(x,y)?.name!==name))return;
   if(!byPart.has(name))byPart.set(name,[]);byPart.get(name).push([x,y]);
  };
  models[active].traverse(mesh=>{
   const name=mesh.userData.opening?'Windows':partName(mesh.userData.role);if(!mesh.isMesh||!name||(byPart.get(name)?.length??0)>=16)return;
   if(mesh.isInstancedMesh){
    const matrix=new T.Matrix4();for(let i=0;i<mesh.count;i+=4){mesh.getMatrixAt(i,matrix);candidate(name,v.setFromMatrixPosition(matrix).applyMatrix4(mesh.matrixWorld).project(camera));}
   }else{
    // Triangle centroids lie on the surface, including sloped roofs and boxes around openings.
    const geo=mesh.geometry,p=geo.attributes.position,idx=geo.index;
    const a=new T.Vector3(),b=new T.Vector3();
    for(let i=0;i<(idx?.count??p.count);i+=3){
     const at=j=>idx?idx.getX(i+j):i+j;
     candidate(name,v.fromBufferAttribute(p,at(0)).add(a.fromBufferAttribute(p,at(1))).add(b.fromBufferAttribute(p,at(2))).multiplyScalar(1/3).applyMatrix4(mesh.matrixWorld).project(camera));
     if((byPart.get(name)?.length??0)>=16)break;
    }
   }
  });
  for(const y of [.69,.78,.57,.47,.35,.85,.25])for(const x of [.48,.32,.62,.22,.76,.12,.88]){
   if(pickPart(x,y)?.name==='Lot spot'){if(!byPart.has('Lot spot'))byPart.set('Lot spot',[]);byPart.get('Lot spot').push([x,y]);}
  }
  const ranks=new Map();
  // A highlighted lot spot should actually accommodate the suggested edit.
  // Project checked ground points too: a narrow rear yard can fall between screen-grid samples.
  const h=houses[active],poolAt=poolTapCheck(site,h,rules);
  for(const cell of placementCells){const p=cell.reduce((a,b)=>[a[0]+b[0]/4,a[1]+b[1]/4],[0,0]);const z=terrainHeight(site.terrain,...p);if(z!==null)candidate('Lot spot',v.set(...p,z).applyMatrix4(group.matrixWorld).project(camera));}
  function lotCueRank(uv){if(!ranks.has(uv)){const p=pickPart(...uv)?.point;const fit=p&&poolAt(p);const bloom=p&&!bloomAtTap(site,h,p).error;ranks.set(uv,(fit?(288-fit.width*fit.depth)/288:10)+(bloom?0:20)+Math.abs(uv[0]-.5)*.2);}return ranks.get(uv);}
  const placed=[];
  for(const name of ['Windows','Lot spot','Roof','Door','Arrival court','Limestone pavilion','Cedar wing','Court planting','Walls','Porch','Stone plinth','Terrace','Overhang','Courtyard terrace','Garage','Landscaping']){
   const point=byPart.get(name)?.sort((a,b)=>name==='Lot spot'?lotCueRank(a)-lotCueRank(b):Math.abs(a[0]-.5)-Math.abs(b[0]-.5)).find(([x,y])=>placed.every(p=>Math.abs(x-p.x)*viewport.clientWidth>(name.length+p.name.length)*3.6+25||Math.abs(y-p.y)*viewport.clientHeight>25));
   if(!point)continue;
   const [x,y]=point,s=document.createElement('span');s.dataset.part=name;s.textContent=name==='Lot spot'&&lotCueRank(point)<1?'Pool / Bloom spot':name;
   s.style.left=`${x*100}%`;s.style.top=`${y*100}%`;cues.append(s);placed.push({x,y,name});
  }
  if(!placed.length){syncRefinement();return;}
  cues.hidden=false;syncRefinement();cueTimer=setTimeout(()=>{hideCues();syncRefinement();},2000);
 }
 function syncRefinement(){
  const focusedBloom=bloomFocus&&(draft?.bloom?draft.house.bloom:houseBloom());
  el('lot-bloom-back').hidden=!focusedBloom||canvas.hidden;
  el('lot-view-state').hidden=active<0||canvas.hidden;el('lot-view-state').textContent=focusedBloom?`Bloom close-up · ${bloomName(focusedBloom.idea)}${draft?.bloom?' · Not applied':''}`:draft?.shop?'Current 3D · estimate preview only':draft?'Preview · not applied':spot?'Current · selected location':'Current design';
  if(!spot||draft||!open)el('lot-fit-message').hidden=true;
  const h=houses[active];el('lot-place-view').hidden=planOpen;panel.classList.toggle('lot-applied-fit',!!h&&!open&&!draft);el('lot-refine').hidden=!h||showCut||(canvas.hidden&&!planOpen);
  form.hidden=!open||!h||!!draft;el('lot-look-open').hidden=shopOpen.hidden=!!draft||planOpen;if(draft||!h)hideShop();
  target.textContent=open&&h?(selected||'Whole house'):'';
  text.placeholder=planOpen?'Make this room bigger':selectedTarget?.kind==='lot'?'Put a pool here':selectedTarget?.kind==='window'?'Make this window bigger':selectedTarget?.kind==='feature'?'Remove this':'Make it a flat roof';
  panel.toggleAttribute('data-composing',!form.hidden);
  panel.toggleAttribute('data-decision',!!draft);
  syncKeep();
  el('lot-bloom-panel').hidden=!draft?.bloom;
   const bloomResult=el('lot-bloom-result'),bloom=houseBloom();
   bloomResult.hidden=!!draft||open||showCut||canvas.hidden||!h||(!bloom&&!status.textContent.startsWith('Bloom removed'));
   panel.toggleAttribute('data-bloom-result',!bloomResult.hidden);
   el('lot-bloom-result-title').textContent=bloom?`Bloom sculpture · ${bloomName(bloom.idea)}`:'Bloom removed · house restored';
   el('lot-bloom-edit').textContent=bloom?'Change Bloom':'Add a Bloom';
   el('lot-bloom-view').hidden=!bloom||bloomFocus;
   el('lot-bloom-view').textContent='Focus on Bloom';
  decision.hidden=!draft;apply.textContent=draft?.bloom?'Apply Bloom':draft?.label==='Matched look'?'Apply look':draft?.shop?'Apply to estimate':'Apply change';el('lot-refine-preview').disabled=!!draft||!el('lot-fit-message').hidden;
  undoEdit.hidden=!!draft||!history[active]?.length;
  const lastEdit=history[active]?.at(-1)?.label??'';undoEdit.textContent=lastEdit==='Bloom sculpture'?'Undo Bloom sculpture':/^Shop this: /.test(lastEdit)?`Undo ${lastEdit.replace(/^Shop this: /,'')}`:'Undo last change';
  const movedPool=draft?.op?.type==='add_feature'&&draft.op.feature==='pool'&&draft.adjustment?.distance>0;
  marker.visible=!!spot&&(!draft||movedPool);
  poolGhost.visible=!!movedPool;
  if(movedPool){const original={...draft.op,point:spot},points=featureRing(h,original).map(([x,y])=>new T.Vector3(x,y,(terrainHeight(site.terrain,x,y)??marker.position.z)+.22));poolGhost.geometry.dispose();poolGhost.geometry=new T.BufferGeometry().setFromPoints(points);}
  next.hidden=!h||showCut||!!draft||planOpen;trigger.hidden=open;trigger.setAttribute('aria-expanded',String(open));
  canvas.setAttribute('aria-describedby',draft?'lot-refine-status':open?'lot-refine-hint':'lot-gesture-hint');
  el('lot-refine-hint').textContent=planOpen?'Tap a room, then describe the change (or use your keyboard’s mic).':'Tap a lot spot or house part, then describe the change.';
  drawPlan();panel.toggleAttribute('data-plan',planOpen);
  const picking=open&&!selected;gestureHint.textContent=picking?`${coarse?'Tap':'Click'} the part you want to change`:cues.hidden?'Drag to rotate · Edit this house to make changes':`Edit this house or ${coarse?'tap':'click'} a highlighted part`;
  if(!h||showCut||canvas.hidden||draft){hideCues();if(!draft||draft.op?.type!=='resize')hover(null);}
  gestureHint.hidden=(hintSeen&&!picking)||!h||showCut||canvas.hidden||!!draft||!!focusedBloom;
 }
 function houseBloom(){return houses[active]?.bloom;}
 function cameraPose(){return {position:camera.position.clone(),target:controls.target.clone(),min:controls.minDistance,projection:{...camera.view},fov:camera.fov,surroundings};}
 function restorePose(view){
  controls.minDistance=view.min;controls.target.copy(view.target);camera.position.copy(view.position);camera.fov=view.fov??camera.fov;
  const p=view.projection;if(p?.enabled)camera.setViewOffset(p.fullHeight*camera.aspect,p.fullHeight,0,p.offsetY,p.fullHeight*camera.aspect,p.height);else camera.clearViewOffset();
  if(view.surroundings!==undefined){surroundings=view.surroundings;siteButton.setAttribute('aria-pressed',String(surroundings));street.setAttribute('aria-pressed',String(!surroundings&&!showCut));}
  camera.updateProjectionMatrix();controls.update();render();
 }
 function frameBloom(b){if(!b)return;if(!bloomFocus)bloomReturn=cameraPose();bloomFocus=true;surroundings=false;const center=group.localToWorld(new T.Vector3(...b.point,b.z+2.35));controls.target.copy(center);controls.minDistance=4;camera.clearViewOffset();camera.fov=37;camera.updateProjectionMatrix();camera.position.copy(center).addScaledVector(new T.Vector3(4,3,8).normalize(),Math.max(12,9/camera.aspect));controls.update();render();}
 el('lot-bloom-view').onclick=()=>{frameBloom(houseBloom());syncRefinement();el('lot-bloom-back').focus({preventScroll:true});};
 el('lot-bloom-back').onclick=()=>{const view=bloomReturn;bloomFocus=false;bloomReturn=null;if(view)restorePose(view);else reset();syncRefinement();(draft?.bloom?el('lot-bloom-next'):el('lot-bloom-view')).focus({preventScroll:true});};
 el('lot-bloom-edit').onclick=()=>{const h=houses[active];if(h.bloom){const bloom=structuredClone(h.bloom);createDraft(h,{house:{...h,bloom},label:'Bloom sculpture',bloom:true});}else{trigger.click();text.value='make a Bloom here';}};
 function restoreBloomView(d){if(!d.view)return;bloomFocus=false;bloomReturn=null;restorePose(d.view);}
 function framePool(f,original){const p=group.localToWorld(new T.Vector3(...f.point,f.top));const q=original?group.localToWorld(new T.Vector3(...original,terrainHeight(site.terrain,...original)??f.top)):p;const target=p.clone().lerp(q,.5);controls.target.copy(target);controls.minDistance=5;camera.clearViewOffset();const distance=Math.max(34,(Math.hypot(f.width+4,f.depth+4)+p.distanceTo(q))/Math.min(1,camera.aspect)*1.9);camera.position.copy(target).addScaledVector(new T.Vector3(.08,1,.32).normalize(),distance);controls.update();render();}
 function dropDraft(){
  if(!draft)return;
  restoreBloomView(draft);hovered=null;free(draft.model);draft=null;if(models[active])models[active].visible=true;hover(null);drawProject();
  sun.shadow.needsUpdate=true;photoView.sync();render();
 }
 function clearRefinement(){roomIds=[];hideCues();hover(null);lookEditor.hide(true);hideShop();dropDraft();open=false;text.value='';selected='';spot=null;selectedTarget=null;lockedMesh=null;hovered=null;receipt='';status.textContent='';suggestions.replaceChildren();suggestions.hidden=true;syncRefinement();render();}
 function openRefinement(){lookEditor.hide(false);hideShop();open=true;if(!chosen){chosen=true;sync();}else syncRefinement();}
 // Open the editor and show the model, field and Preview at the same time.
  trigger.onclick=()=>{
  photoView.to3D();openRefinement();
  fitDock();flashParts();
  if(coarse)el('lot-refine-hint').focus({preventScroll:true});else text.focus({preventScroll:true});
 };
 el('lot-place-view').onclick=()=>{
  // Use the mapped parcel, rather than the street-eye hero, to choose outdoor locations.
  const pts=site.lot.map(p=>group.localToWorld(new T.Vector3(...p,terrainHeight(site.terrain,...p)??0)));
  const box=new T.Box3().setFromPoints(pts),mid=box.getCenter(new T.Vector3()),sz=box.getSize(new T.Vector3());
  bloomFocus=false;bloomReturn=null;
  camera.clearViewOffset();camera.fov=37;camera.updateProjectionMatrix();controls.minDistance=5;
  controls.target.copy(mid);camera.position.copy(mid).add(new T.Vector3(0,Math.max(sz.x/camera.aspect,sz.z)*1.8,0.1));controls.update();
  hideCues();fitDock();flashParts();render();
 };
 el('lot-refine-close').onclick=()=>{clearRefinement();(planOpen?planButton:trigger).focus({preventScroll:true});};
 canvas.addEventListener('pointerdown',e=>{
  hideCues();syncRefinement();pointers.add(e.pointerId);
  press=e.button===0&&pointers.size===1?[e.pointerId,e.clientX,e.clientY,pickEvent(e)]:null;
  hover(press?.[3]);
 });
 function pickEvent(e){
  if(active<0||showCut||canvas.hidden||draft)return null;
  const r=canvas.getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
  if(x<0||x>1||y<0||y>1)return null;
  scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);return pickPart(x,y);
 }
 canvas.addEventListener('pointermove',e=>{
  if(pointers.size){if(!press||Math.hypot(e.clientX-press[1],e.clientY-press[2])>7){press=null;hover(null);}return;}
  if(e.pointerType==='mouse')hover(pickEvent(e));
 });
 canvas.addEventListener('pointerleave',()=>hover(null));
 canvas.addEventListener('pointercancel',e=>{pointers.delete(e.pointerId);press=null;hover(null);});
 canvas.addEventListener('pointerup',e=>{
  pointers.delete(e.pointerId);
  const start=press;press=null;hover(null);
  if(!start||start[0]!==e.pointerId||Math.hypot(e.clientX-start[1],e.clientY-start[2])>7)return;
  const hit=start[3];if(!hit)return;
  hintSeen=true;spot=hit.point??null;selected=hit.name;selectedTarget=hit.target??null;lockedMesh=hit.mesh??null;hover(hit);
  if(spot)marker.position.set(...spot,hit.z+.12);
  el('lot-fit-message').hidden=true;status.textContent='';suggestions.replaceChildren();suggestions.hidden=true;openRefinement();render();
  fitDock();
 });
 text.oninput=()=>{el('lot-fit-message').hidden=true;if(draft)dropDraft();receipt='';status.textContent='';suggestions.replaceChildren();suggestions.hidden=true;syncRefinement();};
 form.onsubmit=e=>{
  e.preventDefault();if(draft||active<0||showCut)return;
  receipt='';
  const h=houses[active];
  if(planOpen&&!selectedTarget){status.textContent='Tap a room on the plan first.';return;}
   if(!planOpen&&bloomRequest(text.value)){
   const bloom=selected==='Bloom'&&h.bloom?structuredClone(h.bloom):groundBloom(site,h,spot);if(bloom.error){status.textContent=bloom.error;return;}
   el('lot-bloom-text').value='';el('lot-bloom-status').textContent='';
   createDraft(h,{house:{...h,bloom},label:'Bloom sculpture',bloom:true});return;
  }
  const result=refineHouse(site,h,text.value,spot,{rules,program,selected,target:selectedTarget});
  if(!result.house){status.textContent=result.error;const pool=/pool/i.test(text.value)&&selectedTarget?.kind==='lot';if(pool&&result.alternatives){const notice=el('lot-fit-message');notice.hidden=false;notice.textContent=result.alternatives.length?`No pool fit within ${nearbyPoolRadius} ft. Try a schematic fit below (site verification needed).`:'No modeled pool fit found. Try smaller dimensions or another location.';notice.textContent+=' '+result.error.replace(/ Try (a smaller size or another|a flatter) spot\.$/,'');status.textContent='';suggestions.replaceChildren(...result.alternatives.map(a=>{const b=document.createElement('button');b.type='button';b.textContent=`Preview ${a.label} · ${Math.round(Math.hypot(a.point[0]-spot[0],a.point[1]-spot[1]))} ft away`;b.onclick=()=>createDraft(h,{...a,adjustment:{distance:Math.hypot(a.point[0]-spot[0],a.point[1]-spot[1]),turned:a.turned,resized:a.house.features.at(-1).width!==a.op.width||a.house.features.at(-1).depth!==a.op.depth}});return b;}));const quick=(title,run)=>{const b=document.createElement('button');b.type='button';b.textContent=title;b.onclick=run;return b;};suggestions.append(quick('Try a smaller one',()=>{text.value='Put an 8 × 16 ft pool here';text.oninput();form.requestSubmit();}),quick('Pick another spot',()=>{el('lot-fit-message').hidden=true;suggestions.hidden=true;status.textContent='Tap another spot on the lot.';el('lot-refine-preview').disabled=false;viewport.scrollIntoView({block:'start'});}));suggestions.hidden=false;el('lot-refine-preview').disabled=true;suggestions.querySelectorAll('button').forEach((b,i)=>b.classList.toggle('primary',i===0));fitDock();return;}const examples=planOpen?['Make this bigger','Make this smaller','Add a bedroom here']:selectedTarget?.kind==='lot'?['Put a pool here','Add a patio here','Build a deck here']:selectedTarget?.kind==='window'?['Make this window 10% wider','Make this window 10% taller']:selectedTarget?.kind==='feature'?['Remove this']:['Make it a flat roof','Make it 2 feet wider'];suggestions.replaceChildren(...examples.map(example=>{const b=document.createElement('button');b.type='button';b.textContent=example;b.onclick=()=>{text.value=example;text.oninput();text.focus();};return b;}));suggestions.hidden=false;return;}
  createDraft(h,result);
 };
 // Differences follow the low and high estimate endpoints (they aren't sorted).
 function shopPrice(node,label,before,after,{undo=false,line}={}){
  node.textContent=label;
  const low=after.low-before.low,high=after.high-before.high;
  const delta=v=>`${v<0?'−':'+'}${currency.format(Math.abs(v))}`;
  const changes=low===high?delta(low):`${delta(low)} at low end · ${delta(high)} at high end`;
  const head=low<0&&high<0?'Saves':low>=0&&high>=0?'Adds':'Change';
  const basis=line?.creditSource?' after standard floor credit':'';
  const rows=undo?[]:[!line?.priced&&!low&&!high?'Adds: price unknown':`${head} ${changes}${basis}`];
  rows.push(`${/^Not applied yet|Not applied yet\./.test(label)?'Project total if added':'New project total'} ${totalText(after)}`);
  if(!undo&&line?.partial)rows.push('Installation not priced');
  node.append(...rows.map(value=>Object.assign(document.createElement('span'),{className:'shop-price-line',textContent:value})));
 }
 function sizeDecision(){
  const available=Math.min(window.innerHeight,window.visualViewport?.height??window.innerHeight);
  const other=decision.getBoundingClientRect().bottom-viewport.getBoundingClientRect().bottom;
  panel.style.setProperty('--lot-decision-height',`${Math.max(140,Math.floor(available-barBox.offsetHeight-other-58))}px`);
 }
 function sizeApplied(){const available=Math.min(innerHeight,window.visualViewport?.height??innerHeight);const other=Math.max(undoEdit.getBoundingClientRect().bottom,keepRow.getBoundingClientRect().bottom)-viewport.getBoundingClientRect().bottom;panel.style.setProperty('--lot-applied-height',`${Math.max(150,Math.floor(available-barBox.offsetHeight-other-82))}px`);}
 function fitDock(){
  if(draft)sizeDecision();
  else if(!open&&!keepRow.hidden)sizeApplied();
  else if(open&&!el('lot-fit-message').hidden){const other=Math.max(el('lot-refine-close').getBoundingClientRect().bottom,suggestions.getBoundingClientRect().bottom)-viewport.getBoundingClientRect().bottom;panel.style.setProperty('--lot-refusal-height',`${Math.max(100,Math.floor(Math.min(innerHeight,visualViewport?.height??innerHeight)-barBox.offsetHeight-other-24))}px`);}
  resize();
  panel.style.setProperty('--lot-bar-h',`${Math.ceil(barBox.getBoundingClientRect().height)+8}px`);
  viewport.scrollIntoView({block:'start',behavior:'instant'});
 }
 function createDraft(h,result){
  receipt='';el('lot-fit-message').hidden=true;suggestions.replaceChildren();suggestions.hidden=true;
  const model=makeModel(result.house);models[active].visible=false;hovered=null;
  draft={...result,model,index:active,before:h};
  if(result.op?.type==='resize'){const pane=model.children.find(o=>o.userData.primaryOpening&&o.userData.opening.id===result.op.id);if(pane){model.updateWorldMatrix(true,true);hovered=pane;highlight.geometry=pane.geometry;highlight.matrix.copy(pane.matrixWorld);highlight.matrixWorldNeedsUpdate=true;}}
  marker.visible=false;photoView.invalidate();
  const now=budgetFor(active,h),next=budgetFor(active,result.house,result.label);
  const delta=['low','high'].map(k=>next.houseTotal[k]-now.houseTotal[k]);
  const change=delta.every(v=>v===0)?'House-only estimate unchanged':delta[0]===delta[1]?`${currency.format(Math.abs(delta[0]))} ${delta[0]<0?'less':'more'} at both ends`:`Low end ${signed(delta[0])} · High end ${signed(delta[1])}`;
  if(result.bloom){draft.view=bloomReturn??cameraPose();status.textContent=`Preview only · Not applied. ${result.house.bloom.placementShift?`Moved ${result.house.bloom.placementShift.toFixed(1)} ft to clear the footprint or level the base. `:''}Fabrication and installation are planning allowances, not quotes.`;draft.ideas=Array.from({length:3},(_,i)=>i===result.house.bloom.idea?result.house.bloom:bloomIdea(result.house.bloom,i));el('lot-bloom-title').textContent=`${result.house.bloom.idea+1} of 3 · ${bloomName(result.house.bloom.idea)}`;}
  else if(result.shop){const line=next.lines.find(x=>x.id===`shop:${result.shop}`);shopPrice(status,`${result.label.replace(/^Shop this: /,'')} · Not applied yet. Estimate only; 3D view won’t change.`,now.total,next.total,{line});}
  else if(result.op?.type==='edit_room')status.textContent=`Preview: ${result.label}. ${result.detail??''} Not applied.`;
   else if(result.op)status.textContent=`Preview: ${result.label}${result.op.type==='resize'?` (was ${selectedTarget.opening.width.toFixed(1)} × ${selectedTarget.opening.height.toFixed(1)} ft, ${selectedTarget.opening.side} side)`:''}. Not applied. ${result.adjustment?`${result.adjustment.resized?'Sized to fit. ':''}${result.adjustment.turned?'Rotated to fit. ':''}${result.adjustment.distance>0?`Moved ${Math.round(result.adjustment.distance)} ft to fit. Blue outline: original spot. `:''}`:''}${result.fitNote}`;
  else status.textContent=`Preview: ${result.label} · ${totalText(next.houseTotal)} house only. ${change}. Priced project estimate would be ${totalText(next.total)} (now ${totalText(now.total)}). Not applied.`+ (result.label==='Matched look'?` ${lookNote(result.house)}`:'');
  drawProject();
  syncRefinement();sun.shadow.needsUpdate=true;render();
  // Keep the live preview and its decision adjacent rather than placing a toolbar over the canvas.
  fitDock();
  if(result.bloom){frameBloom(result.house.bloom);syncRefinement();el('lot-bloom-next').focus({preventScroll:true});}
  else if(result.op?.feature==='pool'&&result.adjustment?.distance>nearbyPoolRadius){draft.view={position:camera.position.clone(),target:controls.target.clone(),min:controls.minDistance,projection:{...camera.view}};framePool(result.house.features.at(-1),spot);apply.focus({preventScroll:true});}
  else apply.focus({preventScroll:true});
 }
 function updateBloom(make){
  if(!draft?.bloom)return;
  try{const bloom=make(draft.house.bloom);draft.ideas[bloom.idea]=bloom;const model=makeModel({...draft.house,bloom});free(draft.model);draft.model=model;draft.house={...draft.house,bloom};el('lot-bloom-title').textContent=`${bloom.idea+1} of 3 · ${bloomName(bloom.idea)}`;el('lot-bloom-status').textContent=bloom.summary??'';drawProject();syncRefinement();sizeDecision();resize();sun.shadow.needsUpdate=true;render();}
  catch(e){el('lot-bloom-status').textContent=e.message;}
 }
 el('lot-bloom-prev').onclick=()=>updateBloom(b=>draft.ideas[(b.idea+2)%3]);
 el('lot-bloom-next').onclick=()=>updateBloom(b=>draft.ideas[(b.idea+1)%3]);
 el('lot-bloom-colors').onclick=()=>updateBloom(b=>bloomColors(b,el('lot-bloom-text').value));
 const shopOpen=el('lot-shop-open'),shopPanel=el('lot-shop-panel'),shopList=el('lot-shop-list');
 const shopNoun={floor:'Floor',range:'Range'};
 function hideShop(){shopPanel.hidden=true;shopOpen.setAttribute('aria-expanded','false');}
 // Floors are priced over the house's conditioned area; ranges as one appliance.
 function drawShop(){
  const h=houses[active];if(!h)return;
  shopList.replaceChildren(...shopProducts.filter(p=>shopNoun[p.kind]).map(p=>{
   const li=document.createElement('li'),chip=document.createElement('span'),info=document.createElement('div'),name=document.createElement('strong'),cost=document.createElement('small'),b=document.createElement('button');
   const l=shopItemLine(p.kind,{id:p.id},h),on=h.shop?.[p.kind]?.id===p.id;
   chip.className='shop-this-chip';chip.setAttribute('aria-hidden','true');chip.style.background=p.kind==='range'?'#b8bcc0':({'HD-LWD7575-003':'#c8a986','HD-LWD7575-004':'#a9896c',NDIMGRA1224:'#575652','101019073':'#a5a39e'})[p.id]??'#ccc';
   name.textContent=`${shopNoun[p.kind]} · ${p.brand} ${p.name}`;
   cost.textContent=l.priced?`${spread(l.low,l.high)}${l.creditSource?' after credit':''}${l.partial?' · installation not priced':''} · ${p.retailer}`:'Not priced';
   info.append(name,cost);li.setAttribute('aria-current',String(on));
   b.type='button';b.textContent=on?'Applied':'Preview';b.disabled=on;b.setAttribute('aria-label',`${on?'Applied':'Preview'} ${p.brand} ${p.name}`);
   b.onclick=()=>{const cur=houses[active];if(!cur||draft)return;hideShop();createDraft(cur,{house:{...cur,shop:{...cur.shop,[p.kind]:{id:p.id}}},label:`Shop this: ${p.brand} ${p.name}`,shop:p.kind});};
   li.append(chip,info,b);return li;
  }));
 }
 shopOpen.onclick=()=>{
  if(!shopPanel.hidden){hideShop();return;}
  if(draft||active<0)return;lookEditor.hide(false);open=false;spot=null;selected='';selectedTarget=null;lockedMesh=null;hovered=null;syncRefinement();
  drawShop();shopPanel.hidden=false;shopOpen.setAttribute('aria-expanded','true');projectPanel.open=false;
  shopPanel.scrollIntoView({block:'start',behavior:'instant'});el('lot-shop-heading').focus({preventScroll:true});
 };
 function spread(a,b){return a===b?signed(a):`${signed(a)} in low estimate · ${signed(b)} in high estimate`;}
 function signed(v){return v===0?'unchanged':`${v<0?'−':'+'}${currency.format(Math.abs(v))}`;}
 el('lot-refine-discard').onclick=()=>{
  const matched=draft?.label==='Matched look',draftShop=!!draft?.shop,wasBloom=draft?.bloom;
  dropDraft();
  if(wasBloom){open=false;spot=null;selected='';}
  receipt='discarded';
  status.textContent=keptId&&savedSignature!==signature()?'Preview discarded. Applied edits not saved to your kept design yet.':'Preview discarded. Nothing from this preview was applied.';
  syncRefinement();
  if(wasBloom){resize();reset();}
  const focus=wasBloom?trigger:matched?el('lot-look-open'):draftShop?shopOpen:text;
  if(!form.hidden)fitDock();else window.scrollTo(0,0);
  focus.focus({preventScroll:true});
 };
 function refreshComparison(){
  const scroller=el('lot-compare-scroll'),left=scroller.scrollLeft;
  buildComparison();scroller.scrollLeft=left;
 }
 apply.onclick=()=>{
  if(!draft||draft.index!==active||draft.before!==houses[active])return;
  const {house,model,label,before}=draft,draftKind=draft.shop,wasBloom=draft.bloom,poolView=draft.op?.feature==='pool'&&draft.adjustment?.distance>nearbyPoolRadius?draft.view:null;restoreBloomView(draft);draft=null;
  (history[active]??=[]).push({before,label,...(poolView?{poolView:{position:poolView.position.toArray(),target:poolView.target.toArray(),min:poolView.min,projection:poolView.projection}}:{})});free(models[active]);models[active]=model;houses[active]=house;
  open=false;text.value='';spot=null;selected='';selectedTarget=null;lockedMesh=null;hovered=null;roomIds=[];
  photoView.invalidate();refreshComparison();sync();
  const next=budgetFor(active),line=next.lines.find(x=>x.id===`shop:${draftKind}`);
  if(draftKind)shopPrice(status,`Added to estimate: ${label.replace(/^Shop this: /,'')}`,budgetFor(active,before).total,next.total,{line});
  else if(wasBloom)status.textContent=`Bloom applied. Project so far: ${totalText(next.total)}.`;
   else if(label.startsWith('Resize ')||label.startsWith('Swap ')||label==='Add a bedroom')status.textContent=`Applied: ${label}. Project so far: ${totalText(next.total)}.`;
   else status.textContent=`Applied: ${label}. ${totalText(next.houseTotal)} house-only estimate. Priced project estimate ${totalText(next.total)}.`;
  syncRefinement();fitDock();if(wasBloom){frameBloom(house.bloom);syncRefinement();}else if(poolView)framePool(house.features.at(-1));undoEdit.focus({preventScroll:true});
 };
 undoEdit.onclick=()=>{
  if(draft||!history[active]?.length)return;
  receipt='';
  const {before,label,poolView}=history[active].pop();free(models[active]);models[active]=makeModel(before);houses[active]=before;
  open=false;text.value='';spot=null;selected='';selectedTarget=null;lockedMesh=null;hovered=null;roomIds=[];photoView.invalidate();refreshComparison();sync();const restoredBudget=budgetFor(active),restored=restoredBudget.total;
  if(label.startsWith('Shop this: '))shopPrice(status,`Undid: ${label.slice(11)}.`,restored,restored,{undo:true});
  else if(label==='Bloom sculpture')status.textContent=`${before.bloom?'Previous Bloom restored.':'Bloom removed. House restored.'} Project so far: ${totalText(restored)}.`;
   else status.textContent=`Undid: ${label}. ${totalText(restoredBudget.houseTotal)} house-only estimate. Priced project estimate ${totalText(restored)}.`;
  syncRefinement();if(!poolView&&label!=='Bloom sculpture')fitDock();if(poolView){restoreBloomView({view:{...poolView,position:new T.Vector3(...poolView.position),target:new T.Vector3(...poolView.target)}});render();fitDock();}if(label==='Bloom sculpture'){resize();if(before.bloom)frameBloom(before.bloom);else reset();syncRefinement();fitDock();}
  (undoEdit.hidden?(planOpen?planButton:trigger):undoEdit).focus({preventScroll:true});
 };
 el('lot-reset').onclick=()=>{reset();syncRefinement();};el('lot-back').onclick=close;
 el('scene-selector').hidden=true;panel.hidden=false;viewport.append(canvas);resize();reset();observer.observe(viewport);
 if(kept)loadProposals(kept.design);else sync();panel.dataset.ready='true';if(!kept)title.focus({preventScroll:true});window.scrollTo(0,0);
}
