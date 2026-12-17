import {studioSave} from './studio-save.js';
import {wireFloorStudio} from './floor-studio.js';
import {floorPattern,floorRepeat,floorWaste} from './floor-pattern.js';
import {shopProduct} from './shop-catalog.js';
import {wireShop,shopIntent} from './shop-ui.js';
import {fitShopRanges,rangeSlot,grainURL,legacyGrainURL,plankTexture,shopRangeMesh,shopLines,polygonArea} from './shop-scene.js';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {Line2} from 'three/addons/lines/Line2.js';
import {LineGeometry} from 'three/addons/lines/LineGeometry.js';
import {LineMaterial} from 'three/addons/lines/LineMaterial.js';
import {plan,FF2 as FF2m,GRADE,ROOF as ROOFm,palette,finishDefaults,swatch,productImage,applyFinish,group,facadeOpenings,createHouse,walkObstacles,renderObject,release,surfaces,worldY,tag} from './model.js';

import {webURL} from './design-request.js';
import legacyRooms from './legacy-rooms.js';
import {catalog,cabinetGeometry,roomFloorPatch,clearPatches,roomKey} from './design-surfaces.js';
import {finishMaterial,setUV,assignSurfaceOwnership} from './model.js';
import {roofDeckSpec,stairBase} from './deck.js';
import {referenceTree,distanceToTree,yardStart} from './yard.js';
import {siteLayout,xBearingDeg} from './site-data.js';
import {terrainY} from './permit-grade.js';
import {renderMode} from './render-mode.js';
import {wireBakedModel} from './baked-model.js';
import {planTour,tourCamera} from './tour-path.js';
import {exportGLB,unrealZip} from './unreal-package.js';
import {wireUnrealRender} from './unreal-render.js';
import {cleanOps,createSurfaceEdits} from './surface-edits.js';
import {wireSurfaceUI} from './surface-ui.js';
import {directSelection,cleanDirectEdits} from './direct-selection.js';
import {counterEstimate} from './counter-shop.js';
import {catalogFloor,catalogFloorTexture,catalogFloorURL,floorOffer,floorScenario,shopThisQuery,wireShopThis} from './shop-this.js';
import {wirePointTalk} from './point-talk.js';
import {selectedRequest} from './selected-request.js';
import {editHistory} from './edit-history.js';
import {compassSide,parseObjectEdit,resolveObjectEdit} from './ace-edits.js';
import {navigation,obstacle,eyeHeight} from './walk-mode.js';
import {walkInput,lookPad} from './walk-input.js';
import {frameLandmarks} from './opening-layout.js';
import {modularize,moduleTarget,widths,heights,findModuleSlot,cabinetUI,describeCabinetAdd,area} from './cabinets.js';
import {calculate,cleanEstimate,cleanLines,estimateRows,totals} from './estimate.js';
import {wireEstimate} from './estimate-ui.js';
import {wireBloom,cleanPlacedBloom,BLOOM_ID} from './bloom-ui.js';
import {wireIsland} from './island-ui.js';
import {cleanIsland, parseIsland, profile} from './island-sculpt.js';
import {buildSculptedIsland} from './island-render.js';
import {bounds as islandBounds, inside as insideIsland, IN, FT} from './island-profile.js';
import {wireCabinetStudio} from './cabinet-studio.js';
import {wireWallStudio} from './wall-studio.js';
import {findScene,sceneKey,sceneParts,sceneURL,showScenes} from './scenes.js';
import {wirePlan} from './plan-ui.js';
import {inside, touches, touchedWall} from './plan-area.js';
import {roomCorrectionIntent,planRoomCorrection,planRoomName} from './plan-room-corrections.js';
import {planGeometry} from './plan-geometry.js';
import {wireDesignTools} from './design-ui.js';
import {editContext,stageSceneEdits,originalPositionIntent,stageOriginalPosition,ORIGINAL_ISLAND} from './instant-edits.js';
import {viewBookmarks} from './view-bookmarks.js';
import {addMeasuredSite,measuredTerrain,terrainHeight} from './site-terrain.js';
import {applyPhotoFinishes,generatedFinishTargets,legacyFinishTargets,fetchPhotoFinishes} from './photo-finish.js';
import {preserveFinish} from './model.js';

const $=id=>document.getElementById(id), status=text=>$('status').textContent=text;
const params=new URLSearchParams(location.search);
const localQA=['localhost','127.0.0.1'].includes(location.hostname)&&(params.has('qa')||params.get('gen')==='1');
const requestedScene=findScene(params.get('scene'));
const selectedScene=requestedScene?.job&&document.querySelector('meta[name="designease-public"]')?null:requestedScene;
if(!selectedScene&&!localQA)showScenes($,params.has('scene')?'That scene is not saved in this browser.':'');
else {
$('scenes').hidden=false;$('scenes').onclick=()=>location.assign(sceneURL());
const snap=x=>Math.round(x*12)/12;
const fit=n=>Math.round(n*12);
const scene=new T.Scene();scene.background=new T.Color('#e9eee6');scene.fog=new T.Fog('#e9eee6',115,260);
const root=group(scene,'900 W Live Oak');root.userData={sourceUnits:'feet'};
// ?gen=1 builds the house from app/data/*.json (pipeline output) instead of the hand-made model.js.
const gen=!!selectedScene?.generated||(localQA&&!selectedScene&&params.get('gen')==='1');
let G=null;

let roomData=[];
if(gen){try{
 const [{buildHouse},parts]=await Promise.all([import('./data/build.js'),sceneParts(selectedScene)]);
 const data={house:parts[0],facades:parts[1],site:parts[2]};
 const dem=data.site?.terrain?measuredTerrain(data.site):null;
 const built=buildHouse(T,data,{site:!dem,terrain:dem});root.add(built);
 if(dem){
  const line=addMeasuredSite(T,built,data.site,dem), button=$('parcel-guide');
  button.hidden=false;
  button.onclick=()=>button.setAttribute('aria-pressed',String(line.visible=!line.visible));
 }
 built.updateMatrixWorld(true);
 const fl=data.house.floors;roomData=fl;root.name=data.house.name||'Generated house';document.querySelector('h1').textContent=root.name;document.title=`${root.name} · Design Studio`;document.querySelector('.edition').textContent='GENERATED HOUSE';
 const top=fl.at(-1),bb=p=>{const x=p.map(a=>a[0]),y=p.map(a=>a[1]);return [Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];};
 const b0=bb(fl[0].outline),b1=bb((fl[1]||fl[0]).outline);
 for(const f of fl){const g=built.getObjectByName('floor'+f.level);g.traverse(o=>{if(!o.isMesh)return;const k=o.userData.kind;if(k==='floor'){if(!o.userData.stair)tag(o,'floors');o.userData.roomScope=`room:${fl.indexOf(f)}:${o.userData.roomId}`;}else if(k==='wall'){const ext=f.walls.find(w=>w.id===o.userData.wall)?.exterior;tag(o,'interior');o.userData.exteriorFaces=ext?[o.userData.outerFace]:[];}else if(o.userData.cabinet)tag(o,o.userData.fixture==='counter'?'counters':'cabinets');});}
 G={house:data.house,facades:data.facades,site:data.site,dem,levels:fl.map(f=>built.getObjectByName('floor'+f.level)),roof:built.getObjectByName('roof'),FF2:(fl[1]||fl[0]).z,ROOF:top.z+top.ceiling+.5,
  plan:{floors:fl.map(f=>({outline:f.outline.map(([x,y])=>[x,-y])})),frontSpan:[[b0[0],-b0[1]],[b0[2],-b0[1]]]},
  start:[[(b0[0]+b0[2])/2,-(b0[1]+b0[3])/2],[(b1[0]+b1[2])/2,-(b1[1]+b1[3])/2]],
  obstacles:l=>{const out=[];l.traverse(o=>{if(o.isMesh&&o.visible&&['wall','fixture'].includes(o.userData.kind))out.push(new T.Box3().setFromObject(o));});return out;}};
}catch(e){console.error('Generated model failed to load',e);document.title='Generated model unavailable';}}
if(gen&&!G){$('scenes').hidden=true;showScenes($,'This scene model is unavailable. Open another saved scene or try again.');}
else {
if(selectedScene?.name){$('scenes').title=selectedScene.address;document.querySelector('h1').textContent=selectedScene.name;document.title=`${selectedScene.name} · Design Studio`;}
const FF2=G?G.FF2:FF2m,ROOF=G?G.ROOF:ROOFm,P=G?G.plan:plan;
const {levels,roof}=G||createHouse(root);
const finishURL=selectedScene?.job?`./api/scene/${selectedScene.id}/finishes.json`:
 `./data/scenes/${selectedScene?.id??(gen?'generated-preview':'900-w-live-oak-st')}/finishes.json`;
const embeddedFinishes=document.getElementById(`scene-finishes-${selectedScene?.id}`);
const photoTable=localQA&&params.get('photo-finishes')==='off'?null:
 embeddedFinishes?JSON.parse(embeddedFinishes.textContent):await fetchPhotoFinishes(finishURL);
const photoApplications=applyPhotoFinishes(root,photoTable,G?generatedFinishTargets:legacyFinishTargets,preserveFinish);
const roofDesign=roofDeckSpec(roof,P.floors.at(-1).outline);
const siteDesign=G?{lot:G.site?.lot?.map(([x,y])=>[x,-y]),trees:G.site?.trees?.map(t=>({...t,at:[t.at[0],-t.at[1]]}))}:{lot:siteLayout.lot,trees:[siteLayout.referenceTree]};
const treeReference=referenceTree(siteDesign);
const grade=G?.dem?(x,z)=>terrainHeight(G.dem,x,-z)??-2:G?()=>G.site?.grade??-2:terrainY;
if(G?.site?.terrain)document.querySelector('.edition').textContent=G.site.placement.label;
const yardObjects=()=>design.objects.filter(o=>o.level==='yard');
function updateTreeDistance(){
 const item=design.objects.find(o=>o.id===selected),node=item&&nodes.get(item.id);
 const o=node?{...item,x:node.position.x,z:node.position.z,
  yaw:Math.atan2(-node.matrix.elements[2],node.matrix.elements[0])}:item;
 $('tree-distance').textContent=!treeReference?'No existing tree is recorded on this lot.':
 o&&['plant','tree','fence'].includes(o.type)?`${distanceToTree(o,treeReference).toFixed(1)} ft from ${treeReference.label||'the largest existing tree'}${o.type==='fence'?' to the closest point on the fence':''}.`:
 `Select a plant, tree, or fence to measure from ${treeReference.label||'the largest existing tree'}.`;
}

if(!gen)roomData=legacyRooms.floors;
const floorY=i=>G?.house.floors[i]?.z??(i===1?FF2:0);
const rooms=roomData.flatMap((f,i)=>(f.rooms||[]).filter(x=>x.poly?.length>=3).map(x=>({...x,level:i,poly:G?x.poly.map(([a,b])=>[a,-b]):x.poly})));
const isGround=i=>i==null||(G?.house.floors[i]?.story??i)===0;
const houseBounds=new T.Box3().setFromObject(levels[0]);
if(G?.house.buildings)levels.forEach((group,i)=>{if(isGround(i))houseBounds.union(new T.Box3().setFromObject(group));});
const center=houseBounds.getCenter(new T.Vector3());
const span=Math.max(8,...houseBounds.getSize(new T.Vector3()).toArray());
const home=G?[[center.x-span*.8,span*.8,center.z+span], [center.x,span*.1,center.z]]:[[-27,53,72],[29,7,-8]];
const built=catalog(root,levels,rooms), moduleRuns=modularize(built.cabinets);
// Modularize replaces the already-trimmed source runs with new box geometry.
// Resolve the new faces before selection, finish, and export capture them.
if(moduleRuns.size) assignSurfaceOwnership(root,m=>!!m.userData.cabinet?.module);
const sourceModules=[...moduleRuns.values()].flatMap(r=>r.modules.map(m=>({...m,run:r.id,target:moduleTarget(m.id),legacy:r.id.replace(/^(\d+):/,'$1:cabinet:')})));
const placed=group(root,'Design objects');const guides=group(scene,'Measurement guides');
const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.75));renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.19;
const canvas=renderer.domElement;canvas.tabIndex=0;canvas.setAttribute('aria-label','3D model. Drag to look around.');$('viewport').append(canvas);
const hemi=new T.HemisphereLight('#f8fcff','#8b806e',2.2);scene.add(hemi);
const sun=new T.DirectionalLight('#fff0d8',2.65);sun.position.set(-33,72,49);sun.target.position.set(29,0,-9);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-65,right:65,top:65,bottom:-65,near:1,far:175});sun.shadow.normalBias=.05;sun.shadow.bias=-.0001;scene.add(sun,sun.target);
const quality=renderMode({scene,renderer,sun,hemi});
quality.toggle(true);
const camera=new T.PerspectiveCamera(42,1,.08,350), orbit=new OrbitControls(camera,canvas);orbit.enableDamping=true;orbit.minDistance=3;orbit.maxDistance=200;orbit.maxPolarAngle=Math.PI*.49;orbit.target.set(...home[1]);camera.position.set(...home[0]);orbit.update();
const obstacles=l=>G?G.obstacles(l):walkObstacles(l);
const library={cabinet:['Cabinet',30,24,36,'#a8977d'],island:['Island',72,36,36,'#a8977d'],appliance:['Oven 30in',30,25,33,'#454a48'],furniture:['Furniture block',72,32,30,'#b58160'],deck:['Roof deck',216,144,4,'#ac804f'],extstairs:['Exterior stair',42,390,300,'#444a44'],lounge:['Lounge chair',31,70,18,'#e0cfb3'],outdoor:['Outdoor kitchen',72,27,38,'#6d7264'],tub:['Hot tub',96,96,36,'#685449'],tree:['Tree',120,120,94,'#688457'],plant:['Plant',24,24,18,'#688457'],fence:['Fence run',144,4,55,'#8e7657'],liveoak:['Existing live oak',286,265,218,'#688457']};
for(const type of ['bench','shelf','hooks','sink','toilet','dishwasher','partition','pendant'])library[type]=[type,24,18,30,'#e9e4d8'];
const uuid=()=>globalThis.crypto?.randomUUID?.()??`item-${Date.now()}-${Math.random().toString(36).slice(2)}`;
function definition(type,x,z,level){const [label,w,d,h,color]=library[type];return {id:uuid(),type,label,w,d,h,color,x:snap(x),z:snap(z),level,turn:0};}
let design={version:1,finishes:structuredClone(finishDefaults),objects:[],scoped:{},cabinets:{},removed:[],requests:[],productDetails:{},estimate:cleanEstimate(),estimateLines:{},surfaceOps:[],directEdits:[],house:houseKey(),bloom:null};
let pointTalk, shopThis, planUI;
const roomName=r=>design.surfaceOps.findLast(o=>o.kind==='room-label'&&o.target===roomKey(r))?.label??r.name;
const reviewedRoomCorrections=G?[]:[{rooms:["room:0:r0_10"],remove:[]}];
let mode='orbit',floor='both',active=null,measuring=false,front=false,selected=null,points=[], yaw=0,pitch=0,walkLevel=0;
let nodes=new Map(),activeTextures=new Map(),surfaceSources=new Map(),imageCache=new Map();
const ray=new T.Raycaster(), v2=new T.Vector2(), joy=new T.Vector2(), keys=new Set();
const deck=()=>design.objects.find(o=>o.type==='deck'), deckY=()=>roofDesign.roofPeak+(deck()?.lift??12)/12;
function objectY(o){return o.baseY??(Number.isInteger(o.level)?floorY(o.level):o.level==='yard'?grade(o.x,o.z):worldY(o,deckY()));}
function houseKey(){const source=G?JSON.stringify([G.house.source,G.house.floors.map(f=>[f.level,f.z,f.outline])]):root.name;let h=2166136261;for(const c of source)h=Math.imul(h^c.charCodeAt(0),16777619);return String(h>>>0);}
let lastRoomLabels='';
function redraw(){
 const labels=JSON.stringify(design.surfaceOps.filter(o=>o.kind==='room-label'));
 if(labels!==lastRoomLabels){lastRoomLabels=labels;scopes();}
 direct.reset();surfaceModel.reset();
 for(const n of nodes.values()){release(n);n.removeFromParent();}nodes.clear();
 for(const o of design.objects){const n=o.sculpt?buildSculptedIsland(o):renderObject(placed,o,deckY(),{shopRangeMesh,roof:roofDesign,access:design.objects.some(o=>o.type==='extstairs'),stairBase:o.type==='extstairs'?stairBase(roofDesign,grade,deckY()):0});if(o.sculpt)placed.add(n);nodes.set(o.id,n);n.traverse(m=>{if(m.isMesh)m.userData.designLevel=o.level;});position(o);}
 for(const item of built.appliances)item.m.visible=!design.removed.includes(item.id)&&!design.objects.some(o=>o.replaces===item.id);
 refreshDesignFinishes();
 visibility();list();deckForm();surfaceUI.view();renderEstimate();shop.refresh();floorStudio.render();planUI?.draw();
}
const originalMaterials=new WeakMap(), originalGroups=new WeakMap();
function remember(mesh){if(!originalMaterials.has(mesh)){originalMaterials.set(mesh,mesh.material);originalGroups.set(mesh,mesh.geometry.groups.map(x=>({...x})));}return originalMaterials.get(mesh);}
function paint(mesh,s,key){
 const source=surfaceSources.get(key)||imageCache.get(s.url); if(s.key==='custom'&&!source)return null;
 if(!activeTextures.has(key))activeTextures.set(key,finishMaterial(s,source));
 const mat=activeTextures.get(key), product=shopProduct(s.shopId),repeat=product?floorRepeat(product,s.pattern):s;
 if(product?.polished)mat.roughness=.32;
 setUV(mesh,repeat.w,repeat.l,false,true);return mat;
}
function pickSpec(g,m,scope=m.userData.roomScope){
 for(const key of [scope&&`${g}/${scope}`,`${g}/floor:${m.userData.designLevel}`,g]){
  const s=key&&(key===g?design.finishes[g]:design.scoped[key]);if(s)return [s,key];
 }
}
function refreshDesignFinishes(){
 direct.reset();surfaceModel.reset();
 clearPatches(built.patches);for(const mat of activeTextures.values()){mat.map?.dispose();mat.dispose();}activeTextures.clear();
 for(const run of built.cabinets.values())cabinetGeometry(run,design.cabinets[run.id],moduleRuns.get(run.id));
 fitShopRanges(built,design.objects);
 root.updateMatrixWorld(true);
 for(const room of rooms){const f=design.scoped[`floors/${roomKey(room)}`];
  if(/^stairs?\b/i.test(room.name)||!f||G&&!f.shopId)continue;
  if(f.shopId&&!imageCache.has(f.url))continue;
  roomFloorPatch(built.patches,room,floorY(room.level));
 }
 root.updateMatrixWorld(true);
 for(const g of ['floors','counters','cabinets','interior','exterior','deck']){
  const s=design.finishes[g], base=finishDefaults[g];
  for(const m of surfaces(g)){
   const original=remember(m);m.material=original;
   m.geometry.groups=originalGroups.get(m).map(x=>({...x}));
  }
  if(!G){const mat=applyFinish(g,s.key==='custom'&&!imageCache.has(s.url)&&!surfaceSources.get(g)?base:s,surfaceSources.get(g)||imageCache.get(s.url)); activeTextures.set(g,mat);}
  for(const m of surfaces(g)){
   const original=originalMaterials.get(m), [spec,key]=pickSpec(g,m), changed=key!==g||spec.key!==base.key||spec.w!==base.w||spec.l!==base.l;
   if(g==='interior'&&m.userData.wallFaces&&(changed||Object.keys(design.scoped).some(k=>k.startsWith('interior/'))||G&&design.finishes.exterior.key!==finishDefaults.exterior.key)){
    const local=m.material, list=[];m.geometry.clearGroups();m.userData.finishFaces=[];
    for(const face of m.userData.wallFaces){const outer=m.userData.exteriorFaces?.includes(face.materialIndex);
     const [f,k]=outer?[design.finishes.exterior,'exterior']:pickSpec(g,m,face.scope);
     const baseline=finishDefaults[outer?'exterior':g];
     const doPaint=k!==(outer?'exterior':g)||f.key!==baseline.key||f.w!==baseline.w||f.l!==baseline.l;
     const old=Array.isArray(original)?original[face.materialIndex]:local;
     const next=doPaint?paint(m,f,k)||old:old;
     list.push(next);m.geometry.addGroup(face.start,face.count,list.length-1);
     if(doPaint&&next!==old)m.userData.finishFaces.push({start:face.start,scope:face.scope,key:k,w:f.w,l:f.l,productUrl:f.productUrl});
    }
    m.material=list;continue;
   }
   if((changed||key!==g)&&!(g==='floors'&&spec.shopId&&m.parent!==built.patches)){const mat=paint(m,spec,key);if(mat)m.material=g==='floors'&&Array.isArray(original)?[mat,...original.slice(1)]:mat;}
   if(changed&&m.material!==original){m.userData.finish=[spec.w,spec.l];m.userData.designFinish={key,w:spec.w,l:spec.l,...(spec.productUrl?{productUrl:spec.productUrl}:{})};}else delete m.userData.designFinish;
  }
 }
 for(const run of built.cabinets.values()){
  const spec=design.cabinets[run.id];
  for(const {m,role} of run.parts){
   if(role==='top')continue;
   delete m.userData.cabinetDesign;
   if(!spec)continue;
   const f=spec.finish;let mat=f?paint(m,f,`cabinet/${run.id}`):null;
   if(spec.color){const key=`color/${run.id}`;
    if(!activeTextures.has(key)){const c=Array.isArray(m.material)?m.material[0]:m.material;const tint=(mat||c).clone();if(!mat&&!f)tint.map=null;else if(tint.map)tint.map=tint.map.clone();tint.color.set(spec.color);tint.name=`Cabinet ${spec.color}`;activeTextures.set(key,tint);}mat=activeTextures.get(key);}
   if(mat)m.material=mat;
   m.userData.cabinetDesign={...spec};
  }
 }
 for(const o of design.objects.filter(o=>o.finish))nodes.get(o.id)?.traverse(m=>{if(m.userData.surface==='cabinets'){
  const f=o.finish,mat=paint(m,f,`object/${o.id}`);if(mat)m.material=mat;}});
 surfaceModel.sync();direct.sync();refreshWalkColliders();
}
function position(o){const n=nodes.get(o.id);n.position.set(o.x,objectY(o)+(o.liftIn??0)/12,o.z);n.rotation.y=o.turn*Math.PI/2+(o.sculpt?.yaw??0);
 if(o.type==='extstairs'){const {x,z,yaw}=roofDesign.stairs;n.position.set(x,stairBase(roofDesign,grade,deckY()),z);n.rotation.y=yaw;}}
function fixedToRoof(o){return ['deck','extstairs'].includes(o?.type);}
function visible(o){return o.type==='deck'||o.level==='roof'?floor==='both':Number.isInteger(o.level)&&!isGround(o.level)?floor!=='ground':true;}
function visibility(){levels.forEach((l,i)=>l.visible=isGround(i)||floor!=='ground');roof.visible=floor==='both';built.patches.children.forEach(m=>m.visible=((m.userData.designLevel==null?false:isGround(m.userData.designLevel))||floor!=='ground')&&!surfaceModel.prunes(m));for(const o of design.objects)nodes.get(o.id).visible=visible(o)&&!surfaceModel.prunes(nodes.get(o.id));for(const id of ['ground','both','cut'])$(id).setAttribute('aria-pressed',String(id===floor));surfaceModel.visibility();direct.view();}
function setFloor(f){island?.closeIfBusy();shopThis?.close();pointTalk?.cancel();floor=f;visibility();baked.visibility();list();surfaceUI.view();floorStudio.render();pointTalk?.refresh();}
function list(){
 cabinetView();
 const select=$('object-list');select.replaceChildren(new Option('Select an object…',''));
 for(const o of design.objects)select.add(new Option(o.label+(visible(o)?'':' (hidden)'),o.id));
 select.value=selected||'';
 updateTreeDistance();
 aceSelectionLabel();
 island?.selection();
}
function focusView(eye,target){orbit.target.set(...target);camera.position.set(...eye);orbit.update();}
function clearPoints(){points=[];for(const o of [...guides.children]){o.geometry.dispose();o.material.dispose();o.removeFromParent();}$('measure-result').value='Pick the first point';}
function showFront(on){front=on;$('corners').replaceChildren();if(on){['west','east'].forEach((end,i)=>{const b=document.createElement('button');b.className='corner';b.textContent=String(i+1);b.setAttribute('aria-label',`Front wall ${end} corner`);b.onclick=()=>measureAt(cornerPoint(i));$('corners').append(b);});}}
const cornerPoint=i=>new T.Vector3(P.frontSpan[i][0],.045,P.frontSpan[i][1]);
function measureAt(point){if(points.length===2)clearPoints();points.push(point.clone());const m=new T.Mesh(new T.SphereGeometry(.18,12,8),new T.MeshBasicMaterial({color:'#ad5b26',depthTest:false}));m.position.copy(point);m.renderOrder=50;guides.add(m);
 if(points.length===1){$('measure-result').value='Pick the second point';return;}
 guides.add(new T.Line(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:'#ad5b26',depthTest:false})));const n=fit(points[0].distanceTo(points[1]));$('measure-result').value=`${Math.floor(n/12)}′ ${n%12}″`;
}
const toolToggle=$('tool-toggle');
const toolDirectory=$('tool-directory');
function showDirectory(open){
 toolDirectory.hidden=!open;
 toolToggle.setAttribute('aria-expanded',String(open));
 if(open)toolDirectory.scrollTop=0;
}
function tab(id){if(id!=='plan-panel')planUI?.hide();shopThis?.close();pointTalk?.close();direct.cancelDrag();showDirectory(false);active=id;
 $('tool-close').hidden=!id;
 document.querySelector('.panels').scrollTop=0;if(id!=='measure-panel'){measuring=false;showFront(false);clearPoints();}
 for(const p of document.querySelectorAll('.panel'))p.hidden=p.id!==id;
 for(const b of document.querySelectorAll('nav [data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===id));
 $('measure').setAttribute('aria-pressed',String(measuring));surfaceUI.mode();if(id==='floor-studio'||id==='edit-surfaces')direct.select(null,false);aceSelectionLabel();if(id==='estimate')renderEstimate();if(id==='shop')shop.refresh();bloom?.tabShown();cabStudio?.tabShown();island?.tabShown();floorStudio.render();
}
function orbitMode(reset=false){island?.closeIfBusy();renderer.shadowMap.autoUpdate=true;mode='orbit';$('fly-height').hidden=true;$('fly').setAttribute('aria-pressed','false');resetWalkInput();orbit.enabled=true;keys.clear();joy.set(0,0);$('joystick').hidden=true;$('walk-look').hidden=true;$('orbit').setAttribute('aria-pressed','true');$('walk').setAttribute('aria-pressed','false');$('view-hint').textContent='Drag to orbit · Scroll or pinch to zoom';if(reset)focusView(...home);floorStudio.render();}
const feet=new T.Vector3(), velocity=new T.Vector2();
let walkClock=0, walkTarget=null, walkSupports=new Set();
function resetWalkInput(){resetWalkGesture();resetFlyGesture();resetLookPad();walkTarget=null;velocity.set(0,0);}
function steerLook(dx,dy){yaw-=dx*.005;pitch=T.MathUtils.clamp(pitch-dy*.005,-1.3,1.3);look();}
function syncWalk(dt){
 camera.position.x=feet.x;camera.position.z=feet.z;camera.position.y+=(feet.y+eyeHeight-camera.position.y)*(1-Math.exp(-dt*18));
 walkLevel=levels.reduce((n,_,i)=>feet.y>=floorY(i)-.08?i:n,0);
 if(walkLevel&&floor==='ground')setFloor('cut');
}
const resetLookPad=lookPad($('walk-look'),steerLook);
const resetFlyGesture=walkInput(canvas,{enabled:()=>mode==='fly'&&!planUI?.open()&&!measuring&&!bloom?.busy()&&!cabStudio?.busy(),look:steerLook,step:(_,z)=>camera.translateZ(z),ignore:e=>direct.hitsRotateHandle(e),tap:e=>direct.selectAt(e)});
function stepWalk(x,z){
 tickWalk();walkTarget=null;velocity.set(0,0);
 walkWorld.advance(feet,Math.cos(yaw)*x+Math.sin(yaw)*z,Math.cos(yaw)*z-Math.sin(yaw)*x);syncWalk(.05);
}
function walkHit(e){
 camera.updateMatrixWorld();root.updateMatrixWorld(true);
 return eventRay(e).intersectObject(root,true).find(h=>{
  for(let n=h.object;n&&n!==root;n=n.parent)if(!n.visible)return false;
  return true;
 });
}
function walkDestination(hit){
 if(!hit||(!walkSupports.has(hit.object)&&hit.object.parent!==built.patches)||hit.face?.normal.clone().transformDirection(hit.object.matrixWorld).y<.5)return null;
 const {x,y,z}=hit.point;
 const trial=feet.clone();walkWorld.advance(trial,x-feet.x,z-feet.z);
 return Math.hypot(trial.x-x,trial.y-y,trial.z-z)<.15?hit.point:null;
}
const resetWalkGesture=walkInput(canvas,{enabled:()=>mode==='walk'&&!measuring&&!bloom?.busy()&&!cabStudio?.busy(),look:steerLook,step:stepWalk,ignore:e=>direct.hitsRotateHandle(e),tap:e=>{
 const hit=walkHit(e);
 const flower=bloom?.piece();if(flower&&eventRay(e).intersectObject(flower,true).find(h=>isVisible(h.object))?.distance<(hit?.distance??Infinity)){walkTarget=null;velocity.set(0,0);direct.selectAt(e);return;}
 if(e.pointerType!=='touch'&&!e.shiftKey&&!direct.adding()&&hit&&(walkSupports.has(hit.object)||hit.object.parent===built.patches)){
  const point=walkDestination(hit);walkTarget=point;velocity.set(0,0);
  if(!point)status('Choose a clear floor spot you can walk to.');
 }else{walkTarget=null;velocity.set(0,0);direct.selectAt(e);}
}});
function tickWalk(now=performance.now()){
 const elapsed=Math.min(1.5,Math.max(0,(now-walkClock)/1000));walkClock=now;
 if(mode!=='walk'||measuring||document.hidden)return;
 // Render frames (especially the first baked frame) can be slow. Integrate
 // elapsed input time in small steps, not one capped step per rendered frame.
 const n=Math.ceil(elapsed/.05);
 for(let i=0;i<n;i++)doWalk(elapsed/n);
}
function walk(){startWalk(walkWorld.spawn());}
function startWalk(start){island?.closeIfBusy();
 if(!start){status('No clear spot to start walking on the ground floor.');return;}
 planUI?.open()&&$('plan-close').click();
 $('fly-height').hidden=true;$('fly').setAttribute('aria-pressed','false');
 renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;mode='walk';walkLevel=0;orbit.enabled=false;showFront(false);setFloor('cut');keys.clear();joy.set(0,0);resetWalkInput();
 walkClock=performance.now();feet.set(...start.slice(0,3));yaw=start[3];pitch=-.05;camera.position.copy(feet);camera.position.y+=eyeHeight;look();
 const touch=navigator.maxTouchPoints>0||matchMedia('(any-pointer: coarse)').matches;
 $('joystick').hidden=false;$('walk-look').hidden=!touch;$('orbit').setAttribute('aria-pressed','false');$('walk').setAttribute('aria-pressed','true');$('view-hint').textContent=touch?'Left pad: move · Right pad: look · Tap to select':'Two fingers to look · Click floor to walk · WASD or arrows';measuring=false;clearPoints();floorStudio.render();canvas.focus({preventScroll:true});
}
function look(){camera.rotation.set(pitch,yaw,0,'YXZ');}
function doWalk(dt){
 const x=joy.x+Number(keys.has('d')||keys.has('arrowright'))-Number(keys.has('a')||keys.has('arrowleft'));
 const z=joy.y+Number(keys.has('s')||keys.has('arrowdown'))-Number(keys.has('w')||keys.has('arrowup'));
 if(x||z)walkTarget=null;
 if(walkTarget){
  const dx=walkTarget.x-feet.x,dz=walkTarget.z-feet.z,d=Math.hypot(dx,dz),k=Math.min(1,dt*4/Math.max(.001,d));
  walkWorld.advance(feet,dx*k,dz*k);
  if(d<.045||Math.hypot(feet.x-walkTarget.x,feet.z-walkTarget.z)>d-.001)walkTarget=null;
  syncWalk(dt);return;
 }
 const speed=(keys.has('shift')?8:4)/Math.max(1,Math.hypot(x,z)), k=1-Math.exp(-dt*18);
 velocity.x+=((Math.cos(yaw)*x+Math.sin(yaw)*z)*speed-velocity.x)*k;
 velocity.y+=((Math.cos(yaw)*z-Math.sin(yaw)*x)*speed-velocity.y)*k;
 if(velocity.lengthSq()>.0001)walkWorld.advance(feet,velocity.x*dt,velocity.y*dt);
 syncWalk(dt);
}
function inPoly(x,z,poly){let yes=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const [a,b]=poly[i],[c,d]=poly[j];if((b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a)yes=!yes;}return yes;}
function selectObject(id){const o=design.objects.find(o=>o.id===id);if(o&&!visible(o))setFloor(o.level===1?'cut':'both');direct.select(o?{id:`object:${o.id}`}:null);}
function eventRay(e){const r=canvas.getBoundingClientRect();v2.set((e.clientX-r.x)/r.width*2-1,1-(e.clientY-r.y)/r.height*2);ray.setFromCamera(v2,camera);return ray;}
function isVisible(o){for(let n=o;n;n=n.parent)if(!n.visible)return false;return true;}
let pointer;
canvas.addEventListener('pointerdown',e=>{
 if(!pointer&&e.button===0&&measuring)pointer={id:e.pointerId,ox:e.clientX,oy:e.clientY};
},true);
function endPointer(e){const p=pointer;if(p?.id!==e.pointerId)return;pointer=null;
 if(measuring&&e.type==='pointerup'&&Math.hypot(e.clientX-p.ox,e.clientY-p.oy)<8){const hit=eventRay(e).intersectObject(root,true).find(h=>isVisible(h.object));if(hit)measureAt(hit.point);else status('Tap a visible surface in the model.');}}
canvas.addEventListener('pointerup',endPointer);canvas.addEventListener('pointercancel',endPointer);canvas.addEventListener('lostpointercapture',endPointer);
const pad=$('joystick');let joyID=null;
function joystick(e){if(joyID!==e.pointerId)return;const b=pad.getBoundingClientRect();joy.set((e.clientX-b.x-b.width/2)/34,(e.clientY-b.y-b.height/2)/34).clampLength(0,1);pad.firstChild.style.transform=`translate(${joy.x*33}px,${joy.y*33}px)`;}
pad.onpointerdown=e=>{tickWalk();joyID=e.pointerId;pad.setPointerCapture(e.pointerId);joystick(e);};pad.onpointermove=e=>{if(e.pointerId===joyID){tickWalk();joystick(e);}};pad.onpointerup=pad.onlostpointercapture=pad.onpointercancel=e=>{if(e.pointerId===joyID){tickWalk();joyID=null;joy.set(0,0);pad.firstChild.style.transform='';}};
const movement=['shift','w','a','s','d','arrowup','arrowleft','arrowdown','arrowright'];
const flyingKeys=['e','q','pageup','pagedown'];
window.addEventListener('keydown',e=>{const key=e.key.toLowerCase();if((mode==='walk'||mode==='fly')&&!planUI?.open()&&!measuring&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!e.defaultPrevented&&(movement.includes(key)||mode==='fly'&&flyingKeys.includes(key))&&!e.target.isContentEditable&&!['INPUT','SELECT','TEXTAREA','BUTTON'].includes(e.target.tagName)){if(key!=='shift')e.preventDefault();if(!keys.has(key)){tickWalk();keys.add(key);}}});window.addEventListener('keyup',e=>{const key=e.key.toLowerCase();if(keys.has(key)){tickWalk();keys.delete(key);}});window.addEventListener('blur',()=>{keys.clear();joy.set(0,0);resetWalkInput();walkClock=performance.now();});
$('orbit').onclick=()=>{showFront(false);orbitMode(true);if(floor==='ground')setFloor('both');};
function startFly(){
 const entry=walkWorld?.spawn();
 if(!entry){status('No clear front-door starting point for Fly-through.');return;}
 island?.closeIfBusy();showFront(false);orbit.enabled=false;mode='fly';measuring=false;clearPoints();keys.clear();joy.set(0,0);resetWalkInput();
 setFloor('cut');
 camera.position.set(entry[0],entry[1]+eyeHeight,entry[2]);yaw=entry[3];pitch=-.05;look();
 renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
 const touch=navigator.maxTouchPoints>0||matchMedia('(any-pointer: coarse)').matches;
 $('joystick').hidden=false;$('walk-look').hidden=!touch;$('fly-height').hidden=!touch;
 for(const id of ['orbit','fly','walk'])$(id).setAttribute('aria-pressed',String(id==='fly'));
 $('view-hint').textContent=touch?'Fly-through · Move · Look · Up / Down':'Fly-through · Drag to look · WASD / arrows · E rise / Q sink';
 floorStudio.render();canvas.focus({preventScroll:true});
}
$('fly').onclick=startFly;
for(const [id,dy] of [['fly-up',2],['fly-down',-2]])$(id).onclick=()=>{if(mode==='fly')camera.position.y+=dy;};
function flyFrame(dt){
 if(document.hidden||planUI?.open()||measuring)return;
 const x=joy.x+Number(keys.has('d')||keys.has('arrowright'))-Number(keys.has('a')||keys.has('arrowleft'));
 const z=joy.y+Number(keys.has('s')||keys.has('arrowdown'))-Number(keys.has('w')||keys.has('arrowup'));
 const y=Number(keys.has('e')||keys.has('pageup'))-Number(keys.has('q')||keys.has('pagedown'));
 const step=dt*(keys.has('shift')?20:10)/Math.max(1,Math.hypot(x,y,z));
 camera.translateX(x*step);camera.translateZ(z*step);camera.position.y+=y*step;
}
const peg=$('walk'), marker=$('walk-drop-marker'), walkInfo=$('walk-instruction');
walkInfo.textContent='Drag Walk onto a floor';
let pegDrag=null, ignorePegClick=false;
function dropPose(e){
 const target=document.elementFromPoint(e.clientX,e.clientY);
 if(planUI?.open()){
  const map=$('plan-map');if(!map.contains(target))return null;
  const matrix=map.getScreenCTM();if(!matrix)return null;
  const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());
  const level=$('plan-level').selectedIndex;
  if(!P.floors[level]||!inPoly(p.x,p.y,P.floors[level].outline))return null;
  return walkWorld.drop(p.x,p.y,floorY(level),yaw,.8);
 }
 if(target!==canvas)return null;
 camera.updateMatrixWorld();root.updateMatrixWorld(true);
 const hit=eventRay(e).intersectObject(root,true).find(h=>isVisible(h.object));
 if(!hit||!walkSupports.has(hit.object)&&hit.object.parent!==built.patches||!hit.face||hit.face.normal.clone().transformDirection(hit.object.matrixWorld).y<.5)return null;
 return walkWorld.drop(hit.point.x,hit.point.z,hit.point.y,yaw);
}
function placeMarker(e,good){marker.hidden=false;marker.dataset.good=String(!!good);marker.style.left=`${e.clientX}px`;marker.style.top=`${e.clientY}px`;}
peg.addEventListener('pointerdown',e=>{
 if(e.button!==0||pegDrag)return;
 ignorePegClick=false;pegDrag={id:e.pointerId,x:e.clientX,y:e.clientY,drag:false};
 if(e.isTrusted)peg.setPointerCapture(e.pointerId);
});
peg.addEventListener('pointermove',e=>{
 if(pegDrag?.id!==e.pointerId||!pegDrag.drag&&Math.hypot(e.clientX-pegDrag.x,e.clientY-pegDrag.y)<6)return;
 pegDrag.drag=true;placeMarker(e,dropPose(e));
});
for(const type of ['pointerup','pointercancel','lostpointercapture'])peg.addEventListener(type,e=>{
 if(pegDrag?.id!==e.pointerId)return;
 const drag=pegDrag.drag;pegDrag=null;marker.hidden=true;
 if(!drag)return;
 ignorePegClick=true;
 setTimeout(()=>{ignorePegClick=false;},0);
 if(type!=='pointerup')return;
 const pose=dropPose(e);
 if(!pose){walkInfo.textContent='Drop Walk on a clear floor';return;}
 walkInfo.textContent='Drag Walk onto a floor';
 if(baked.enabled)$('baked-view').click();
 // Orient along the clearest nearby direction using the existing swept walk checks.
 startWalk(walkWorld.openHeading(pose));
});
peg.onclick=()=>{if(!ignorePegClick)walk();};
$('reset').onclick=()=>{island?.closeIfBusy();if(mode==='walk')walk();else if(mode==='fly')startFly();else if(front)showFrontView();else focusView(...home);};
for(const id of ['ground','both','cut'])$(id).onclick=()=>setFloor(id);
toolToggle.onclick=()=>showDirectory(toolDirectory.hidden);
const groupToggles=[...toolDirectory.querySelectorAll('[data-tools]')];
for(const toggle of groupToggles)toggle.onclick=()=>{
 const opening=toggle.getAttribute('aria-expanded')==='false';
 for(const b of groupToggles){
  const open=b===toggle&&opening;
  b.setAttribute('aria-expanded',String(open));
  $(b.getAttribute('aria-controls')).hidden=!open;
 }
};
function closeTool(){tab(null);toolToggle.focus({preventScroll:true});}
$('tool-close').onclick=closeTool;
$('tool-close').addEventListener('keydown',e=>{if(e.key==='Escape')closeTool();});
toolDirectory.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();showDirectory(false);toolToggle.focus({preventScroll:true});}});
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>{
 tab(b.dataset.tab);
 if(toolDirectory.contains(b))$('tool-close').focus({preventScroll:true});
};
$('measure').onclick=()=>{if(measuring){closeTool();return;}measuring=true;tab('measure-panel');$('tool-close').focus({preventScroll:true});};
for(const b of document.querySelectorAll('[data-back-tab]'))b.onclick=()=>tab(b.dataset.backTab);
function showFrontView(){orbitMode();setFloor('ground');const dist=Math.max(70,99/camera.aspect);focusView([29.875,21,dist],[29.875,0,0]);showFront(true);}
$('front-view').onclick=showFrontView;$('clear-measure').onclick=clearPoints;
$('rotate').onclick=()=>{const label=direct.rotate(direct.selection()?.id,90);if(label)status(label);};
$('wall-finishes-open').onclick=()=>wallStudio.start(direct.wallFaces());
$('selected-ace').onclick=()=>{tab('ace');$('ace-request').focus({preventScroll:true});};
$('object-list').onchange=e=>selectObject(e.target.value);

for(const [k,[name]] of Object.entries(palette)){ $('finish').add(new Option(name,k));if(k!=='custom')$('deck-finish').add(new Option(name,k)); }
const scopeEl=$('surface-scope');
function scopes(){const prior=scopeEl.value,g=$('surface').value;scopeEl.replaceChildren(new Option('Everywhere',''));
 if(['floors','interior'].includes(g)){
  levels.forEach((_,i)=>scopeEl.add(new Option(levelLabel(i),`floor:${i}`)));
  for(const room of rooms){const name=planRoomName(roomName(room));if(name&&(g!=='floors'||name!=='stairs'))scopeEl.add(new Option(`${name} · ${levelLabel(room.level)}`,roomKey(room)));}
 }
 scopeEl.value=[...scopeEl.options].some(o=>o.value===prior)?prior:'';
}
const levelLabel=i=>i===0?'Ground floor':i===1?'Upper floor':`Floor ${i+1}`;
function chooseFinish(key,spec){$('finish').value=key;$('tile-w').value=spec?.w??palette[key][1];$('tile-l').value=spec?.l??palette[key][2];$('image-field').hidden=key!=='custom';$('image-url').required=key==='custom';$('image-url').value=spec?.url??'';const source=key==='custom'?surfaceSources.get(surfaceKey()):swatch(key);$('swatch').style.backgroundImage=source?`url(${source.toDataURL()})`:'';}
function surfaceKey(){const g=$('surface').value;return scopeEl.value?`${g}/${scopeEl.value}`:g;}
function materialForm(){const g=$('surface').value,s=design.scoped[surfaceKey()]||design.finishes[g];chooseFinish(s.key,s);}
function installMaterial(g,scope,s,img){
 const k=scope?`${g}/${scope}`:g;
 if(!scope){for(const key of Object.keys(design.scoped))if(key.startsWith(g+'/')){delete design.scoped[key];surfaceSources.delete(key);}}
 else if(scope.startsWith('floor:'))for(const key of Object.keys(design.scoped))if(key.startsWith(`${g}/room:${scope.slice(6)}:`)){delete design.scoped[key];surfaceSources.delete(key);}
 if(img){surfaceSources.set(k,img);imageCache.set(s.url,img);}else surfaceSources.delete(k);
 if(scope)design.scoped[k]=s;else design.finishes[g]=s;
 refreshDesignFinishes();persist(`Applied ${palette[s.key][0]} · ${g}`);materialForm();deckForm();
}
$('material-selected').onclick=()=>{const finish=$('finish').value;if(finish==='custom'){status('Choose a library finish to apply to the selection.');return;}if(direct.finishSelected({finish}))status(`${palette[finish][0]} applied to the selection. Use History to undo.`);};
$('surface').onchange=()=>{scopes();materialForm();};scopeEl.onchange=materialForm;$('finish').onchange=()=>chooseFinish($('finish').value);
$('material-form').onsubmit=async e=>{
 e.preventDefault();const g=$('surface').value,scope=scopeEl.value,key=$('finish').value,spec={key,w:+$('tile-w').value,l:+$('tile-l').value},button=e.submitter;
 if(key!=='custom'){installMaterial(g,scope,spec);status(`${palette[key][0]} applied · ${spec.w} × ${spec.l} in.`);return;}
 button.disabled=true;try{const url=webURL($('image-url').value.trim());if(!url)throw Error('Use an HTTP or HTTPS product link.');
 await resolveProduct({kind:'surface',surface:g,scope,url},`Apply material ${url}`);
 }catch(e){status(e.message);}finally{button.disabled=false;}
};
function newObject(type,level){
 const outline=P.floors[level].outline;
 const xs=outline.map(p=>p[0]),zs=outline.map(p=>p[1]);
 const bounds=[Math.min(...xs),Math.max(...xs),Math.min(...zs),Math.max(...zs)];
 const [x,X,z,Z]=bounds, points=[.5,.3,.7].flatMap(a=>[.5,.3,.7].map(b=>[x+(X-x)*a,z+(Z-z)*b])).filter(p=>inPoly(...p,outline));
 const count=design.objects.filter(o=>o.level===level).length;
 return definition(type,...(points[count%points.length]||outline[0]),level);
}
if(G){$('object-level').replaceChildren(...levels.map((_,i)=>new Option(levelLabel(i),i)));$('both').textContent='All floors';}
function addCabinets({id,qty,width,height,kind,color='#e9e6de',style='shaker',productUrl='',where=''}){
 const fail=text=>({ok:false,text});
 if(!widths.includes(width)||!heights[kind]?.includes(height)||design.objects.length+qty>250)return fail('Choose a standard cabinet size.');
 if(productUrl&&!webURL(productUrl))return fail('Use an HTTP or HTTPS product link.');
 const selection=sourceModules.find(m=>m.target===direct.selection()?.id);
 const runs=[...moduleRuns.values()].filter(r=>r.kind===kind&&(!id||r.id===id));
 const matched=where&&runs.filter(r=>where.includes(r.run.label.split(' · ').at(-1).toLowerCase()));
 const candidates=matched?.length?matched:selection&&runs.some(r=>r.id===selection.run)?runs.filter(r=>r.id===selection.run):runs;
 if(!candidates.length)return fail('No matching cabinet run.');
 if(where&&!matched?.length&&!/\b(sink|fridge|refrigerator)\b/.test(where))return fail('Name the cabinet run, or choose it in Add.');
 root.updateMatrixWorld(true);
 const landmark=/\bsink\b/.test(where)?root.getObjectByName('Island sink'):/\b(fridge|refrigerator)\b/.test(where)?built.appliances.find(o=>o.kind==='fridge')?.m:null;
 if(where&&!matched?.length&&!landmark)return fail('I could not find that landmark.');
 const hint=landmark?.getWorldPosition(new T.Vector3());
 const attempts=[];
 for(const r of candidates){
  const boxes=[];
  levels[r.level].traverse(m=>{if(m.isMesh&&m.visible&&!surfaceModel.prunes(m)&&(m.userData.cabinet||m.userData.appliance||m.userData.wallSolid||m.userData.kind==='wall'))boxes.push(new T.Box3().setFromObject(m,true));});
  for(const o of design.objects.filter(o=>o.level===r.level))if(!surfaceModel.prunes(nodes.get(o.id)))boxes.push(new T.Box3().setFromObject(nodes.get(o.id),true));
  const depth=Math.min(kind==='upper'?12:24,Math.floor(r.body.size[r.side]*120)/10);
  let preferred=selection?.run===r.id?selection.mid:hint?.[r.axis];
  if(hint&&/\bleft of\b/.test(where)&&r.axis==='x')preferred-=width/24+.5;
  const fitted=[];
  for(let i=0;i<qty;i++){
   const slot=findModuleSlot(r,{width,depth,height,kind,floorY:floorY(r.level),preferred,boxes});
   if(!slot)break;
   if(hint&&/\bleft of\b/.test(where)&&(r.axis!=='x'||slot.x+width/24>hint.x))break;
   if(hint&&/\b(over|above)\b/.test(where)&&(Math.abs(slot.x-hint.x)>width/24||Math.abs(slot.z-hint.z)>1))break;
   const o={...definition('cabinet',slot.x,slot.z,r.level),...slot,w:width,d:depth,h:height,label:`${width} in ${kind} cabinet`,color,module:{run:r.id,kind,style},...(productUrl?{productUrl:webURL(productUrl)}:{})};
   const x=(r.axis==='x'?width:depth)/24,z=(r.axis==='x'?depth:width)/24;
   const bound=new T.Box3(new T.Vector3(o.x-x,o.baseY,o.z-z),new T.Vector3(o.x+x,o.baseY+height/12,o.z+z));
   boxes.push(bound);fitted.push(o);
  }
  if(fitted.length===qty)attempts.push(fitted);
 }
 if(!attempts.length)return fail(`No clear space for ${qty===1?'a':qty} ${width} in ${kind} cabinet${qty===1?'':'s'}. Remove a module or try a narrower size.`);
 if(attempts.length>1&&!id&&!selection&&!landmark)return fail('Which cabinet run? Name it or choose it in Add.');
 const items=attempts[0];
 // Commit each cabinet independently, including undo/redo and estimate updates.
 for(const o of items){design.objects.push(o);redraw();direct.select({id:`object:${o.id}`},false);persist(`Added ${o.label}`);}
 return {ok:true,text:`Added ${qty===1?items[0].label:`${qty} ${width} in ${kind} cabinets`}.`};
}
function cabinetText(text){
 const c=describeCabinetAdd(text);if(!c)return false;
 const msg=addCabinets({...c,height:heights[c.kind][0]});$('surface-result').textContent=msg.text;return msg.ok?true:null;
}
cabinetUI({$,runs:moduleRuns,add:addCabinets,status});
function objectForm(){const [label,w,d,h,color]=library[$('object-type').value];$('object-w').value=w;$('object-d').value=d;$('object-h').value=h;$('object-color').value=color;$('object-label').placeholder=label;}
$('object-type').onchange=objectForm;
function add(o){design.objects.push(o);floor=o.level>0&&Number.isInteger(o.level)?'cut':o.level==='roof'?'both':floor;redraw();direct.select({id:`object:${o.id}`},false);persist(`Added ${o.label}`);status(`${o.label} added.`);}
$('object-form').onsubmit=e=>{e.preventDefault();const level=+$('object-level').value;const o=newObject($('object-type').value,level);Object.assign(o,{w:+$('object-w').value,d:+$('object-d').value,h:+$('object-h').value,color:$('object-color').value,label:$('object-label').value.trim()||o.label});add(o);$('object-label').value='';};
function deckForm(){const d=deck();$('deck-submit').textContent=d?'Update deck':'Add flat deck';$('deck-height').value=d?.lift??12;$('deck-rail').value=d?.rail??'glass';$('deck-finish').value=design.finishes.deck.key==='custom'?'':design.finishes.deck.key;}
$('deck-form').onsubmit=e=>{e.preventDefault();const d=deck()||definition('deck',...roofDesign.center,'roof');d.lift=+$('deck-height').value;d.rail=$('deck-rail').value;const key=$('deck-finish').value;if(key&&key!==design.finishes.deck.key){design.finishes.deck={key,w:palette[key][1],l:palette[key][2]};surfaceSources.delete('deck');}if(!deck())add(d);else{redraw();direct.select({id:`object:${d.id}`},false);persist('Updated roof deck');status('Roof deck updated.');}orbitMode();setFloor('both');focusDeck();materialForm();};
function focusDeck(){const d=deck(),y=deckY(),bb=new T.Box3().setFromObject(roof,true),center=bb.getCenter(new T.Vector3()),span=Math.max(bb.max.x-bb.min.x,bb.max.z-bb.min.z,20);focusView([center.x+span*.55,y+span*.55,center.z+span*.64],[center.x,y,center.z]);}
function addYard(type,length){
 const existing=yardObjects();const point=yardStart(siteDesign.lot,P.floors[0].outline,treeReference,existing);
 if(!point){status('No open yard area is available in this site plan.');return;}
 const o=definition(type,point.x,point.z,'yard');if(length)o.w=Math.round(length*12);
 add(o);orbitMode();focusView([o.x-18,24,o.z+27],[o.x,0,o.z]);
}
for(const b of document.querySelectorAll('[data-add]'))b.onclick=()=>{
 const type=b.dataset.add,d=deck();
 if(['tree','plant'].includes(type)){addYard(type);return;}
 if(!d){status('Add a flat deck first.');return;}
 if(type==='extstairs'){
  if(design.objects.some(o=>o.type===type)){status('This deck already has a stair.');return;}
  if(roofDesign.access.length<5){status('There is no roof edge wide enough for the stair concept.');return;}
  add(definition(type,roofDesign.stairs.x,roofDesign.stairs.z,'roof'));
 }else {
  const n=design.objects.filter(o=>o.level==='roof'&&!fixedToRoof(o)).length;
  const x=d.x+(n%3-1)*7,z=d.z+(n>=3?5:0);
  add(definition(type,inPoly(x,z,roofDesign.points)?x:d.x,inPoly(x,z,roofDesign.points)?z:d.z,'roof'));
 }
 if(type==='tub')status('Hot tub added. Needs an engineer to check.');
};
$('fence-form').onsubmit=e=>{e.preventDefault();addYard('fence',+$('fence-l').value);};

const key=selectedScene?sceneKey(selectedScene.id):G?`house-design-${houseKey()}`:'live-oak-design-v1';
viewBookmarks($,key,{status,capture:()=>({floor,eye:camera.position.toArray(),target:(['walk','fly'].includes(mode)?camera.getWorldDirection(new T.Vector3()).multiplyScalar(4).add(camera.position):orbit.target).toArray()}),open:v=>{if(!['ground','cut','both'].includes(v?.floor)||![v.eye,v.target].every(p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)))return;orbitMode();showFront(false);setFloor(v.floor);focusView(v.eye,v.target);}});
const sync=key==='live-oak-design-v1'?studioSave({key,report:text=>{$('studio-save-status').hidden=false;$('studio-save-status').textContent=text;$('studio-save-button').textContent=text.startsWith('Newer')?'Download draft':'Retry save';},button:$('studio-save-button')}):null;
if(sync){$('save').textContent='Save now';$('file-save-help').textContent='Design edits save automatically to your studio. Download JSON for an editable backup, or GLB for Unreal.';}
function saveDesign(syncEdit=true){
 const raw=JSON.stringify({...design,history:history.json()});
 if(sync&&syncEdit!==false)sync.enqueue(raw);
 try{localStorage.setItem(key,raw);return true;}catch{return !!sync;}
}
function persist(label='Updated model'){hideBloomUndo();pointTalk?.cancel();history.record(label);shopThis?.invalidate();shopThis?.refresh();renderEstimate();return saveDesign();}

function validate(d){
 if(d?.version!==1||!Array.isArray(d.objects)||d.objects.length>250)throw Error('Not a supported design file.');
 const numeric=(v,lo,hi)=>typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi;
 if(d.house&&d.house!==houseKey())throw Error('This design belongs to a different house.');
 const cleanFinish=s=>{
  if(!s||!Object.hasOwn(palette,s.key)||![s.w,s.l].every(n=>numeric(n,1,240))||(s.key==='custom'&&!webURL(s.url)))throw Error('Invalid material settings.');
  const p=shopProduct(s.shopId),pattern=p?.kind==='floor'&&s.pattern?floorPattern(p,s.pattern):undefined;
  if(catalogFloor(p)&&s.key==='custom'&&s.url===catalogFloorURL(p)){const {price,coverage,minCases,checked}=s.offer??{};if(!numeric(price,0,1e6)||!numeric(coverage,.01,1e5)||!numeric(minCases,0,1e5)||!Number.isInteger(minCases)||!/^\d{4}-\d{2}-\d{2}$/.test(checked))throw Error('Invalid floor catalog price.');return {key:'custom',w:p.w,l:p.l,url:s.url,productUrl:p.url,shopId:p.id,offer:{price,coverage,minCases,checked}};}
  if(p?.kind==='floor'&&s.key==='custom'&&[grainURL(p,pattern),legacyGrainURL(p,pattern)].includes(s.url))return {key:s.key,w:p.w,l:p.l,url:s.url,productUrl:p.url,shopId:p.id,...(pattern?{pattern}:{})};
  return {key:s.key,w:s.w,l:s.l,...(s.key==='custom'?{url:webURL(s.url),productUrl:webURL(s.productUrl)||webURL(s.url)}:{})};
 };
 const finishes=Object.fromEntries(Object.keys(finishDefaults).map(g=>[g,cleanFinish(d.finishes?.[g])]));
 const ids=new Set();const objects=d.objects.map(o=>{
  if(!o||!Object.hasOwn(library,o.type)||!['yard','roof',...levels.map((_,i)=>i)].includes(o.level)||typeof o.id!=='string'||o.id.length>100||ids.has(o.id)||typeof o.label!=='string'||o.label.length>60||!/^#[0-9a-f]{6}$/i.test(o.color)||!numeric(o.x,-1e6,1e6)||!numeric(o.z,-1e6,1e6)||![o.w,o.d,o.h].every(n=>numeric(n,1,1560))||![0,1,2,3].includes(o.turn))throw Error('Invalid object settings.');ids.add(o.id);
  if(o.type==='deck'&&(o.level!=='roof'||!numeric(o.lift,4,60)||!['glass','steel','cable'].includes(o.rail)||o.w<36||o.d<36))throw Error('Invalid roof deck.');
  const fields=['id','type','label','level','w','d','h','color','x','z','turn',...(o.type==='deck'?['rail','lift']:[])];const item=Object.fromEntries(fields.map(k=>[k,o[k]]));
  if(o.liftIn!==undefined){if(!Number.isInteger(o.level)||!numeric(o.liftIn,0,110))throw Error('Invalid fixture height.');item.liftIn=o.liftIn;}
  if(o.sculpt!==undefined){if(o.type!=='island'||!Number.isInteger(o.level))throw Error('Invalid sculpted island placement.');const spec=cleanIsland(o.sculpt);Object.assign(item,{sculpt:spec,w:spec.w/IN,d:spec.d/IN,h:spec.h/IN});}
  if(o.productUrl){if(!webURL(o.productUrl))throw Error('Invalid product link.');item.productUrl=webURL(o.productUrl);}
  if(o.shopId&&o.type==='appliance'&&shopProduct(o.shopId)?.kind==='range')item.shopId=o.shopId;
  if(o.finish)item.finish=cleanFinish(o.finish);
   if(o.module){
    const r=moduleRuns.get(o.module.run);
    if(o.type!=='cabinet'||!r||o.level!==r.level||r.kind!==o.module.kind||!numeric(o.baseY,-200,1000)||!['shaker','flat','drawers'].includes(o.module.style))throw Error('Invalid cabinet module.');
    item.module={run:r.id,kind:r.kind,style:o.module.style};item.baseY=o.baseY;
   }
  if(o.replaces){const source=built.appliances.find(x=>x.id===o.replaces);if(!source)throw Error('Could not find the replaced fixture.');item.replaces=source.id;item.baseY=source.y;}
  return item;
 });
 if(objects.filter(o=>o.sculpt).length>12)throw Error('Too many sculpted islands.');
 if(objects.filter(o=>o.type==='deck').length>1||(!objects.some(o=>o.type==='deck')&&objects.some(o=>o.level==='roof')))throw Error('Roof objects need one deck.');const scoped=Object.fromEntries(Object.entries(d.scoped||{}).map(([k,v])=>{
  const [g,scope,...rest]=k.split('/');if(rest.length)throw Error('Invalid surface scope.');if(!['floors','interior'].includes(g)||![...rooms.map(roomKey),...levels.map((_,i)=>`floor:${i}`)].includes(scope))throw Error('Unknown room or floor.');return [k,cleanFinish(v)];}));
 const cabinets=Object.fromEntries(Object.entries(d.cabinets||{}).map(([k,v])=>{
  if(!built.cabinets.has(k)||!v||!['d','h'].every(a=>v[a]===undefined||numeric(v[a],1,600))||(v.color&&!/^#[\da-f]{6}$/i.test(v.color)))throw Error('Invalid cabinet settings.');
  return [k,{...(k==='0:island'&&numeric(v.w,1,600)?{w:v.w}:{}),...(v.d!==undefined?{d:v.d}:{}),...(v.h!==undefined?{h:v.h}:{}),...(v.color?{color:v.color}:{}),...(v.finish?{finish:cleanFinish(v.finish)}:{}),...(moduleRuns.has(k)&&Array.isArray(v.wallSpan)&&v.wallSpan.length===2&&v.wallSpan.every(n=>numeric(n,-10000,10000))&&v.wallSpan[1]-v.wallSpan[0]>.5&&v.wallSpan[1]-v.wallSpan[0]<=50?{wallSpan:v.wallSpan}:{}),...(moduleRuns.has(k)&&numeric(v.overhangIn,0,6)?{overhangIn:v.overhangIn}:{})}];}));
 if(!Array.isArray(d.removed??[]))throw Error('Invalid removed objects.');
 const removed=(d.removed||[]).filter(id=>built.appliances.some(o=>o.id===id));
 if(!Array.isArray(d.requests??[])||(d.requests?.length??0)>200||d.requests?.some(r=>typeof r?.text!=='string'||r.text.length>4000||typeof r.reason!=='string'||r.reason.length>300))throw Error('Invalid request queue.');
 const requests=(d.requests||[]).map(({text,reason})=>({text,reason}));
 return {version:1,house:houseKey(),finishes,objects,scoped,cabinets,removed,requests,productDetails:cleanProducts(d.productDetails),estimate:cleanEstimate(d.estimate),estimateLines:cleanLines(d.estimateLines),surfaceOps:cleanOps(d.surfaceOps),directEdits:cleanDirectEdits(d.directEdits),bloom:cleanPlacedBloom(d.bloom)};
}
function cleanProducts(records){
 return Object.fromEntries(Object.entries(records||{}).slice(0,200).flatMap(([url,p])=>{
  if(!webURL(url)||!p||typeof p!=='object')return [];
  const spec=Object.fromEntries(['w','l','d','h'].filter(k=>Number.isFinite(p[k])&&p[k]>=1&&p[k]<=600).map(k=>[k,p[k]]));
  if(webURL(p.image))spec.image=webURL(p.image);
  if(typeof p.title==='string')spec.title=p.title.slice(0,150);
   if(Number.isFinite(p.price)&&p.price>=0&&p.price<=1e7&&['ea','sq ft','box','lf'].includes(p.priceUnit))Object.assign(spec,{price:p.price,priceUnit:p.priceUnit});
   if(typeof p.priceDate==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(p.priceDate))spec.priceDate=p.priceDate;
   if(Number.isFinite(p.coverage)&&p.coverage>0&&p.coverage<1e6)spec.coverage=p.coverage;
  return [[url,spec]];
 }));
}
function download(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);}
let loadBusy=false;
function modelState(d){const {requests,productDetails,...model}=d;return {...model,estimate:cleanEstimate(d.estimate),estimateLines:cleanLines(d.estimateLines)};}
const cleanFloorSelection=value=>Array.isArray(value)?[...new Set(value.filter(k=>floorStudio.valid(k)))]:[];
function cleanHistory(raw,state){
 if(!Array.isArray(raw?.entries)||raw.entries.length<1||!Number.isInteger(raw.cursor)||raw.cursor<0||raw.cursor>=raw.entries.length)return;
 try{
  const entries=raw.entries.map(({label,state:s})=>{
   if(typeof label!=='string'||label.length>350)throw Error('Invalid history');
   const sel=s.selection;
   if(sel&&(typeof sel.id!=='string'||sel.id.length>240))throw Error('Invalid selection');
   if(sel?.extra&&(!Array.isArray(sel.extra)||sel.extra.length>250||sel.extra.some(x=>typeof x==='string'?x.length>240:!x||typeof x.id!=='string'||x.id.length>240||!x.face)))throw Error('Invalid selection');
   for(const x of sel?.extra??[])if(typeof x!=='string')cleanDirectEdits([{target:x.id,kind:'face',face:x.face,amount:0}]);
   if(sel?.face)cleanDirectEdits([{target:sel.id,kind:'face',face:sel.face,amount:0}]);
   return {label,state:{design:modelState(validate(s.design)),selection:sel??null,floorSelection:cleanFloorSelection(s.floorSelection)}};
  });
  // A saved history from before Bloom became part of the model never edited it.
  if(!Object.hasOwn(raw.entries[raw.cursor].state.design,'bloom'))for(const e of entries)e.state.design.bloom=structuredClone(state.bloom);
  if(JSON.stringify(entries[raw.cursor].state.design)!==JSON.stringify(modelState(state)))return;
  return {entries,cursor:raw.cursor};
 }catch{return;}
}
async function restore(raw,{migrateBloom=false,syncEdit=false}={}){if(loadBusy)return;loadBusy=true;try{shopThis?.close();pointTalk?.close();const data=JSON.parse(raw),state=validate(data);if(migrateBloom&&!Object.hasOwn(data,'bloom'))state.bloom=legacyBloom();const savedHistory=cleanHistory(data.history,state);const s=new Map();let misses=0;
 await Promise.all([...new Set([state,...(savedHistory?.entries.map(e=>e.state.design)??[])].flatMap(d=>[...Object.values(d.finishes),...Object.values(d.scoped),...Object.values(d.cabinets).map(v=>v.finish),...d.objects.map(o=>o.finish)]).filter(v=>v?.key==='custom').map(v=>v.url))].map(async url=>{if(imageCache.has(url))return;try{const p=[state,...(savedHistory?.entries.map(e=>e.state.design)??[])].flatMap(d=>Object.values(d.scoped)).find(f=>f.url===url&&f.shopId);imageCache.set(url,await (p?.offer?catalogFloorTexture(shopProduct(p.shopId)):p?plankTexture(shopProduct(p.shopId),p.pattern):productImage(url)));}catch{misses++;}}));
 const restoredDeck=state.objects.find(o=>o.type==='deck');
 if(restoredDeck){[restoredDeck.x,restoredDeck.z]=roofDesign.center;restoredDeck.turn=0;state.objects=state.objects.filter((o,i,a)=>o.type!=='extstairs'||i===a.findIndex(t=>t.type==='extstairs'));for(const o of state.objects)if(o.type==='extstairs'){o.level='roof';o.x=roofDesign.stairs.x;o.z=roofDesign.stairs.z;}}
 else state.objects=state.objects.filter(o=>o.type!=='extstairs');
 direct.reset();surfaceModel.reset();design=state;surfaceSources=s;bloom.restore(design.bloom);direct.select(savedHistory?.entries[savedHistory.cursor].state.selection??null,false);surfaceUI.reset();floorStudio.restore(savedHistory?.entries[savedHistory.cursor].state.floorSelection??[]);redraw();materialForm();queueView();history.start(savedHistory);renderEstimate();saveDesign(syncEdit);loadBusy=false;shopThis?.refresh();status(misses?`Design loaded. ${misses} product image(s) unavailable; default finishes shown for those surfaces.`:'Design loaded.');return true;
 }catch(e){status(`Design not loaded: ${e instanceof SyntaxError?'file is not valid JSON':e.message}`);}finally{loadBusy=false;}}
$('save').onclick=()=>{if(sync){saveDesign();void sync.flush();return;}status(saveDesign()?'Design saved on this browser.':'Browser save unavailable. Download a JSON copy instead.');};
$('load').onclick=()=>{try{const v=localStorage.getItem(key);if(v)restore(v);else status('No design saved on this browser yet.');}catch{status('Browser save unavailable.');}};
$('json').onclick=()=>{download(new Blob([JSON.stringify({...design,history:history.json()},null,2)],{type:'application/json'}),G?'house-design.json':'live-oak-design.json');status('Design file downloaded.');};
$('import').onclick=()=>$('json-file').click();$('json-file').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;try{if(f.size>8*1024*1024)throw Error();await restore(await f.text(),{syncEdit:true});}catch{status('Could not read that design file.');}};
$('glb').onclick=async()=>{
 $('glb').disabled=true;status('Preparing your GLB…');
 try{const bytes=await exportGLB(root,design,stripHiddenSources);download(new Blob([bytes],{type:'model/gltf-binary'}),G?'house-design.glb':'900-w-live-oak.glb');status('Model downloaded.');}
 catch(error){console.error(error);status('Could not export the model. Try again after product images finish loading.');}finally{$('glb').disabled=false;}
};
const {queueView,resolveProduct,stripHiddenSources,updateScale,cabinetView,queue,applyRequest}=wireDesignTools({$,T,root,scene,canvas,camera,guides,rooms,levels,built,library,definition,newObject,objectY,position,productImage,finishDefaults,palette,add,redraw,persist,saveDesign,tab,measureAt,clearPoints,setFloor,orbitMode,focusView,download,status,installMaterial,refreshDesignFinishes,surfaceSources:()=>surfaceSources,islandCommand:text=>islandWords(text),selectedAce,localCabinetFit,localRoomCorrection,localRestorePosition,instantContext,applyInstant,prepareOwnerAce,ownerContext,ownerBaseline,ownerWorkArea,aceTargets,aceApply,previewAce,undoAce,historyIndex:()=>history.json().cursor,historyToken:()=>history.token(),contextShop:text=>openShopText(text),cacheImage:(url,img)=>imageCache.set(url,img),design:()=>design,ray:e=>eventRay(e),visible:isVisible,onMeasure:()=>{measuring=true;tab('measure-panel');},select:o=>direct.select({id:`object:${o.id}`}),surfaceCommand:text=>{const c=cabinetText(text);return c!==false?c:($('edit-surfaces').hidden?direct.command(text):false)||surfaceUI.command(text);},shopText:text=>{if(!shopIntent(text))return false;shop.open(text);return true;},pruneSurface:m=>m.userData.shopCut||m.userData.withdrawn||surfaceModel.prunes(m)||direct.hidden(m)});
// Resolve a selected body or countertop to its wall-backed run, never to the island.
function instantRows(){
 root.updateMatrixWorld(true);
 const walls=currentPlan().flatMap(p=>p.walls);
 return direct.editableRows().filter(r=>/^[A-Za-z0-9_:.@/ \-]+$/.test(r.id)&&r.id.length<=120).map(r=>{
  const u=r.parts[0]?.userData??{}, item=design.objects.find(o=>`object:${o.id}`===r.id), box=r.box;
  const wall=r.parts.map(m=>walls.find(w=>w.id===m.userData.surfaceId&&w.cuttable&&w.active())).find(Boolean);
  return {wall,id:r.id,name:r.name,kind:item?.type??(u.wallSolid?'wall':u.cabinet?'cabinet':u.kind??r.name.split(' ')[0]),bbox:[...box.min.toArray(),...box.max.toArray()],dims:item?[item.w,item.d,item.h]:[(box.max.x-box.min.x)*12,(box.max.z-box.min.z)*12,(box.max.y-box.min.y)*12],finish:item?.finish?.key??item?.color??direct.finishName({id:r.id})??'original',level:u.designLevel,movable:!roomFloors.has(r.id)&&!u.wallSolid&&!u.openingId&&!fixedToRoof(item)};
 });
}
function instantContext(text){const subjects=direct.selectedSubjects();return {payload:editContext(text,instantRows(),subjects),token:history.token(),subjects};}
let ownerWorkCount=0,planWorkCount=0;
function ownerWorkArea(request){
 const rows=request.payload.selection;if(!rows.length)return null;
 const overlays=rows.map(({bbox})=>{
  const box=new T.Box3(new T.Vector3(...bbox.slice(0,3)),new T.Vector3(...bbox.slice(3)));
  box.expandByScalar(.04);const guide=new T.Box3Helper(box,0xa66735);
  guide.material.depthTest=false;guide.material.transparent=true;guide.material.opacity=.8;guide.renderOrder=99;
  scene.add(guide);return guide;
 });
 ownerWorkCount++;$('viewport').dataset.aceWorkArea='true';
 return ()=>{for(const guide of overlays){guide.removeFromParent();guide.geometry.dispose();guide.material.dispose();}if(!--ownerWorkCount)delete $('viewport').dataset.aceWorkArea;};
}
function ownerBaseline(){return modelState(structuredClone(design));}
function ownerContext(request){
 const v=camera.getWorldDirection(new T.Vector3());v.y=0;if(v.lengthSq()<1e-8)v.set(0,0,-1);v.normalize();
 const a=xBearingDeg*Math.PI/180, rows=new Map(instantRows().map(r=>[r.id,r]));
 const unique=list=>[...new Map(list.map(r=>[r.id,r])).values()].map(r=>{
  const c=rows.get(r.id),w=c?.wall;return {...r,...(w?{wall:[w.length*12,w.height*12,w.depth*12]}:{})};
 });
 return {...request.payload,selection:unique(request.payload.selection),axes:{right:[-v.z,v.x],forward:[v.x,v.z],east:[Math.sin(a),Math.cos(a)],north:[Math.cos(a),-Math.sin(a)]}};
}
function planOwnerContext(text,level,ink,rooms){
 const data=currentPlan()[level], walls=data.walls.filter(w=>w.active()&&w.cuttable&&touchedWall(ink,w));
 const points=ink.strokes.flatMap(s=>s.points.flatMap(([x,z])=>[[x-s.radius,z-s.radius],[x+s.radius,z+s.radius]])).concat(ink.rooms.flatMap(r=>r.poly));
 const xs=points.map(p=>p[0]),zs=points.map(p=>p[1]), x=Math.min(...xs),z=Math.min(...zs),X=Math.max(...xs),Z=Math.max(...zs);
 const raw=ink.rooms.length===1&&!ink.strokes.length?ink.rooms[0].poly:[[x,z],[X,z],[X,Z],[x,Z]];
 // Compact the provider polygon; placement is still checked against the exact ink.
 const reduced=raw.filter((v,i)=>Math.hypot(v[0]-raw[(i+1)%raw.length][0],v[1]-raw[(i+1)%raw.length][1])>.08);
 const polygon=(reduced.length>=3?reduced:raw).filter((_,i,all)=>i%Math.max(1,Math.ceil(all.length/120))===0).map(p=>p.map(v=>+v.toFixed(2)));
 const ground=floorY(level), rows=instantRows();
 const wallBox=w=>[Math.min(w.a[0],w.b[0])-w.depth/2,Math.min(w.a[1],w.b[1])-w.depth/2,Math.max(w.a[0],w.b[0])+w.depth/2,Math.max(w.a[1],w.b[1])+w.depth/2,0,w.height];
 const local=b=>b[0]<X&&b[2]>x&&b[1]<Z&&b[3]>z;
 const obstacles=[...data.walls.filter(w=>w.active()).map(wallBox),...data.features.filter(f=>f.active()&&!f.opening).map(f=>[...f.bounds,0,8]),...rows.filter(r=>r.id.startsWith('object:')&&r.level===level).map(({bbox:b})=>[b[0],b[2],b[3],b[5],b[1]-ground,b[4]-ground])].filter(local);
 const selection=walls.slice(0,12).map(w=>({id:w.id,name:'Editable interior wall',kind:'wall',bbox:[Math.min(w.a[0],w.b[0]),ground,Math.min(w.a[1],w.b[1]),Math.max(w.a[0],w.b[0]),ground+w.height,Math.max(w.a[1],w.b[1])],wall:[w.length*12,w.height*12,w.depth*12]}));
 return {payload:{text,selection,nearby:[],area:{level,polygon,anchor:ink.anchor,rooms,obstacles:obstacles.slice(0,40).map(b=>b.slice(0,4).map(v=>+v.toFixed(2)))}},token:history.token(),baseline:ownerBaseline(),paint:{level,ink,walls,obstacles}};
}
const ownerTypes={box:'furniture',chair:'lounge'};
function stageOwner(plan,request,initial){
 const area=request.paint, next=structuredClone(initial), labels=[], rows=new Map(instantRows().map(r=>[r.id,r]));
 const selected=new Set(request.payload.selection.map(r=>r.id)), admitted=new Set([...selected,...request.payload.nearby.map(r=>r.id)]);
 const ops=plan?.ops??(plan?.op==='rename_object'?[plan]:[]);
 if(!Array.isArray(ops)||!ops.length||ops.length>8)throw Error('Ace did not find a usable design change.');
 const faces=new Map((request.subjects??[]).map(s=>[s.id,s.face]));
 const used=[], planned=[];
 const footprint=(op,x,z,occupied)=>{
  const l=x-op.w/24,r=x+op.w/24,t=z-op.d/24,b=z+op.d/24, lift=op.lift??0;
  const nx=Math.max(2,Math.ceil(op.w/4)),nz=Math.max(2,Math.ceil(op.d/4)), outline=P.floors[area.level].outline;
  const box=[l,t,r,b,lift/12,(lift+op.h)/12];
  if(occupied.some(v=>l<v[2]-.02&&r>v[0]+.02&&t<v[3]-.02&&b>v[1]+.02&&box[4]<v[5]-.02&&box[5]>v[4]+.02))return null;
  for(let i=0;i<=nx;i++)for(let j=0;j<=nz;j++){const pt=[l+(r-l)*i/nx,t+(b-t)*j/nz];if(!inside(pt,outline)||!touches(area.ink,pt))return null;}
  return box;
 };
 let shift=[0,0];const fitted=new Map();
 const group=area&&ops.some(o=>o.type==='partition')?ops.filter(o=>o.op==='place'):[];
 if(group.length&&group.every(o=>Array.isArray(o.at)&&o.at.length===2&&[...o.at,o.w,o.d,o.h,o.lift].every(Number.isFinite))){
  const poly=request.payload.area.polygon,xs=poly.map(p=>p[0]),zs=poly.map(p=>p[1]);
  const min=[Math.min(...xs),Math.min(...zs)],max=[Math.max(...xs),Math.max(...zs)];
  const options=[];
  for(const turn of [false,true]){
   const center=group[0].at;
   const pieces=group.map(o=>({...o,...(turn?{at:[center[0]-(o.at[1]-center[1]),center[1]+(o.at[0]-center[0])],w:o.d,d:o.w}:{})}));
   const px=pieces.map(o=>o.at[0]),pz=pieces.map(o=>o.at[1]);
   const candidates=[[0,0]];
   for(let dx=Math.ceil((min[0]-Math.min(...px))*4)/4;dx<=max[0]-Math.max(...px);dx+=.25)
    for(let dz=Math.ceil((min[1]-Math.min(...pz))*4)/4;dz<=max[1]-Math.max(...pz);dz+=.25)candidates.push([dx,dz]);
   candidates.sort((a,b)=>Math.hypot(...a)-Math.hypot(...b));
   const found=candidates.find(([dx,dz])=>{const boxes=[...area.obstacles];return pieces.every(o=>{const b=footprint(o,snap(o.at[0]+dx),snap(o.at[1]+dz),boxes);if(b)boxes.push(b);return !!b;});});
   if(found)options.push({pieces,found,score:Math.hypot(...found)+(turn?3:0)});
  }
  const best=options.sort((a,b)=>a.score-b.score)[0];
  if(best){shift=best.found;best.pieces.forEach((o,i)=>fitted.set(group[i],o));}
 }
 for(const original of ops){
  const op=fitted.get(original)??original;
  const r=rows.get(op.id), item=next.objects.find(o=>`object:${o.id}`===op.id), face=faces.get(op.id);
  const bounded=(v,a,b)=>Number.isFinite(v)&&v>=a&&v<=b;
  if(op.op==='restore_position'){
   if(ops.length!==1||!selected.has(op.id)||face)throw Error('Select the entire kitchen island to restore its original position.');
   Object.assign(next,stageOriginalPosition(next,op.id));labels.push('Restored the kitchen island to its original position');continue;
  }
  if(op.op==='correct_room'){
   if(ops.length!==1||!area||op.id!=='area')throw Error('Paint or tap the rooms to correct.');
   const intent=roomCorrectionIntent(op.action==='label'?`relabel this as ${op.label}`:op.action==='merge'?'merge these rooms':op.label==='closet'?'remove these closets':'make this open space');
   if(!intent||intent.kind!==op.action)throw Error('Name the room type or mark the area to open.');
   const {ops:batch,label}=planRoomCorrection(intent,{area:area.ink,rooms:rooms.filter(r=>r.level===area.level),walls:currentPlan()[area.level].walls,reviewed:reviewedRoomCorrections,nameOf:roomName,isDeleted:id=>next.surfaceOps.some(o=>o.target===id&&o.kind==='delete')});
   next.surfaceOps=cleanOps([...next.surfaceOps,...batch.map(o=>({...o,id:uuid()}))]);labels.push(label);continue;
  }
  if(op.op==='place'||op.op==='add_object'){
   const type=ownerTypes[op.type]??op.type;
   if(!Object.hasOwn(library,type)||fixedToRoof({type})||!([op.w,op.d,op.h].every(n=>bounded(n,1,240)))||!/^#[a-f0-9]{6}$/i.test(op.color)||next.objects.length>=250||typeof op.label!=='string'||!op.label.trim()||op.label.length>60)throw Error('That fixture cannot be placed.');
   const lev=area?.level??(Number.isInteger(r?.level)?r.level:null),outline=P.floors[lev]?.outline;
   if(!outline||(!area&&(!r||!admitted.has(op.id)))||(area&&op.id!=='area'))throw Error('Select a floor-level anchor first.');
   const center=area?op.at?.map((v,i)=>v+shift[i]):[(r.bbox[0]+r.bbox[3])/2+op.offset[0]/12,(r.bbox[2]+r.bbox[5])/2+op.offset[2]/12];
   const lift=area?op.lift:0;
   if(!center?.every(x=>bounded(x,-10000,10000))||!bounded(lift,0,110))throw Error('Invalid fixture position.');
   const fit=(x,z)=>{
    const left=x-op.w/24, right=x+op.w/24, top=z-op.d/24, bottom=z+op.d/24;
    const nx=Math.max(2,Math.ceil(op.w/4)),nz=Math.max(2,Math.ceil(op.d/4));
    for(let i=0;i<=nx;i++)for(let j=0;j<=nz;j++){
     const p=[left+(right-left)*i/nx,top+(bottom-top)*j/nz];
     if(!inside(p,outline)||(area&&!touches(area.ink,p)))return false;
    }
    const b=[left,top,right,bottom,lift/12,(lift+op.h)/12];
    const obstacles=area?[...area.obstacles,...used]:[];
    if(obstacles.some(v=>b[0]<v[2]-.02&&b[2]>v[0]+.02&&b[1]<v[3]-.02&&b[3]>v[1]+.02&&b[4]<v[5]-.02&&b[5]>v[4]+.02))return false;
    return b;
   };
   let [x,z]=center.map(snap), b=fit(x,z);
   // Small adjustment for schematic fixtures only; preserve exact offsets and partition groups.
   if(!b&&area&&!ops.some(o=>o.type==='partition')){
    const offsets=[];for(let i=-12;i<=12;i++)for(let j=-12;j<=12;j++)offsets.push([i,j]);
    offsets.sort((a,b)=>Math.hypot(...a)-Math.hypot(...b));
    for(const [i,j] of offsets){const xx=snap(x+i/4),zz=snap(z+j/4);b=fit(xx,zz);if(b){x=xx;z=zz;break;}}
   }
   if(!b)throw Error(`${op.label} won’t fit in the available space. Paint a larger clear area.`);
   used.push(b);const o=definition(type,x,z,lev);Object.assign(o,{w:op.w,d:op.d,h:op.h,color:op.color,label:op.label,...(lift?{liftIn:lift}:{})});next.objects.push(o);planned.push(o);labels.push(`added ${o.label}`);continue;
  }
  if((!r||!admitted.has(op.id))&&op.op!=='add_opening')throw Error('That target is no longer available.');
  if(op.op==='add_opening'){
   const w=area?.walls.find(w=>w.id===op.id)??r?.wall;
   if(!selected.has(op.id)||!w?.cuttable||!w.active()||face||!['door','window','opening'].includes(op.kind)||!bounded(op.w,18,72)||!bounded(op.h,18,94)||!bounded(op.sill,0,72)||!bounded(op.offset_in,-240,240)||(op.kind!=='window'&&op.sill!==0))throw Error('Select a clear, editable interior wall.');
   const t=op.offset_in/12, half=op.w/24, prior=next.surfaceOps.filter(o=>o.target===w.id);
   if(Math.abs(t)+half>=w.length/2-.05||(op.sill+op.h)/12>=w.height-.05||prior.some(o=>!['opening','finish','label'].includes(o.kind)||o.kind==='opening'&&Math.abs(t-o.station)<half+o.w/24+.05))throw Error('The opening crosses a wall edge or existing opening.');
   if(area&&![-half,0,half].every(d=>{const u=.5+(t+d)/w.length;return touches(area.ink,w.a.map((v,i)=>v+(w.b[i]-v)*u),w.depth/2);}))throw Error('Paint across the full width of the proposed opening.');
   next.surfaceOps.push({id:uuid(),target:w.id,kind:'opening',openingType:op.kind,w:op.w,h:op.h,sill:op.sill,station:t});labels.push(`added ${op.w} in ${op.kind}`);continue;
  }
  if(op.op==='rename_object'){
   if(!item||!selected.has(op.id)||face||typeof op.label!=='string'||!op.label.trim()||op.label.length>60||/[\x00-\x1f\x7f]/.test(op.label))throw Error('Select the placed object to rename.');
   labels.push(`renamed ${item.label} to ${op.label}`);item.label=op.label;continue;
  }
  if(['fit_run_to_wall','counter_flush','cabinet_depth'].includes(op.op)){
   const fit=fitLayout(r.id);if(!fit||face)throw Error('Select a wall-backed base cabinet or counter.');
   const c=next.cabinets[fit.id]??={};
   if(op.op==='cabinet_depth'&&bounded(op.depth_in,8,48))c.d=op.depth_in;
   else if(op.op==='counter_flush'&&bounded(op.overhang_in,0,6))c.overhangIn=op.overhang_in;
   else if(op.op==='fit_run_to_wall'){
    if(next.objects.some(o=>o.module?.run===fit.id)||next.directEdits.some(o=>['move','rotate','delete'].includes(o.kind)&&fit.modules.some(m=>moduleTarget(m.id)===o.target)))throw Error('Restore the continuous run before fitting it.');
    const span=fit.wallSpan??clearWallSpan(fit);if(!span)throw Error('No clear span between walls.');c.wallSpan=span;
   }else throw Error('That cabinet dimension is not supported.');
   labels.push(`${fit.run.label}: ${op.op==='cabinet_depth'?`${op.depth_in} in deep`:op.op==='counter_flush'?`${op.overhang_in} in overhang`:'wall to wall'}`);continue;
  }
  if(['move','rotate','delete','duplicate','resize'].includes(op.op)&&(!item||fixedToRoof(item)||item.replaces||face))throw Error(`This edit needs a movable placed object, not ${r.name}.`);
  if(op.op==='move'&&item){
   const [dx,,dz]=op.delta_in??[];const poly=P.floors[item.level]?.outline;
   const box=r.bbox;
   if(poly&&(dx||dz)&&[[box[0],box[2]],[box[0],box[5]],[box[3],box[2]],[box[3],box[5]]].some(([x,z])=>!inside([x+dx/12,z+dz/12],poly)))throw Error(`${r.name} would leave this floor.`);
  }
  if(op.op==='duplicate'){
   if(!item||!Array.isArray(op.offset)||op.offset.length!==3||op.offset[1]!==0||!op.offset.every(v=>bounded(v,-600,600))||next.objects.length>=250)throw Error('Invalid copy offset.');
   const [dx,,dz]=op.offset, copy={...structuredClone(item),id:uuid(),label:`${item.label.slice(0,54)} copy`,x:(r.bbox[0]+r.bbox[3])/2+dx/12,z:(r.bbox[2]+r.bbox[5])/2+dz/12};
   const outline=P.floors[copy.level]?.outline;if(outline&&!inside([copy.x,copy.z],outline))throw Error('The copy leaves the floor.');
   next.objects.push(copy);labels.push(`duplicated ${r.name}`);continue;
  }
  const resolved=op.op==='paint'?{...op,op:'set_finish'}:op;
  const staged=stageSceneEdits([resolved],{state:next,rows:[r],palette,definition,uuid,faces});
  Object.assign(next,staged.next);if(op.op==='delete')rows.delete(op.id);labels.push(staged.label);
 }
 validate(next);return {next,label:labels.join('; '),planned};
}
function prepareOwnerAce(plan,request){
 const ops=plan.ops??[plan], targets=new Set(ops.map(o=>o.id));
 const baseline=request.baseline;
 const roomEdit=ops.some(o=>o.op==='correct_room');
 const relevant=(snapshot,current)=>{
  const values=(s)=>{
   const nearPaint=o=>request.paint&&o.level===request.paint.level&&touches(request.paint.ink,[o.x,o.z],Math.hypot(o.w,o.d)/24);
   const touchedObjects=s.objects.filter(o=>targets.has(`object:${o.id}`)||nearPaint(o));
   const physical=new Set([...targets,...touchedObjects.map(o=>`object:${o.id}`)]);
   const cabin=new Set([...targets].map(id=>fitLayout(id)?.id).filter(Boolean));
   const wall=new Set([...targets,...(request.paint?.walls??[]).map(w=>w.id)]);
   return [s.house,roomEdit?s.surfaceOps:null,touchedObjects,s.directEdits.filter(o=>physical.has(o.target)),s.surfaceOps.filter(o=>wall.has(o.target)),[...cabin].map(id=>s.cabinets[id])];
  };
  return JSON.stringify(values(snapshot))===JSON.stringify(values(current));
 };
 const check=()=>{
  if(loadBusy||baked.enabled||!baseline||!relevant(baseline,design))throw Error('This part of the design changed. Nothing was overwritten. Submit again to preview the current design.');
 };
 check();const old=design,{next,label,planned}=stageOwner(plan,request,old);
 if(JSON.stringify(modelState(next))===JSON.stringify(modelState(old)))throw Error('That change is already in the design.');
 // Render on the real model, snapshot, and restore in the same JS turn. Nothing is saved until Keep.
 let image;
 const previewCamera=camera.clone(), sel=direct.selection();
 const proposedTargets=[...new Set((plan.ops??[plan]).map(o=>o.id))];
 try{
  design=next;redraw();
  if(request.paint||planned.length||proposedTargets.length){
   const boxes=new T.Box3();
   for(const o of planned){const b=direct.box('object:'+o.id);if(b)boxes.union(b);}
   for(const id of proposedTargets){const b=direct.box(id);if(b&&!b.isEmpty())boxes.union(b);}
   if(request.paint&&boxes.isEmpty()){const [x,z]=request.paint.ink.anchor,y=floorY(request.paint.level);boxes.expandByPoint(new T.Vector3(x-3,y,z-3));boxes.expandByPoint(new T.Vector3(x+3,y+8,z+3));}
   if(!boxes.isEmpty()){
    const mid=boxes.getCenter(new T.Vector3()), size=boxes.getSize(new T.Vector3()), distance=Math.max(6,size.length()*1.5);
    previewCamera.position.copy(mid).addScaledVector(new T.Vector3(1,.95,1).normalize(),distance);previewCamera.lookAt(mid);previewCamera.updateMatrixWorld(true);
   }
  }
  renderer.render(scene,previewCamera);image=canvas.toDataURL('image/jpeg',.77);
 }finally{design=old;direct.select(sel,false);redraw();renderer.render(scene,camera);}
 return {label,image,pieces:planned,commit(){
  check();const current=design,before=history.json().cursor,currentSelection=direct.selection();
  const updated=current===old&&JSON.stringify(modelState(current))===JSON.stringify(baseline)?next:stageOwner(plan,request,current).next;
  try{design=updated;redraw();}catch(err){design=current;redraw();throw err;}
  const saved=history.record(label,saveDesign);if(!saved){design=current;direct.select(currentSelection,false);redraw();throw Error('This browser couldn’t save the edit. Nothing was changed.');}
  pointTalk?.cancel();shopThis?.invalidate();shopThis?.refresh();renderEstimate();
  const token=history.token();return {changed:true,saved:true,message:label,undo:()=>undoAce(before,token)};
 }};
}
function applyInstant(ops, request){
 if(loadBusy||baked.enabled||request.token!==history.token()||JSON.stringify(direct.selectedSubjects())!==JSON.stringify(request.subjects))throw Error('The selection or design changed. Try again.');
 const before=historyIndexForInstant(),rows=instantRows();
 const admitted=new Set([...request.payload.selection,...request.payload.nearby].map(r=>r.id));
 if(!Array.isArray(ops)||!ops.length||ops.some(op=>!admitted.has(op.id??op.near_id)))throw Error('Could not identify that target.');
 const cabinet=ops.every(op=>['fit_run_to_wall','counter_flush'].includes(op.op))&&ops.every(op=>op.id===ops[0].id);
 if(cabinet)return applyCabinetFit(ops[0].id,{fitWall:ops.some(op=>op.op==='fit_run_to_wall'),overhangIn:ops.find(op=>op.op==='counter_flush')?.overhang_in});
 if(request.subjects.length>1&&request.subjects.some(x=>x.face)&&ops.some(op=>request.subjects.some(x=>x.id===op.id)))throw Error('Use Materials or name a color to change the selected faces together.');
 const face=new Map(request.subjects.map(x=>[x.id,x.face]));
 const island=ops.length===1&&ops[0].op==='resize'&&rows.find(r=>r.id===ops[0].id&&r.name==='Kitchen island');
 if(island&&!island.id.startsWith('object:')&&!face.get(island.id)){
  const run=built.cabinets.get('0:island'),top=run?.parts.find(p=>p.role==='top');
  const w=ops[0].w;
  if(!top||!Number.isFinite(w)||Math.abs(w-top.size.x*12)>36||Math.abs(ops[0].d-island.dims[1])>0.5||Math.abs(ops[0].h-island.dims[2])>0.5)throw Error('This island supports a length edit of up to 36 inches.');
  design.cabinets[run.id]={...design.cabinets[run.id],w};refreshDesignFinishes();
  const label=`Kitchen island length: ${Math.round(w*10)/10} in`,saved=persist(label),token=history.token();
  return {ok:true,changed:true,message:label,saved,undo:()=>undoAce(before,token)};
 }
 const faces=face;
 const {next,label}=stageSceneEdits(ops,{state:design,rows,palette,definition:(type,x,z,level)=>{const resolved={chair:'lounge',box:'furniture'}[type]??type;return Object.hasOwn(library,resolved)?definition(resolved,x,z,Number.isInteger(level)?level:0):null;},uuid,faces});
 next.directEdits=cleanDirectEdits(next.directEdits);
 const old=design;
 if(JSON.stringify(next)===JSON.stringify(old))return {ok:true,changed:false,message:'Already set'};
 try{design=next;redraw();}catch(e){design=old;redraw();throw e;}
 const saved=persist(label),token=history.token();
 return {ok:true,changed:true,message:label,saved,undo:()=>undoAce(before,token)};
}
function historyIndexForInstant(){return history.json().cursor;}
function fitLayout(id){
 return [...moduleRuns.values()].find(r=>r.kind==='base'&&r.run.backAnchored&&r.modules.some(m=>m.parts.some(p=>p.role==='top')&&[moduleTarget(m.id),r.id,r.id.replace(/^(\d+):/,'$1:cabinet:')].includes(id)));
}
function clearWallSpan(r){
 const {axis:a,side:d,body:{pos,size}}=r, sign=d==='x'?1:-1, rear=pos[d]+sign*size[d]/2, front=rear-sign*(design.cabinets[r.id]?.d??r.run.d)/12;
 const depthLo=Math.min(rear,front), depthHi=Math.max(rear,front), walls=[],blocks=[];
 levels[r.level].updateWorldMatrix(true,true);
 levels[r.level].traverse(m=>{
  if(!m.isMesh||!m.visible||m.userData.withdrawn||direct.hidden(m)||surfaceModel.prunes(m)||m.userData.cabinet?.id===r.body.m.userData.cabinet.id)return;
  const u=m.userData;if(!u.wallSolid&&!u.doorLeaf&&!u.appliance&&!u.cabinet)return;
  const b=new T.Box3().setFromObject(m,true);
  if(b.min.y>=pos.y+size.y/2+.14||b.max.y<=pos.y-size.y/2+.08)return;
  const near=sign>0?b.min[d]:b.max[d];
  if(u.wallSolid&&Math.abs(near-rear)<.035&&b.max[a]-b.min[a]>.3)walls.push([b.min[a],b.max[a]]);
  else if(b.max[d]>depthLo+.012&&b.min[d]<depthHi-.012)blocks.push([b.min[a],b.max[a]]);
 });
 const spans=[];for(const w of walls.sort((x,y)=>x[0]-y[0])){const last=spans.at(-1);if(last&&w[0]-last[1]<.035)last[1]=Math.max(last[1],w[1]);else spans.push(w);}
 const span=spans.find(([l,h])=>r.start>=l-.035&&r.end<=h+.035);if(!span)return null;
 let [lo,hi]=span;for(const [l,h] of blocks){if(h<=r.start+.035)lo=Math.max(lo,h);else if(l>=r.end-.035)hi=Math.min(hi,l);else if(h>r.start+.035&&l<r.end-.035)return null;}
 return hi-lo>.5&&hi-lo<=50?[lo,hi]:null;
}
function applyCabinetFit(selectionId,{fitWall=false,overhangIn}={}){
 const start=performance.now(),r=fitLayout(selectionId),before=history.json().cursor;
 if(loadBusy||baked.enabled||!r)return {ok:false,message:'Select a wall-backed base cabinet or its counter first.'};
 if(overhangIn!==undefined&&(!Number.isFinite(overhangIn)||overhangIn<0||overhangIn>6))return {ok:false,message:'Enter an overhang from 0 to 6 inches.'};
 const targets=new Set([r.id.replace(/^(\d+):/,'$1:cabinet:'),...r.modules.map(m=>moduleTarget(m.id))]);
 const old=design.cabinets[r.id],next={...old};
 if(fitWall){
  if(design.objects.some(o=>o.module?.run===r.id)||design.directEdits.some(o=>targets.has(o.target)&&['move','rotate','delete'].includes(o.kind)))return {ok:false,message:'This run has moved, missing, or replacement modules. Restore the continuous run before fitting it.'};
  next.wallSpan=r.wallSpan??clearWallSpan(r);
  if(!next.wallSpan)return {ok:false,message:'Could not identify a clear wall span without crossing an opening or appliance.'};
 }
 if(overhangIn!==undefined)next.overhangIn=overhangIn;
 const label=`${r.run.label}: ${fitWall?'fit wall to wall':''}${fitWall&&overhangIn!==undefined?'; ':''}${overhangIn===undefined?'':overhangIn===0?'counter flush':`counter with ${overhangIn} in overhang`}`;
 if(JSON.stringify(old)===JSON.stringify(next))return {ok:true,message:label+' (already fitted)',changed:false};
 design.cabinets[r.id]=next;refreshDesignFinishes();const saved=persist(label),token=history.token();
 return {ok:true,changed:true,message:label,saved,elapsedMs:performance.now()-start,undo:()=>undoAce(before,token)};
}
const fitRunToWall=selectionId=>applyCabinetFit(selectionId,{fitWall:true});
const counterFlush=(selectionId,overhangIn=0)=>applyCabinetFit(selectionId,{overhangIn});
window.designEditAPI=Object.freeze({fitRunToWall,counterFlush,applyCabinetFit,selectionId:()=>direct.selection()?.id??null});
function localCabinetFit(text){
 const words=text.trim().toLowerCase().replace(/[.!?]+$/,'');
 const match=words.match(/^(?:(?:fit|extend) (?:the |these |this )?(?:kitchen )?(?:base )?cabinets?(?: to span (?:the )?(?:whole |entire )?wall| to (?:the )?wall| wall to wall)|make (?:the |these )?(?:kitchen )?cabinets span (?:the )?(?:whole |entire )?wall)(?: and (?:fit (?:the )?counter(?:top)? to (?:the )?cabinets|make (?:the )?counter(?:top)? flush))?$/);
 const top=/^(?:fit (?:the )?counter(?:top)? to (?:the )?cabinets|make (?:the )?counter(?:top)? flush|line (?:the )?counter(?:top)? up with (?:the )?cabinets)$/.test(words);
 if(!match&&!top)return null;
 return applyCabinetFit(direct.selection()?.id,{fitWall:!!match,overhangIn:top||words.includes(' and ')?0:undefined});
}
$('fit-cabinet-wall').onclick=()=>{const r=applyCabinetFit(direct.selection()?.id,{fitWall:true,overhangIn:0});status(r.message+(r.saved===false?' · Browser save unavailable':''));};
function aceSelectionLabel(){
 const el=$('ace-selection'), subject=$('edit-surfaces').hidden&&direct.subject();
 $('fit-cabinet-wall').hidden=!subject||subject.hasSurfaces||!fitLayout(subject.id)||subject.subjects.length!==1;
 $('wall-finishes-open').hidden=!subject||!direct.wallFaces().length;
 $('material-selected').hidden=!subject||direct.bloomSelected();
 el.hidden=!subject;el.textContent=subject?`Selected: ${subject.name}`:'';
}
function selectedAce(text){
 if(!$('edit-surfaces').hidden)return null;
 const s=direct.subject();if(!s)return null;
 const item=s.id.startsWith('object:')&&design.objects.find(o=>o.id===s.id.slice(7));
 const categories=new Set(`${s.objectName} ${item?.type??''} ${s.parts.map(m=>`${m.userData.fixture??''} ${m.userData.kind??''}`).join(' ')}`.toLowerCase().match(/\b(?:desk|cabinet|island|vanity|wall|floor|door|window|sofa|chair|table|rug|furniture|counter|appliance|shelf|bench|toilet|tub|box|tree|deck|stairs)\b/g)||[]);
 if(s.parts.some(m=>m.userData.cabinet))categories.add('cabinet');
 if(s.hasSurfaces)for(const word of ['face','faces','surface','surfaces'])categories.add(word);
 const command=selectedRequest(text,palette,{names:[s.name,s.objectName,...s.subjects.map(s=>s.name)],categories:[...categories]});
 if(command?.target==='named')return {name:s.name,named:true,command};
 if(direct.bloomSelected()&&command?.kind!=='delete')return {name:s.name,command:command??{kind:'bloom'},apply:()=>{throw Error('Use Bloom to adjust the flowers, lights and base.');}};
 const fail=()=>({name:s.name,command,apply:()=>null});
 if(!command)return fail();
 return {name:s.name,command,apply:()=>{
  const moveable=!fixedToRoof(item);
  let label;
  const targetName=s.subjects.length>1?s.name:s.objectName;
  if(command.kind==='face')return direct.adjustFaces(command.amount);
  if(command.kind==='height')return direct.heightTo(command.dir,command.size);
  if(s.hasSurfaces&&command.kind!=='finish')throw Error('Select only whole objects for this edit. To reshape a face, use Pull in or Push out.');
  if(command.kind==='rotate')return direct.rotate(s.id,command.degrees);
  if(command.kind==='move'&&moveable){
   const forward=camera.getWorldDirection(new T.Vector3());forward.y=0;
   if(forward.lengthSq()<1e-8)forward.set(0,0,-1);else forward.normalize();
   const right=new T.Vector3(-forward.z,0,forward.x), a=xBearingDeg*Math.PI/180;
   const north=new T.Vector3(Math.cos(a),0,-Math.sin(a)),east=new T.Vector3(Math.sin(a),0,Math.cos(a));
   const v={left:right.clone().negate(),right,forward,back:forward.clone().negate(),backward:forward.clone().negate(),up:new T.Vector3(0,1,0),down:new T.Vector3(0,-1,0),north,east,south:north.clone().negate(),west:east.clone().negate()}[command.dir];
   const delta=v.multiplyScalar(command.size).toArray().map(n=>Math.round(n*1e6)/1e6);
   label=`Moved ${targetName} ${command.size} in ${command.dir}`;
   return direct.commitTarget(s.id,'move',delta,label)?label:null;
  }
  if(command.kind==='delete'){
   // A face can be painted on its own; deleting it is not the same as deleting its entire owner.
   if(s.hasSurfaces&&s.subjects.every(s=>s.face||s.id.startsWith('floor:')))throw Error('Select a whole object to remove it.');
   label=`Removed ${targetName}`;
   return direct.commitTarget(s.id,'delete',null,label)?label:null;
  }
  if(command.kind==='finish'){
   label=`Changed ${s.name} to ${command.label}`;
   const props=command.finish?{finish:command.finish}:{color:command.color};
   return direct.finishSelected(props,label)?label:null;
  }

  if(command.kind==='resize'&&s.subjects.length===1&&command.dim==='d'&&!item){
   const m=s.parts.find(p=>p.userData.cabinet), id=m&&`${m.userData.designLevel}:${m.userData.cabinet.id}`, run=built.cabinets.get(id);
   if(run){const depth=design.cabinets[id]?.d??run.d,size=command.relative?depth+command.sign*command.size:command.size;
    if(size<1||size>600)return null;
    (design.cabinets[id]??={}).d=size;redraw();label=`Set ${run.label} depth to ${+size.toFixed(2)} in`;persist(label);return label;}
  }
  if(command.kind==='resize'){
   const batch=s.subjects.map(({id})=>design.objects.find(o=>id===`object:${o.id}`));
   if(batch.some(o=>!o||fixedToRoof(o)||o.replaces||o.sculpt||o.module))throw Error('Resize works on placed objects. Remove any fixed or built-in part from this selection first.');
   const dim=command.dim, sizes=batch.map(o=>command.relative?o[dim]+command.size*command.sign:command.size);
   if(sizes.some(n=>n<1||n>600))throw Error('One of these objects would be outside the 1–600 in size range. Nothing changed.');
   if(batch.every((o,i)=>o[dim]===sizes[i]))return 'No change: the selected objects are already that size';
   batch.forEach((o,i)=>o[dim]=sizes[i]);redraw();label=`Resized ${targetName}`;persist(label);return label;
  }
  if(command.kind==='duplicate'){
   const batch=s.subjects.map(({id})=>design.objects.find(o=>id===`object:${o.id}`));
   if(batch.some(o=>!o||fixedToRoof(o)||o.replaces||o.module))throw Error('Duplicate works on placed objects. Remove any fixed or built-in part first.');
   if(design.objects.length+batch.length>250)throw Error('There isn’t room for that many copies. Nothing changed.');
   const distance=direct.selectionBox().getSize(new T.Vector3()).x+.5;
   const copies=batch.map(o=>({...structuredClone(o),id:uuid(),label:`${o.label.slice(0,55)} copy`,x:o.x+distance}));
   const edits=batch.flatMap((o,i)=>design.directEdits.filter(op=>op.target===`object:${o.id}`).map(op=>({...structuredClone(op),target:`object:${copies[i].id}`,...(op.pivot?{pivot:[op.pivot[0]+distance,...op.pivot.slice(1)]}:{})})));
   design.objects.push(...copies);design.directEdits.push(...edits);redraw();direct.restoreSubjects(copies.map(o=>({id:`object:${o.id}`})));
   label=`Duplicated ${targetName}`;persist(label);return label;
  }
  return null;
 }};
}
function aceTargets(text){
 const command=parseObjectEdit(text,palette);if(!command)return null;
 root.updateMatrixWorld(true);
 const exterior=levels.map(()=>[]);
 const facadeSide=parent=>{const v=new T.Vector3(0,0,1).transformDirection(parent.matrixWorld);return compassSide(v.x,v.z,xBearingDeg);};
 for(const [i,l] of levels.entries())l.traverse(m=>{
  if(!m.isMesh||!m.visible||direct.hidden(m)||surfaceModel.prunes(m))return;
  let side;
  if(G){
   if(!G.house.floors[i].walls.some(w=>w.exterior&&w.id===m.userData.wall))return;
   const v=new T.Vector3(0,m.userData.outerFace===2?1:-1,0).transformDirection(m.matrixWorld);
   side=compassSide(v.x,v.z,G.house.orientation?.xBearingDeg);
  }else if(m.userData.wallSolid&&/^Facade /.test(m.parent.name))side=facadeSide(m.parent);
  if(side)exterior[i].push(Object.assign(new T.Box3().setFromObject(m,true),{side}));
 });
 const items=direct.editableRows().map(r=>{
  const m=r.parts[0], d=m.userData, level=d.designLevel;
  const item=r.id.startsWith('object:')&&design.objects.find(o=>o.id===r.id.slice(7));
  const words=`${r.name} ${d.kind??''} ${d.fixture??''} ${item?.type??''}`.toLowerCase();
  const categories=words.match(/\b(?:counter|island|vanity|desk|tub|toilet|sofa|rug|table|chair|wall|window|door|shelf|fridge|oven|range|washer|dryer|cabinet|bench|dresser)\b/g)||[];
  if(d.cabinet)categories.push('cabinet');if(d.doorLeaf)categories.push('door');if(d.kind==='glass')categories.push('window');
  const side=G?d.compassSide:(m.parent.userData.openingId?facadeSide(m.parent.parent):null);
  const run=d.cabinet&&built.cabinets.get(`${level}:${d.cabinet.id}`);
  return {...r,level,categories,run,item,side};
 });
 const namedRooms=rooms.map(r=>({...r,aliases:r.nameSource?.match(/primary suite/i)&&r.name==='bedroom'?['primary bedroom']:[]}));
 return {command,options:resolveObjectEdit(command,items,namedRooms,exterior,i=>Number.isInteger(i)?floorY(i):0)};
}
function aceApply(c,o){
 if(!direct.editableRows().some(r=>r.id===o.id))return null;
 if(c.kind==='rotate')return direct.rotate(o.id,c.degrees);
 if(c.kind==='cabinet'){
  if(o.item?.sculpt)return null;
  if(!o.run&&!['cabinet','island'].includes(o.item?.type))return null;
  const obj=o.item||(design.cabinets[o.run.id]??{}), base=o.run?.[c.dim];
  const v=c.relative?(obj[c.dim]??base)+c.sign*c.size:c.size;
  if(c.dim&&!(v>=1&&v<=600))return null;
  const patch=c.dim?{[c.dim]:v}:c.finish?{finish:{key:c.finish,w:palette[c.finish][1],l:palette[c.finish][2]}}:{color:c.color};
  if(o.run)design.cabinets[o.run.id]=obj;
  Object.assign(obj,patch);direct.select({id:o.id},false);redraw();const label=`Updated ${o.name}`;persist(label);return label;
 }
 const label=`${c.kind==='delete'?'Removed':'Moved'} ${o.name}`;
 return direct.commitTarget(o.id,c.kind,c.delta,label)?label:null;
}
function previewAce(o){
 direct.select({id:o.id},false);
}
function undoAce(before,after){return history.token()===after&&history.jump(before);}
const showEditLevel=i=>i===0||(i==="roof"?floor==="both":Number.isInteger(i)?floor!=="ground":true);
const surfaceModel=createSurfaceEdits({root,levels,roof,rooms,placed,patches:built.patches,floorY,visible:isVisible,design:()=>design,showLevel:showEditLevel});
const surfaceUI=wireSurfaceUI({$,canvas,scene,model:surfaceModel,ray:eventRay,design:()=>design,persist,floorY,uuid,download,queue,applyRequest,status,onEdit:()=>{direct.reset();direct.sync();refreshWalkColliders();list();}});
const roomFloors=new Map();
for(const [i,l] of levels.entries())l.traverse(m=>{
 if(!m.isMesh||m.userData.surface!=='floors')return;
 for(const r of rooms.filter(r=>r.level===i&&(m.userData.roomScope===roomKey(r)||!m.userData.roomScope&&m.name==='Floor slab')&&!/^stairs?\b/i.test(r.name))){
  const id=`floor:${roomKey(r)}`, name=r.name[0].toUpperCase()+r.name.slice(1)+' floor';
  roomFloors.set(id,{id,m,name,room:{...r,y:floorY(i)},area:area(r.poly)});
 }
});
const direct=directSelection({root,levels,roof,rooms,roomContains:inPoly,floorRows:()=>[...roomFloors.values()].map(row=>{const name=planRoomName(roomName(row.room));return {...row,name:name?name[0].toUpperCase()+name.slice(1)+' floor':'Floor'};}),floorHit:h=>{
 if(h.face.normal.clone().transformDirection(h.object.matrixWorld).y<.6)return null;
 if(h.object.userData.surface!=='floors'&&!h.object.parent?.userData.surfaceId?.startsWith('floor:'))return null;
 return [...roomFloors.values()].find(r=>(r.m===h.object||h.object.userData.roomScope===roomKey(r.room)||h.object.parent?.userData.surfaceId===r.id)&&inPoly(h.point.x,h.point.z,r.room.poly))?.id;
},placed,canvas,camera,ray:eventRay,visible:isVisible,walking:()=>mode==='walk'||mode==='fly',enabled:()=>active!=='plan-panel'&&active!=='floor-studio'&&!measuring&&!loadBusy&&!bloom?.busy()&&!cabStudio?.busy()&&!island?.busy()&&!baked.enabled,canRotate:r=>r.name==='Kitchen island'||r.name.includes(' · Module ')||(r.owner.parent===placed&&!fixedToRoof(design.objects.find(o=>nodes.get(o.id)===r.owner)))||r.owner.userData.editObject===true,canLift:r=>!!r&&!r.room&&!r.owner.userData.sculptedIsland&&(r.owner.parent===placed&&!fixedToRoof(design.objects.find(o=>nodes.get(o.id)===r.owner))||r.owner.userData.editObject===true&&!r.owner.userData.renderWall&&!r.owner.userData.openingId),draggable:id=>id!==BLOOM_ID&&!roomFloors.has(id)&&!fixedToRoof(design.objects.find(o=>`object:${o.id}`===id)),design:()=>design,nodes:()=>nodes,surface:()=>surfaceModel,persist,status,legacy:()=>!$('edit-surfaces').hidden,shopOwnsSelection:()=>!$('shop-this').hidden&&$('shop-this').dataset.kind==='countertop',
  sculpture:()=>bloom?.piece(),removeSculpture:()=>{design.bloom=null;bloom.restore(null);},afterDelete:showBloomUndo,
  wallPicked:faces=>wallStudio.start(faces),
 changed:label=>{selected=direct.placed();list();if(label)persist(label);pointTalk?.refresh();shopThis?.refresh();},
 redraw,
 removePlaced:id=>{const removed=design.objects.find(o=>o.id===id);const ids=new Set(design.objects.filter(o=>o.id===id||(removed?.type==='deck'&&o.level==='roof')).map(o=>o.id));design.objects=design.objects.filter(o=>!ids.has(o.id));design.directEdits=design.directEdits.filter(op=>!op.target.startsWith('object:')||!ids.has(op.target.slice(7)));},
 applied:()=>refreshWalkColliders()
});
const history=editHistory({list:$('history-list'),capture:()=>structuredClone({design:modelState(design),selection:direct.selection(),floorSelection:floorStudio.selection()}),
 apply:s=>{shopThis?.invalidate();pointTalk?.cancel();direct.reset();surfaceSources.clear();design={...s.design,requests:design.requests,productDetails:design.productDetails};direct.select(s.selection,false);floorStudio.restore(s.floorSelection??[]);bloom.restore(design.bloom);redraw();hideBloomUndo();materialForm();shopThis?.refresh();},save:saveDesign});
function planPointTalk(request,subject){
 if(request.kind==='bloom')return bloom.stageTalk(request);
 const ops=direct.stage(request,subject),state=structuredClone(design),costIds=[];
 for(const [i,op] of ops.entries()){
  const costId=`point:${op.target}${op.face?`:${op.face.part}:${op.face.tris[0]}`:''}`.slice(0,220);
  if(op.kind==='delete'){
   for(const id of Object.keys(state.estimateLines))if(id===costId||id.startsWith(`${costId}:`))delete state.estimateLines[id];
   if(op.target.startsWith('object:')){
    const object=state.objects.find(o=>`object:${o.id}`===op.target);
    if(object?.type==='deck')throw Error('Use Roof deck to remove the deck and its attached objects.');
    state.objects=state.objects.filter(o=>o!==object);
    state.directEdits=state.directEdits.filter(o=>o.target!==op.target);
   }else if(op.target===BLOOM_ID){state.bloom=null;}else{
    state.directEdits.push(op);
    const known=sourceModules.some(m=>m.target===op.target||m.legacy===op.target);
    if(!known)state.estimateLines[costId]={item:`Remove ${subject[i].name}`.slice(0,200),category:'Demolition',qty:1,unit:'ea'};
   }
  }else{
   state.directEdits.push(op);
   const id=op.kind==='move'?`${costId}:move`:costId;
   costIds.push(id);
   state.estimateLines[id]={item:`${op.kind==='move'?'Relocate':request.label+' finish'} · ${subject[i].name}`.slice(0,200),category:op.kind==='move'?'Other':'Finishes',qty:1,unit:'ea'};
  }
 }
 const targets=subject.map(s=>s.name).join(', ');
 const finishes=new Set(request.kind==='finish'?subject.map(direct.finishName):[]);
 const from=finishes.size===1?[...finishes][0]:'';
 const scope=subject.length===1&&targets==='Kitchen island'&&!ops[0]?.face?'Kitchen island countertop and base':targets;
 const summary=request.kind==='finish'?`${scope} · ${from?from+' → ':'Finish → '}${request.label}`:`${targets} · ${request.label}`;
 return {ops,state,summary,costIds,label:`${request.label} · ${subject.length===1?subject[0].name:`${subject.length} selections`}`};
}
const estimateData=(state=design)=>estimateRows(state,{modules:sourceModules,rooms,finishDefaults,finishLabel:f=>palette[f.key]?.[0]??f.key,floorArea:r=>area(r.poly),cabinetStudio:cabStudio?.estimate()});
const renderEstimate=wireEstimate({$,design:()=>design,collect:estimateData,previousTotal:()=>{
 const {entries,cursor}=history.json();
 const previous=entries[cursor-1]?.state.design;
 return previous?totals(estimateData({...previous,productDetails:design.productDetails})).total:null;
},persist,download});
$('running-budget').onclick=()=>{
 tab('estimate');const heading=$('estimate-heading');heading.focus({preventScroll:true});heading.scrollIntoView({block:'start'});
};
const shop=wireShop({$,rooms,design:()=>design,tab,status,
 applyRange(p){
  const sources=built.appliances.filter(a=>a.kind==='range'||a.kind==='oven');
  const picked=design.objects.find(o=>o.id===selected);
  const choice=picked?.replaces&&sources.find(a=>a.id===picked.replaces)||sources.find(a=>direct.name()===a.label)|| (sources.length===1?sources[0]:null);
  if(!choice)throw Error('Select the range you want to replace first.');
  const slot=rangeSlot(choice,p);
  if(!slot)throw Error('This range has no verified cabinet opening to refit.');
  const held=design.objects.find(o=>o.replaces===choice.id);
  const item={id:held?.id??uuid(),type:'appliance',label:`Wolf ${p.name}`,w:p.w,d:p.d,h:p.h,x:choice.x,z:slot.back+p.d/24+.03,color:'#b8babb',level:choice.level,turn:choice.turn,baseY:floorY(choice.level),replaces:choice.id,productUrl:p.url,shopId:p.id};
  if(held){design.objects=design.objects.map(o=>o.id===held.id?item:o);design.directEdits=design.directEdits.filter(o=>o.target!==`object:${item.id}`);}
  else design.objects.push(item);
  redraw();persist(`Replaced range with ${p.id}`);
  return `Installed ${p.id} at true size. Base cabinets and counters now leave a ${p.opening}″ opening. Verify hood clearance, utilities and installation with the spec sheet.`;
 },
 applyFloor,
 scale(room){$('surface').value='floors';scopes();$('surface-scope').value=roomKey(room);$('scale-check').click();}
});

let lastFloorEdit;
const availableFloor=r=>r&&!/^stairs?\b/i.test(r.name)&&(!G||surfaceModel.lookup(`floor:${roomKey(r)}`)?.m)&&
 !design.directEdits.some(o=>o.target===`floor:${roomKey(r)}`&&o.kind==='delete')&&
 !design.surfaceOps.some(o=>o.target===`floor:${roomKey(r)}`&&o.kind==='delete');
const floorStudio=wireFloorStudio({$,canvas,scene,rooms,status,
 enabled:()=>mode==='orbit'&&!measuring&&!loadBusy&&!baked.enabled,
 available:availableFloor,pick:e=>{camera.updateMatrixWorld();return surfaceModel.pick(eventRay(e))?.row.room;},
 preview:id=>surfaceModel.preview({id}),record:persist,
 apply:applyFloor,undo:()=>lastFloorEdit&&history.token()===lastFloorEdit&&history.jump(history.json().cursor-1)
});
async function applyFloor(p,targets,layout){
 if(!targets.length)throw Error('Select at least one room.');
 const pattern=layout?floorPattern(p,layout):undefined, url=grainURL(p,pattern), state=history.token();
 let img=imageCache.get(url);
 if(!img){img=await plankTexture(p,pattern);imageCache.set(url,img);}
 if(loadBusy||history.token()!==state||!targets.every(availableFloor))throw Error('The design changed while loading the finish. Try Apply again.');
 const keys=new Set(targets.map(r=>`floor:${roomKey(r)}`));
 for(const room of targets)design.scoped[`floors/${roomKey(room)}`]={key:'custom',w:p.w,l:p.l,url,productUrl:p.url,shopId:p.id,...(pattern?{pattern}:{})};
 design.surfaceOps=design.surfaceOps.filter(op=>!keys.has(op.target)||op.kind!=='finish');
 const title=targets.length===1?`${targets[0].name} floor`:`${targets.length} room floors`;
 redraw();materialForm();
 const saved=persist(`Applied ${p.name} to ${title}`);
 lastFloorEdit=history.token()===state?null:history.token();
 return `Applied ${p.name} · ${title} · ${Math.round(100*floorWaste(pattern))}% waste included.${saved?'':' Browser save unavailable; download a design copy.'}`;
}


function selectedIsland(){const o=design.objects.find(o=>o.id===direct.placed()&&o.sculpt),n=o&&nodes.get(o.id);return n?{...o,x:n.position.x,z:n.position.z}:null;}
function islandFocus(level){const room=rooms.find(r=>r.level===level&&/kitchen/i.test(r.name));const b=islandBounds(room?.poly??P.floors[level].outline);return {x:b.x,z:b.z,span:Math.min(52,Math.max(20,b.w+5,b.d+5))};}
function islandContext(o){
 root.updateMatrixWorld(true);const y=floorY(o.level),a=o.sculpt.yaw+o.turn*Math.PI/2,c=Math.cos(a),s=Math.sin(a),local=([x,z])=>[((x-o.x)*c-(z-o.z)*s)*FT,((x-o.x)*s+(z-o.z)*c)*FT];
 const obstacles=[];
 const add=m=>{if(!m.isMesh||!m.visible||surfaceModel.prunes(m)||direct.hidden(m))return;const b=new T.Box3().setFromObject(m,true);if(b.max.y<=y+.08||b.min.y>=y+o.sculpt.h/FT||b.min.x>o.x+28||b.max.x<o.x-28||b.min.z>o.z+28||b.max.z<o.z-28)return;
  const band=obstacle(m);if(band)obstacles.push(band.edges.map(([x,z])=>local([x,z])));};
 levels[o.level].traverse(m=>{const d=m.userData;if(d.wallSolid||d.kind==='wall'||d.kind==='fixture'||d.cabinet||d.appliance||d.doorLeaf)add(m);});
 for(const row of surfaceModel.displayRows())if(row.wall)row.display.traverse(add);
 for(const item of design.objects)if(item.id!==o.id&&item.level===o.level)nodes.get(item.id)?.traverse(add);
 const outline=P.floors[o.level]?.outline?.map(local), footprint=profile(o.sculpt);
 return {obstacles,wallMm:outline&&!footprint.every(p=>insideIsland(p,outline))?0:null};
}
function commitIsland(draft){
 const old=draft.id&&design.objects.find(o=>o.id===draft.id&&o.sculpt);
 if(loadBusy||draft.id&&!old||!old&&(design.objects.length>=250||design.objects.filter(o=>o.sculpt).length>=12))return false;
 const spec=cleanIsland(draft.sculpt),o={...draft,id:old?.id??uuid(),sculpt:spec,w:spec.w/IN,d:spec.d/IN,h:spec.h/IN};
 if(old){design.objects[design.objects.indexOf(old)]=o;design.directEdits=design.directEdits.filter(edit=>edit.target!==`object:${o.id}`||edit.kind!=='move');}
 else design.objects.push(o);
 if(!isGround(o.level)&&floor==='ground')floor='cut';
 redraw();direct.select({id:`object:${o.id}`},false);
 const label=old?'Updated sculpted island':'Added sculpted island';return `${label}.${persist(label)?'':' Browser save unavailable; download a design copy.'}`;
}
function islandWords(text){
 const o=selectedIsland();if(!o||/\b(?:wall|room|cabinets|bedroom|roof)\b/i.test(text)&&! /\bisland\b/i.test(text))return false;
 const result=parseIsland(text,o.sculpt);
 return result.spec?commitIsland({...o,sculpt:result.spec}):false;
}
var island=wireIsland({$,canvas,scene,renderer,camera,orbit,levels,floorY,planFocus:islandFocus,canStart:()=>mode==='orbit'&&!loadBusy&&!baked.enabled,
 occluders:(level,id,view)=>{const list=[roof,...levels.filter((_,i)=>i!==level),nodes.get(id)];if(view==='3d')list.push(levels[level],...nodes.values(),built.patches);return [...new Set(list)].filter(n=>n?.visible);},
 context:islandContext,selected:selectedIsland,commit:commitIsland,download,status,
 send:async ({id,text},selected)=>{if(G)throw Error('Inbox is not configured for this scene.');const base=document.querySelector('meta[name="unreal-render-api"]')?.content;if(!base)throw Error('Inbox unavailable.');
  const response=await fetch(`${base}/requests`,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',redirect:'error',body:JSON.stringify({id,text,selected,scene:'900-w-live-oak-st'}),signal:AbortSignal.timeout(18000)});
  if(!response.ok||!Number.isSafeInteger((await response.json()).receipt))throw Error('No delivery receipt.');}});
function legacyBloom(){try{return cleanPlacedBloom(JSON.parse(localStorage.getItem('bloom-v1')||'null'));}catch{return null;}}
function hideBloomUndo(){$('bloom-deleted').hidden=true;}
function showBloomUndo(label,saved){
 const token=history.token(),before=history.json().cursor-1;
 $('bloom-deleted-label').textContent=label+(saved?'':' · Not saved in this browser');
 $('bloom-deleted').hidden=false;
 $('bloom-delete-undo').onclick=()=>{if(undoAce(before,token))status('Bloom restored.');else{hideBloomUndo();status('Use Tools → Project → History to restore Bloom.');}};
}
var bloom=wireBloom({$,scene,root,camera,orbit,canvas,renderer,ray:eventRay,visible:isVisible,status,download,orbiting:()=>mode==='orbit',onChange:next=>{
 direct.reset();direct.sync();
 if(JSON.stringify(design.bloom)===JSON.stringify(next))return true;
 const label=next?(design.bloom?'Updated Bloom':'Placed Bloom'):'Cleared Bloom';
 design.bloom=next;planUI?.draw();return persist(label);
}});

let showingPointPreview=false;
function framePointSelection(){
 if(mode!=='orbit')return;
 const box=direct.selectionBox();if(box.isEmpty())return;
 const rect=canvas.getBoundingClientRect();if(!rect.width||!rect.height)return;
 camera.aspect=rect.width/rect.height;camera.updateProjectionMatrix();camera.updateMatrixWorld();
 const points=[];
 for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z])points.push(new T.Vector3(x,y,z));
 const limit=axis=>axis==='x'?.91:.84;
 if(points.every(point=>{const p=point.clone().project(camera);return p.z>=-1&&p.z<=1&&Math.abs(p.x)<limit('x')&&Math.abs(p.y)<limit('y');}))return;
 const center=box.getCenter(new T.Vector3());
 const back=camera.getWorldDirection(new T.Vector3()).negate();
 const right=new T.Vector3().setFromMatrixColumn(camera.matrixWorld,0), up=new T.Vector3().setFromMatrixColumn(camera.matrixWorld,1);
 const v=Math.tan(T.MathUtils.degToRad(camera.fov/2)), h=v*camera.aspect;
 const distance=Math.max(orbit.minDistance,...points.map(point=>{const p=point.clone().sub(center);return p.dot(back)+Math.max(.25,Math.abs(p.dot(right))/(h*limit('x')),Math.abs(p.dot(up))/(v*limit('y')));}));
 let eye=center.clone().addScaledVector(back,Math.min(distance,orbit.maxDistance));
 // Fitting a tall/narrow canvas can back the camera outside the room.
 // Keep the current eye when the fitted sightline crosses intervening geometry.
 if(distance>camera.position.distanceTo(center)){
  const sight=new T.Raycaster(eye,center.clone().sub(eye).normalize());
  const entry=sight.ray.intersectBox(box,new T.Vector3());
  if(entry&&sight.intersectObject(root,true).some(hit=>hit.distance<eye.distanceTo(entry)-.05&&isVisible(hit.object)))eye=camera.position.clone();
 }
 focusView(eye.toArray(),center.toArray());
}

pointTalk=wirePointTalk({$,palette,selection:direct.selectedSubjects,removeSubject:direct.removeSubject,clearSelection:()=>direct.select(null),highlight:direct.highlight,highlightPoint:direct.highlightPoint,frameSelection:framePointSelection,planVoice:()=>planUI?.dictate(),plan:planPointTalk,
 shopText:text=>openShopText(text),revision:()=>history.token(),estimate:estimateData,bloom:{subject:bloom.talkSubject,setReview:bloom.setTalkReview},
 preview:staged=>{
  if(staged?.bloom){bloom.previewTalk(staged);return;}
  bloom.cancelTalk();
  if(!staged&&!showingPointPreview)return;
  showingPointPreview=!!staged;direct.reset();direct.sync(staged?[...design.directEdits,...staged.ops]:undefined);
 },
 commit:staged=>{
  if(staged.bloom)return bloom.commitTalk(staged);
  const before=history.json().cursor,subjects=direct.selectedSubjects();
  // Record any nonhistorical selection change before making the single edit.
  direct.reset();design=staged.state;bloom.restore(design.bloom);if(staged.ops.some(o=>o.kind==='delete'))direct.select(null,false);
  redraw();const saved=persist(staged.label);return {before,token:history.token(),subjects,saved};
 },undo:r=>{if(r.bloom)return bloom.undoTalk(r);if(!undoAce(r.before,r.token))return false;direct.restoreSubjects(r.subjects);return true;}
});
function selectedShopFloor(){
 const selected=direct.selection(),r=roomFloors.get(selected?.id);
 return r&&!baked.enabled&&!loadBusy&&!measuring&&mode==='orbit'&&!selected.extra?.length&&!selected.face&&direct.ids()[0]===r.id&&availableFloor(r.room)&&r.area>0?r:null;
}
function selectedShopTarget(){
 const r=selectedShopFloor();if(r)return r;
 if(baked.enabled||loadBusy||measuring||mode!=='orbit')return null;
 const parts=direct.counterParts();if(parts.length!==1)return null;
 const [part,m]=parts[0],owner=direct.selection().id;
 m.geometry.computeBoundingBox();const size=m.geometry.boundingBox.getSize(new T.Vector3()).multiply(m.getWorldScale(new T.Vector3()));
 const length=Math.max(size.x,size.z)*12,depth=Math.min(size.x,size.z)*12;
 return {id:`${owner}:${part}`,owner,part,kind:'counter',name:m.name,mesh:m,area:size.x*size.z,length,depth};
}
function openShopText(text){
 const target=selectedShopTarget(),q=shopThisQuery(text,!!target,target?.kind);if(q==null)return null;
 if(!target)return 'Select one room floor or countertop to shop from the catalog.';
 if(target.room&&rooms.some(r=>r.name.toLowerCase()!==target.room.name.toLowerCase()&&q.toLowerCase().includes(`for ${r.name.toLowerCase()}`)))return 'This searches only the selected floor. Select the other room first.';
 openShop(q);return true;
}
function openShop(query='',opener){
 pointTalk.close();direct.cancelDrag();showDirectory(false);shopThis.open(query,opener);
}
// The outline uses the same room polygon as the finish patch, not the shared
// structural slab. Keep the helper out of the house tree (picking/export).
const shopBoundary=new T.Group();shopBoundary.name='Shop floor boundary';scene.add(shopBoundary);
const shopEdgeStyles=[{color:0x302718,linewidth:6},{color:0xffe34d,linewidth:3}].map(style=>new LineMaterial({...style,depthTest:false,depthWrite:false,toneMapped:false}));
const shopCounterEdgeStyles=shopEdgeStyles.map(style=>{const m=style.clone();m.depthTest=true;return m;});
function showShopBoundary(target){
 const geometry=shopBoundary.children[0]?.geometry;shopBoundary.clear();geometry?.dispose();
 if(!target)return;
 let points;
 if(target.room){const {poly,y}=target.room;points=[...poly,poly[0]].flatMap(([x,z])=>[x,y+.015,z]);}
 else {
  const m=target.mesh,{min,max}=m.geometry.boundingBox;
  m.updateWorldMatrix(true,false);
  points=[[min.x,min.z],[max.x,min.z],[max.x,max.z],[min.x,max.z],[min.x,min.z]].flatMap(([x,z])=>m.localToWorld(new T.Vector3(x,max.y+.012,z)).toArray());
 }
 const edge=new LineGeometry().setPositions(points);
 shopEdgeStyles.forEach((style,i)=>{const material=target.room?style:shopCounterEdgeStyles[i];const line=new Line2(edge,material);line.renderOrder=70+i;line.raycast=()=>{};shopBoundary.add(line);});
}
shopThis=wireShopThis({$,target:selectedShopTarget,revision:()=>history.token(),tax:()=>design.estimate.tax,boundary:showShopBoundary,
 appliedProduct:t=>t.kind==='counter'?design.estimateLines[`shop-counter:${t.id}`]?.url:design.scoped[`floors/${roomKey(t.room)}`]?.productUrl,
 stage(target,p){
  if(target.kind==='counter'){
   const state=structuredClone(design),id=`shop-counter:${target.id}`;
   state.directEdits=state.directEdits.filter(o=>o.target!==target.owner||o.counterPart!==target.part);
   state.directEdits.push({kind:'finish',target:target.owner,counterPart:target.part,color:p.color});
   const row=counterEstimate(p,target);state.estimateLines[id]=row;
   if(state.estimate.overrides[id]&&design.estimateLines[id]?.url!==row.url)delete state.estimate.overrides[id];
   if(JSON.stringify(state)===JSON.stringify(design))return null;
   const before=estimateData(),after=estimateData(state),order=after.find(r=>r.id===id);
   const a=totals(before),b=totals(after);
   return {state,scenario:floorScenario(before,after),order,incomplete:order.incomplete,changes:[b.material-a.material,b.labor-a.labor,b.salesTax-a.salesTax]};
  }
  const key=`floors/${roomKey(target.room)}`, state=structuredClone(design),url=catalogFloorURL(p),offer=floorOffer(p);
  state.scoped[key]={key:'custom',w:p.w,l:p.l,url,productUrl:p.url,shopId:p.id,offer};
  state.surfaceOps=state.surfaceOps.filter(o=>o.target!==target.id||o.kind!=='finish');
  state.directEdits=state.directEdits.filter(o=>o.target!==target.id||o.kind!=='finish');
  for(const k of Object.keys(state.estimateLines))if(k===`point:${target.id}`||k.startsWith(`point:${target.id}:`))delete state.estimateLines[k];
  if(JSON.stringify(state)===JSON.stringify(design))return null;
  if(!imageCache.has(url))imageCache.set(url,catalogFloorTexture(p));
  const before=estimateData(), after=estimateData(state), row=after.find(r=>r.id.startsWith(`finish:product:${p.id}:`));
  const order=calculate({qty:target.area,waste:10,coverage:offer.coverage,minCases:offer.minCases,price:offer.price,rate:null},0);
  const a=totals(before), b=totals(after);
  return {state,scenario:floorScenario(before,after),order,incomplete:row.incomplete, changes:[b.material-a.material,b.labor-a.labor,b.salesTax-a.salesTax]};
 },
 preview(staged){
  const kept=design;try{if(staged)design=staged.state;refreshDesignFinishes();visibility();}
  finally{design=kept;}
 },
 commit(staged){
  const prior=design,before=history.json().cursor,name=selectedShopTarget().name;
  design=staged.state;
  if(!history.record(`Applied ${staged.p.name} to ${name}`,saveDesign)){
   design=prior;throw Error('Could not save the change. Check browser storage and preview again.');
  }
  redraw();materialForm();return {before,token:history.token()};
 },undo:receipt=>undoAce(receipt.before,receipt.token)
});
$('shop-this-open').onclick=e=>openShop('',e.currentTarget);
$('point-talk-open').onclick=e=>{shopThis?.close();direct.cancelDrag();showDirectory(false);pointTalk.open(false,e.currentTarget);};
$('bl-tell-ace').onclick=e=>{shopThis?.close();pointTalk.open(true,e.currentTarget);$('view').scrollIntoView({block:'start'});};
window.qaBloom=()=>bloom.qa();window.qaBloomPiece=()=>bloom.piece();
var cabStudio=wireCabinetStudio({$,scene,root,camera,orbit,canvas,ray:eventRay,visible:isVisible,status,download,queue,projectKey:key,onChange:renderEstimate});window.qaCabStudio=()=>cabStudio.qa();window.qaCabBox=(s,r,m)=>cabStudio.boxCenter(s,r,m);
var wallStudio=wireWallStudio({$,scene,root,camera,orbit,canvas,ray:eventRay,visible:isVisible,enabled:()=>active!=='floor-studio'&&mode!=='walk'&&!measuring&&!loadBusy&&!bloom?.busy()&&!cabStudio?.busy()&&!island?.busy()&&!baked.enabled&&$('edit-surfaces').hidden,status,queue,download});window.qaWall=()=>wallStudio.qa();window.qaWallFx=v=>wallStudio.toggleFx(v);
let walkColliders,walkWorld;
function entries(){
 const result=[],outline=P.floors[0].outline;
 function add(a,b,t,priority){const dx=b[0]-a[0],dz=b[1]-a[1],d=Math.hypot(dx,dz);if(!d)return;
  const x=a[0]+dx*t/d,z=a[1]+dz*t/d,n=dz/d,m=-dx/d;
  const sign=inPoly(x+n,z+m,outline)?1:-1;result.push({x,z,nx:n*sign,nz:m*sign,priority});}
 if(G){const f=G.house.floors[0],front=G.facades?.orientation?.street_front;
  for(const w of f.walls.filter(w=>w.exterior))for(const o of f.openings.filter(o=>o.wall===w.id&&['entry','door'].includes(o.kind))){
   const length=Math.hypot(w.b[0]-w.a[0],w.b[1]-w.a[1]);
   const lo=Math.max(0,o.at),hi=Math.min(length,o.at+o.width);
   if(hi-lo<.6)continue;
   const a=[w.a[0],-w.a[1]],b=[w.b[0],-w.b[1]];
   const nx=(b[1]-a[1])/length,nz=(a[0]-b[0])/length;
   const t=(lo+hi)/2,x=a[0]+(b[0]-a[0])*t/length,z=a[1]+(b[1]-a[1])*t/length;
   const sign=inPoly(x+nx,z+nz,outline)?1:-1;
   const side=Math.abs(nx)>Math.abs(nz)?(nx*sign<0?'east':'west'):(nz*sign<0?'south':'north');
   const atEntry=rooms.some(r=>r.level===0&&/\b(entry|foyer|vestibule)\b/i.test(`${r.name} ${r.labels??''}`)&&[1,2,3,4,5].some(d=>inPoly(x+nx*sign*d,z+nz*sign*d,r.poly)));
   add(a,b,t,o.kind==='entry'||o.primary?0:atEntry?1:side===front?2:3);
  }
 }
 else outline.forEach((a,j)=>{if(!P.floors[0].facadeDepths[j])return;for(const o of facadeOpenings(0,j))if(o.kind==='entry')add(a,outline[(j+1)%outline.length],(o.startIn+o.widthIn/2)/12,0);});
 return result.sort((a,b)=>a.priority-b.priority);
}
function refreshWalkColliders(){
 walkColliders=levels.map((l,i)=>[...obstacles(l),...surfaceModel.wallBounds(i)]);
 if(mode==='walk')renderer.shadowMap.needsUpdate=true;
 const supports=[],solids=[];
 const add=m=>{const b=obstacle(m);if(b)solids.push(b);};
 for(const l of levels)l.traverse(m=>{
  if(!m.isMesh||!m.visible||surfaceModel.prunes(m)||direct.hidden(m))return;
  const d=m.userData;
  if(m.name==='Floor slab'||d.kind==='floor'&&!d.stair||d.kind==='threshold'||d.kind==='stair'||d.stairTread||d.stairLanding)supports.push(m);
  else if(d.wallSolid||d.kind==='wall'||d.kind==='glass'||d.kind==='fixture'||d.cabinet||d.appliance)add(m);
 });
 for(const row of surfaceModel.displayRows())if(row.wall)row.display.traverse(m=>{if(m.isMesh&&m.visible)add(m);});
 for(const o of design.objects.filter(o=>Number.isInteger(o.level)))nodes.get(o.id)?.traverse(m=>{if(m.isMesh&&m.visible&&!direct.hidden(m))add(m);});
 walkSupports=new Set(supports);
 walkWorld=navigation({supports,solids,rooms:rooms.filter(r=>r.level===0),entries:entries(),datum:floorY(0)});
}
$('unreal').onclick=async()=>{const b=$('unreal');b.disabled=true;status('Preparing the Unreal package…');try{const [x,z]=G?.start[0]??[7.2,-13];const bytes=await unrealZip(root,design,stripHiddenSources,[x,floorY(0),z],surfaceModel.labelExamples());download(new Blob([bytes],{type:'application/zip'}),'unreal-design.zip');status('Unreal package downloaded.');}catch(e){console.error(e);status('Could not prepare the Unreal package.');}finally{b.disabled=false;}};
const baked=wireBakedModel({$,scene,root,renderer,camera,snapshot:()=>{const {requests,productDetails,...state}=design;return state;},floor:()=>floor,status,onEnter:()=>{quality.toggle(false);direct.select(null,false);queueMicrotask(()=>floorStudio.render());}});
wireUnrealRender({$,T,root,design:()=>design,prune:stripHiddenSources,camera,baked,rooms,floorY,outlines:P.floors.map(f=>f.outline)});
new ResizeObserver(()=>{const {clientWidth:w,clientHeight:h}=$('viewport');if(!w||!h)return;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);if(front)showFrontView();}).observe($('viewport'));
let previousRender=performance.now();function frame(now){
 if(mode==='orbit'&&orbit.enabled)orbit.update();if(mode==='walk'&&!planUI?.open())tickWalk();else if(mode==='fly')flyFrame(Math.min(.15,(now-previousRender)/1000));
 baked.visibility();if(!baked.enabled&&!quality.enabled)quality.toggle(true);bloom?.frame();if(!baked.enabled&&!island?.busy())direct.frame();if(!bloom?.renderTalk()&&!island?.frame())renderer.render(scene,camera);previousRender=now;updateScale();
 if(front){const w=$('viewport').clientWidth,h=$('viewport').clientHeight;[...$('corners').children].forEach((b,i)=>{const p=cornerPoint(i).project(camera);b.style.left=`${(p.x+1)*w*.5}px`;b.style.top=`${(1-p.y)*h*.5}px`;b.hidden=p.z>1||Math.abs(p.x)>.98||Math.abs(p.y)>.98;});}
 requestAnimationFrame(frame);
}
window.designView=()=>({realistic:quality.enabled,camera:camera.position.toArray(),eyeHeight:mode==='walk'?camera.position.y-feet.y:null,finishes:structuredClone(design.finishes),objects:structuredClone(design.objects),floorTexture:surfaces('floors')[0]?.userData.finish,deckHeight:deck()?.lift,railHeight:deck()?Math.round(nodes.get(deck().id).children.filter(c=>c.name==='42 in top rail').reduce((m,c)=>Math.max(m,c.position.y+c.geometry.parameters.height/2),0)*12):null,deckCornersY:deck()?roofDesign.points.map(()=>nodes.get(deck().id).position.y):[]});
// Local QA camera only; normal editor controls and saved designs do not change.
if(new URLSearchParams(location.search).has('qa')&&['localhost','127.0.0.1'].includes(location.hostname)){
 window.qaExteriorView=(eye,target,fov,landmarks=[])=>{
  ({target,fov}=frameLandmarks(eye,target,fov,camera.aspect,landmarks));
  camera.fov=fov;camera.updateProjectionMatrix();camera.position.set(...eye);camera.lookAt(...target);
  orbit.enabled=false;mode='photo';renderer.render(scene,camera);
 };
 // OpenCV extrinsics use right/down/forward; Three uses right/up/back.
 window.qaListingCamera=({eye,rotation,intrinsics:k,size:[w,h]})=>{
  const axis=new T.Vector3(...rotation), angle=axis.length();
  const r=new T.Matrix4().makeRotationAxis(angle?axis.divideScalar(angle):new T.Vector3(1,0,0),angle).transpose();
  const toThree=new T.Matrix4().makeScale(1,-1,-1);
  camera.position.set(...eye);camera.quaternion.setFromRotationMatrix(r.multiply(toThree));
  const n=camera.near,f=camera.far;
  camera.projectionMatrix.set(2*k[0][0]/w,-2*k[0][1]/w,1-2*k[0][2]/w,0,
   0,2*k[1][1]/h,2*k[1][2]/h-1,0,0,0,-(f+n)/(f-n),-2*f*n/(f-n),0,0,-1,0);
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
  orbit.enabled=false;mode='photo';renderer.render(scene,camera);
 };
 // Render the house layers as a binary mask using the exact frozen camera.
 // Site geometry, sky, reflections and editor helpers are not house pixels.
 window.qaListingMask=()=>{
  const model=scene.children.find(o=>o.visible&&o.userData.bakedSnapshot);
  if(!baked.enabled||!model)return null;
  const maskScene=new T.Scene();maskScene.background=new T.Color(0x000000);
  const material=new T.MeshBasicMaterial({color:0xffffff,side:T.DoubleSide,toneMapped:false});
  model.updateMatrixWorld(true);
  for(const layer of model.children){
   if(!layer.visible||!['ground','upper','roof'].includes(layer.userData.bakedLayer))continue;
   layer.traverseVisible(m=>{
    if(!m.isMesh||m.isReflector)return;
    const copy=new T.Mesh(m.geometry,material);copy.matrixAutoUpdate=false;copy.matrix.copy(m.matrixWorld);maskScene.add(copy);
   });
  }
  try{renderer.render(maskScene,camera);return renderer.domElement.toDataURL('image/png');}
  finally{material.dispose();renderer.render(scene,camera);}
 };
 window.qaScene=scene;
 window.qaPhotoFinishes=photoApplications;
 window.qaShopView=()=>{const a=built.appliances.find(a=>a.kind==='range');if(!a)return;setFloor('ground');window.qaExteriorView([a.x+2.3,5,a.z+4.3],[a.x,2.0,a.z],56);};
 window.qaFloorPoints=()=>{
  const rect=canvas.getBoundingClientRect(),hits=new Map();camera.updateMatrixWorld();
  for(let j=.25;j<.83;j+=.035)for(let i=.2;i<.84;i+=.035){
   const x=rect.left+rect.width*i,y=rect.top+rect.height*j;
   if(document.elementFromPoint(x,y)!==canvas)continue;
   const r=surfaceModel.pick(eventRay({clientX:x,clientY:y}))?.row.room;
   if(availableFloor(r)&&!hits.has(roomKey(r)))hits.set(roomKey(r),[roomKey(r),x,y]);
  }
  return [...hits.values()];
 };
 window.qaFloorFinishCheck=()=>{
  const active=built.patches.children.filter(m=>m.userData.designFinish&&m.visible);
  const specs=Object.entries(design.scoped).filter(([k,s])=>k.startsWith('floors/')&&s.shopId);
  return specs.length>0&&specs.every(([k,s])=>{
   const m=active.find(m=>`floors/${m.userData.roomScope}`===k), repeat=floorRepeat(shopProduct(s.shopId),s.pattern);
   if(!m?.material.map)return false;
   const {position:p,uv}=m.geometry.attributes,img=m.material.map.image,ctx=img.getContext('2d');
   for(let i=0;i<p.count;i++)if(Math.abs(uv.getX(i)*repeat.w-p.getX(i)*12)>.001||Math.abs(uv.getY(i)*repeat.l-p.getZ(i)*12)>.001)return false;
   const pixels=ctx.getImageData(0,0,img.width,img.height).data;
   for(let i=3;i<pixels.length;i+=4)if(!pixels[i])return false;
   return true;
  });
 };
 window.qaFloorRoomView=()=>{setFloor('ground');window.qaExteriorView([9,5.5,-16],[18,1.4,-9],65);};
 window.qaShop=()=>{
  root.updateMatrixWorld(true);
  const o=design.objects.find(o=>o.shopId&&o.type==='appliance'), a=built.appliances.find(a=>a.id===o?.replaces), run=a&&built.cabinets.get(`${a.level}:${a.m.userData.appliance.run.id}`);
  const gap=role=>{if(!run)return null;const boxes=run.parts.filter(p=>p.role===role&&p.m.visible).map(p=>new T.Box3().setFromObject(p.m,true));const left=boxes.filter(b=>b.max.x<=a.x),right=boxes.filter(b=>b.min.x>=a.x);return Math.round((Math.min(...right.map(b=>b.min.x))-Math.max(...left.map(b=>b.max.x)))*12000)/1000;};
  const m=surfaces('floors').find(m=>m.userData.designFinish?.productUrl===shopLines(design,rooms).find(l=>l.rooms)?.product.url);
  let width=null;if(m){const uv=m.geometry.attributes.uv,pos=m.geometry.attributes.position;for(let i=1;i<pos.count;i++){const dx=pos.getX(i)-pos.getX(0),du=uv.getX(i)-uv.getX(0);if(Math.abs(du)>.001){width=12*dx/du/4;break;}}}
  return {range:o?new T.Box3().setFromObject(nodes.get(o.id),true).getSize(new T.Vector3()).multiplyScalar(12).toArray():null,openingIn:gap('body'),counterOpeningIn:gap('top'),floors:shopLines(design,rooms).filter(l=>l.rooms),kitchenArea:rooms.filter(r=>r.name.toLowerCase()==='kitchen').reduce((s,r)=>s+polygonArea(r.poly),0),plankWidth:width};
 };
 window.qaWalkPose=()=>[yaw,pitch,...feet.toArray()];
 window.qaWalkClickPoint=()=>{const r=canvas.getBoundingClientRect();for(let j=.59;j<.87;j+=.04)for(const i of [.55,.45,.6,.4,.5]){const x=r.x+i*r.width,y=r.y+j*r.height,p=walkDestination(walkHit({clientX:x,clientY:y}));if(p&&p.distanceTo(feet)>1.3&&p.distanceTo(feet)<11)return [x,y,...p.toArray()];}return null;};
 window.qaClear=(dir)=>{const a=yaw+{w:0,a:Math.PI/2,s:Math.PI,d:-Math.PI/2}[dir];return walkWorld.clear(feet.x,feet.z,feet.y,a);};window.qaWalk=(p=null,delta=null)=>{const v=p?new T.Vector3(...p):feet.clone();if(delta)walkWorld.advance(v,...delta);return v.toArray();};
 window.qaTourPlan=()=>{
  root.updateMatrixWorld(true);
  const boxes=levels.map((l,i)=>[...walkColliders[i],...design.objects.filter(o=>o.level===i&&!surfaceModel.prunes(nodes.get(o.id))).map(o=>new T.Box3().setFromObject(nodes.get(o.id),true))]);
  return planTour(rooms,P.floors.map((f,i)=>({outline:f.outline,y:floorY(i)})),(i,x,y,z)=>boxes[i].some(b=>b.min.y<y+.25&&b.max.y>y-1&&x>b.min.x-.25&&x<b.max.x+.25&&z>b.min.z-.25&&z<b.max.z+.25));
 };
 window.qaTourFrames=({chapter,start,count,total})=>{
  mode='tour-capture';orbit.enabled=false;guides.visible=false;roof.visible=false;
  levels.forEach((l,i)=>{l.visible=i===chapter.level;});
  built.patches.children.forEach(m=>m.visible=m.userData.designLevel===chapter.level);
  for(const o of design.objects)nodes.get(o.id).visible=o.level===chapter.level;
  renderer.setPixelRatio(1);renderer.setSize(1280,720,false);camera.aspect=1280/720;camera.fov=60;camera.updateProjectionMatrix();
  renderer.shadowMap.autoUpdate=false; renderer.shadowMap.needsUpdate=true;
  return Array.from({length:count},(_,i)=>{
   const [eye,target]=tourCamera(chapter.path,(start+i)/(total-1));
   camera.position.set(...eye);camera.lookAt(...target);renderer.render(scene,camera);
   return canvas.toDataURL('image/jpeg',.84).split(',')[1];
  });
 };
 window.qaEditView=(eye,target)=>{orbitMode();focusView(eye,target);};
 window.qaProject=(x,y,z)=>{camera.updateMatrixWorld();const p=new T.Vector3(x,y,z).project(camera),b=canvas.getBoundingClientRect();return [b.x+(p.x+1)*b.width/2,b.y+(1-p.y)*b.height/2];};
 window.qaCamera=()=>[...camera.position.toArray(),...orbit.target.toArray(),floor];
 window.qaDesign=()=>structuredClone(design);
 window.qaPointTargets=direct.selectedSubjects;
 window.qaLiftBox=id=>{const b=direct.box(id);return b&&[...b.min.toArray(),...b.max.toArray()];};
 window.qaHit=(x,y)=>{camera.updateMatrixWorld();const hit=eventRay({clientX:x,clientY:y}).intersectObject(root,true).find(h=>isVisible(h.object));return hit&&{name:hit.object.name,point:hit.point.toArray(),normal:hit.face.normal.clone().transformDirection(hit.object.matrixWorld).toArray()};};
 window.qaCabinetModules=()=>sourceModules.filter(m=>m.parts.some(p=>p.role==='body'&&p.m.visible)).map(m=>{
  const body=m.parts.find(p=>p.role==='body'),b=new T.Box3().setFromObject(body.m,true), front=b.getCenter(new T.Vector3());front[body.axis]=body.axis==='z'?b.max.z:b.min.x;
  const top=m.parts.find(p=>p.role==='top'&&p.m.visible);
  return {id:m.id,run:m.run,front:front.toArray(),top:top?new T.Box3().setFromObject(top.m,true).getSize(new T.Vector3())[body.axis==='z'?'x':'z']*12:0};
 });
 window.qaCounterPieces=()=>direct.editableRows().flatMap(r=>r.parts.filter(m=>m.userData.surface==='counters'&&/counter|worktop/i.test(m.name)).map(m=>{const b=new T.Box3().setFromObject(m,true),v=b.getCenter(new T.Vector3());v.y=b.max.y;return {name:m.name,point:v.toArray(),color:m.material.color?.getHexString()};}));
 window.qaEstimate=estimateData;
 window.qaCabinets=()=>[...built.cabinets.values()].filter(r=>r.parts.some(({m})=>m.visible)).map(r=>({id:r.id,parts:r.parts.map(({m,axis,role})=>{m.geometry.computeBoundingBox();const v=m.geometry.boundingBox.getSize(new T.Vector3()).multiply(m.scale);return {name:m.name,role,depth:v[axis]*12};})}));
 window.qaAppliances=()=>built.appliances.map(({m,...a})=>({...a,visible:m.visible}));
 window.qaOrthographic=([x,z,X,Z],w,h)=>{
  const cx=(x+X)/2,cz=(z+Z)/2;
  const top=new T.OrthographicCamera(-(X-x)/2,(X-x)/2,(Z-z)/2,-(Z-z)/2,.1,200);
  top.position.set(cx,60,cz);top.up.set(0,0,-1);top.lookAt(cx,0,cz);
  const oldSize=renderer.getSize(new T.Vector2()),ratio=renderer.getPixelRatio();
  const nodes=[...root.children],was=nodes.map(n=>n.visible),stair=levels[0].getObjectByName('Two-flight stair');
  const target=renderer.getRenderTarget(),wasStair=stair.visible;
  renderer.setPixelRatio(1);renderer.setSize(w,h,false);
  try{return levels.map(level=>{
   nodes.forEach(n=>n.visible=n===level||n===levels[0]);
   const groundChildren=levels[0].children,shown=groundChildren.map(n=>n.visible);
   const steps=stair.children,stepVisibility=steps.map(n=>n.visible);
   try{
    if(level!==levels[0])groundChildren.forEach(n=>n.visible=n===stair);
    else {
     // Ground DXF shows only the first six cells, ending at the UP arrow.
     // This is a plan-view cut, not a change to the built stair.
     steps.forEach((n,i)=>n.visible=i<plan.stair.ground.length-1);
    }
    renderer.render(scene,top);
    return renderer.domElement.toDataURL();
   }finally{groundChildren.forEach((n,i)=>n.visible=shown[i]);steps.forEach((n,i)=>n.visible=stepVisibility[i]);}
  });}finally{nodes.forEach((n,i)=>n.visible=was[i]);stair.visible=wasStair;renderer.setRenderTarget(target);renderer.setPixelRatio(ratio);renderer.setSize(oldSize.x,oldSize.y,false);}
 };
 window.qaFloor=f=>{floor=f;visibility();};
 window.qaTop=(f,cx,cz,h)=>{floor=f;visibility();roof.visible=false;levels[0].visible=f!=='upper';camera.fov=40;camera.updateProjectionMatrix();camera.position.set(cx,h,cz+.01);camera.up.set(0,0,-1);camera.lookAt(cx,0,cz);orbit.enabled=false;mode='photo';renderer.render(scene,camera);};
}
function planBloom(){
 const node=bloom.piece(),b=design.bloom?.box;if(!node||!b)return [];
 const base=node.getObjectByName('Black steel base');if(!base)return [];
 const level=levels.reduce((best,_,i)=>b.o[1]>=floorY(i)-.35?i:best,0);
 return [{id:BLOOM_ID,name:'Bloom',level,node:base}];
}
function currentPlan(){
 return planGeometry(levels,floorY,{review(w){if(!G&&w.modelPartition==="Partition 569"&&w.id){w.correction=[w.id];w.opens=["room:0:r0_7"]; }},edited:surfaceModel.displayRows(),placed:[...design.objects.flatMap(o=>{const node=nodes.get(o.id);return Number.isInteger(o.level)&&node?[{id:`object:${o.id}`,name:o.label,level:o.level,node}]:[];}),...planBloom()]});
}
function commitCorrection(next,label){
 const previous=design,before=history.json().cursor,selection=direct.selection();
 if(loadBusy||baked.enabled)throw Error('Switch back to the editable model first.');
 try{design=next;redraw();if(!history.record(label,saveDesign))throw Error('The edit could not be saved. Try again.');}
 catch(err){design=previous;direct.select(selection,false);redraw();throw err;}
 const token=history.token();return {saved:true,message:label,undo:()=>undoAce(before,token)};
}
function commitPlanEdit(op,label){
 return commitCorrection({...design,surfaceOps:cleanOps([...design.surfaceOps,...[op].flat().map(o=>({...o,id:uuid()}))])},label);
}
function localRestorePosition(text){
 const intent=originalPositionIntent(text);if(!intent)return null;
 const subjects=direct.selectedSubjects();
 if(!intent.named&&(!subjects.length||subjects.length!==1||subjects[0].face))return {message:'Select the whole kitchen island to restore its position.'};
 try{
  const next=stageOriginalPosition(design,intent.named?ORIGINAL_ISLAND:subjects[0].id);
  if(next.directEdits.length===design.directEdits.length)return {saved:true,message:'The kitchen island is already in its original position.'};
  return commitCorrection(next,'Restored the kitchen island to its original position');
 }catch(err){return {message:err.message};}
}
function localRoomCorrection(text){
 const intent=roomCorrectionIntent(text),s=direct.subject();
 if(!intent||!s||loadBusy||baked.enabled)return null;
 const selected=s.subjects.map(t=>rooms.find(r=>t.id===`floor:${roomKey(r)}`));
 if(selected.some(r=>!r)||!selected.length||new Set(selected.map(r=>r.level)).size!==1)return null;
 if(['wall','door'].includes(intent.kind))return null;
 try{
  const {ops,label}=planRoomCorrection(intent,{area:{rooms:selected,strokes:[]},rooms:selected,walls:currentPlan()[selected[0].level].walls,reviewed:reviewedRoomCorrections,nameOf:roomName,isDeleted:id=>design.surfaceOps.some(o=>o.target===id&&o.kind==='delete')});
  return commitPlanEdit(ops,label);
 }catch(err){return {message:err.message,saved:false};}
}
planUI=wirePlan({$,nameOf:roomName,reviewed:reviewedRoomCorrections,outlines:P.floors.map(f=>f.outline),rooms,geometry:currentPlan,ops:()=>design.surfaceOps,openTab:tab,canEdit:()=>!loadBusy&&!baked.enabled,
 prepareOwner:prepareOwnerAce,makeRequest:planOwnerContext,
 showWork(level,area){
  const group=new T.Group(), material=new T.MeshBasicMaterial({color:0x317961,transparent:true,opacity:.48,depthWrite:false,depthTest:false,side:T.DoubleSide});
  const add=g=>{const mesh=new T.Mesh(g,material);mesh.rotation.x=-Math.PI/2;mesh.position.y=floorY(level)+.06;mesh.renderOrder=99;group.add(mesh);return mesh;};
  for(const {poly} of area.rooms)add(new T.ShapeGeometry(new T.Shape(poly.map(([x,z])=>new T.Vector2(x,-z)))));
  for(const {points,radius} of area.strokes)for(let i=0;i<points.length;i+=Math.max(1,Math.ceil(points.length/36))){const [x,z]=points[i];const m=add(new T.CircleGeometry(radius,24));m.position.x=x;m.position.z=z;}
  scene.add(group);planWorkCount++;$('viewport').dataset.planWorkArea='true';
  return ()=>{group.removeFromParent();group.children.forEach(m=>m.geometry.dispose());material.dispose();if(!--planWorkCount)delete $('viewport').dataset.planWorkArea;};
 },
 feedbackKey:`${key}:area-feedback-v1`,
 placedBounds(level){return [...design.objects.filter(o=>o.level===level).map(o=>nodes.get(o.id)),...Array.from(surfaceModel.displayRows()).filter(r=>r.level===level&&!r.room).map(r=>r.display)].filter(Boolean).map(m=>{const b=new T.Box3().setFromObject(m,true);return [b.min.x,b.min.z,b.max.x,b.max.z];});},
 showConcept(concept){
  const group=new T.Group();group.name='Area concept preview';
  for(const {bounds:[x,z,X,Z],h,lift,color,kind} of concept.pieces){const m=new T.Mesh(new T.BoxGeometry(X-x,h,Z-z),new T.MeshStandardMaterial({color,transparent:true,opacity:.66,depthWrite:false}));m.position.set((x+X)/2,floorY(concept.level)+lift+h/2,(z+Z)/2);m.name=kind;group.add(m);}
  scene.add(group);return ()=>{group.removeFromParent();group.children.forEach(m=>{m.geometry.dispose();m.material.dispose();});};
 },
 commitConcept(concept){
  if(loadBusy||baked.enabled)throw Error('Switch back to the editable model first.');
  const before=history.json().cursor,prior=design.surfaceOps;
  const placed=concept.pieces.map(p=>{const [x,z,X,Z]=p.bounds,id=uuid();return {id,target:`added:${id}`,kind:'add',shape:p.kind==='partition'?'wall':'built-in',at:[(x+X)/2,floorY(concept.level)+p.lift,(z+Z)/2],size:[(X-x)*12,(Z-z)*12,p.h*12],yaw:0,level:concept.level,conceptPiece:p.kind,color:p.color};});
  const label=`Kept ${concept.title}`;
  try{design.surfaceOps=cleanOps([...prior,...placed]);redraw();if(!history.record(label,saveDesign))throw Error('This browser couldn’t save the concept. Nothing changed.');}
  catch(err){design.surfaceOps=prior;redraw();throw err;}
  const token=history.token();return {message:label,undo:()=>undoAce(before,token)};
 },
 removeBloom(){
  if(!design.bloom||loadBusy||baked.enabled)return false;
  if(direct.bloomSelected())direct.select(null,false);
  design.bloom=null;bloom.restore(null);redraw();const saved=persist('Deleted Bloom');showBloomUndo('Deleted Bloom',saved);return true;
 },commit:commitPlanEdit,restorePosition:text=>{const intent=originalPositionIntent(text);if(!intent)return null;try{const next=stageOriginalPosition(design,ORIGINAL_ISLAND);if(next.directEdits.length===design.directEdits.length)return {saved:true,message:'The kitchen island is already in its original position.'};return commitCorrection(next,'Restored the kitchen island to its original position');}catch(err){return {message:err.message};}}});

let initialSave;try{initialSave=localStorage.getItem(key);}catch{}
if(sync){$('startup').textContent='Opening your latest studio design…';initialSave=await sync.start(initialSave);}
if(!initialSave){design.bloom=legacyBloom();bloom.restore(design.bloom);}
scopes();redraw();materialForm();objectForm();queueView();history.start();
if(initialSave&&!await restore(initialSave,{migrateBloom:true}))sync?.failedLoad();
renderEstimate();frame(performance.now());$('startup').hidden=true;document.body.dataset.ready='true';

}}
