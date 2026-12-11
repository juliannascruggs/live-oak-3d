import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {plan,FF2 as FF2m,GRADE,ROOF as ROOFm,palette,finishDefaults,swatch,productImage,applyFinish,group,createHouse,walkObstacles,renderObject,release,surfaces,worldY,tag} from './model.js';

import {frameLandmarks} from './opening-layout.js';

const $=id=>document.getElementById(id), status=text=>$('status').textContent=text;
const snap=x=>Math.round(x*12)/12;
const fit=n=>Math.round(n*12);
const scene=new T.Scene();scene.background=new T.Color('#e9eee6');scene.fog=new T.Fog('#e9eee6',115,260);
const root=group(scene,'900 W Live Oak');root.userData={sourceUnits:'feet'};
// ?gen=1 builds the house from app/data/*.json (pipeline output) instead of the hand-made model.js.
const gen=new URLSearchParams(location.search).get('gen')==='1';
let G=null;
if(gen){try{
 const [{buildHouse},...parts]=await Promise.all([import('./data/build.js'),...['house','facades','site'].map(n=>fetch(`./data/${n}.json`).then(r=>{if(!r.ok)throw Error(n);return r.json();}))]);
 const data={house:parts[0],facades:parts[1],site:parts[2]},built=buildHouse(T,data);root.add(built);built.updateMatrixWorld(true);
 const fl=data.house.floors,top=fl.at(-1),bb=p=>{const x=p.map(a=>a[0]),y=p.map(a=>a[1]);return [Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];};
 const b0=bb(fl[0].outline),b1=bb((fl[1]||fl[0]).outline);
 for(const f of fl){const g=built.getObjectByName('floor'+f.level);g.traverse(o=>{if(!o.isMesh)return;const k=o.userData.kind;if(k==='floor')tag(o,'floors');else if(k==='wall')tag(o,f.walls.find(w=>w.id===o.userData.wall)?.exterior?'exterior':'interior');});}
 G={levels:fl.map(f=>built.getObjectByName('floor'+f.level)),roof:built.getObjectByName('roof'),FF2:(fl[1]||fl[0]).z,ROOF:top.z+top.ceiling+.5,
  plan:{floors:fl.map(f=>({outline:f.outline.map(([x,y])=>[x,-y])})),frontSpan:[[b0[0],-b0[1]],[b0[2],-b0[1]]]},
  start:[[(b0[0]+b0[2])/2,-(b0[1]+b0[3])/2],[(b1[0]+b1[2])/2,-(b1[1]+b1[3])/2]],
  obstacles:l=>{const out=[];l.traverse(o=>{if(o.isMesh&&['wall','fixture'].includes(o.userData.kind))out.push(new T.Box3().setFromObject(o));});return out;}};
}catch(e){console.error('Generated model failed to load',e);document.title='Generated model unavailable';}}
const FF2=G?G.FF2:FF2m,ROOF=G?G.ROOF:ROOFm,P=G?G.plan:plan;
const {levels,roof}=G||createHouse(root);
const placed=group(root,'Design objects');const guides=group(scene,'Measurement guides');
const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.75));renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.19;
const canvas=renderer.domElement;canvas.tabIndex=0;canvas.setAttribute('aria-label','3D model. Drag to look around.');$('viewport').append(canvas);
const hemi=new T.HemisphereLight('#f8fcff','#8b806e',2.2);scene.add(hemi);
const sun=new T.DirectionalLight('#fff0d8',2.65);sun.position.set(-33,72,49);sun.target.position.set(29,0,-9);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-65,right:65,top:65,bottom:-65,near:1,far:175});sun.shadow.normalBias=.05;sun.shadow.bias=-.0001;scene.add(sun,sun.target);
const camera=new T.PerspectiveCamera(42,1,.08,350), orbit=new OrbitControls(camera,canvas);orbit.enableDamping=true;orbit.minDistance=3;orbit.maxDistance=200;orbit.maxPolarAngle=Math.PI*.49;orbit.target.set(29,7,-8);camera.position.set(-27,53,72);orbit.update();
const obstacles=l=>G?G.obstacles(l):walkObstacles(l);const groundColliders=obstacles(levels[0]),upperColliders=obstacles(levels[1]||levels[0]);
const library={cabinet:['Cabinet',30,24,36,'#a8977d'],island:['Island',72,36,36,'#a8977d'],appliance:['Oven 30in',30,25,33,'#454a48'],furniture:['Furniture block',72,32,30,'#b58160'],deck:['Roof deck',216,144,4,'#ac804f'],extstairs:['Exterior stair',42,390,300,'#444a44'],outdoor:['Outdoor kitchen',72,27,38,'#6d7264'],tub:['Hot tub',96,96,36,'#685449'],tree:['Tree',120,120,94,'#688457'],plant:['Plant',24,24,18,'#688457'],fence:['Fence run',144,4,55,'#8e7657'],liveoak:['Existing live oak',286,265,218,'#688457']};
const uuid=()=>globalThis.crypto?.randomUUID?.()??`item-${Date.now()}-${Math.random().toString(36).slice(2)}`;
function definition(type,x,z,level){const [label,w,d,h,color]=library[type];return {id:uuid(),type,label,w,d,h,color,x:snap(x),z:snap(z),level,turn:0};}
let design={version:1,finishes:structuredClone(finishDefaults),objects:[]};
let mode='orbit',floor='both',active='materials',measuring=false,front=false,selected=null,points=[], yaw=0,pitch=0,walkLevel=0;
let nodes=new Map(),activeTextures=new Map(),surfaceSources=new Map(),highlight=null;
const ray=new T.Raycaster(), v2=new T.Vector2(), joy=new T.Vector2(), keys=new Set();
const deck=()=>design.objects.find(o=>o.type==='deck'), deckY=()=>ROOF+(deck()?.lift??12)/12;
function redraw(){
 if(highlight){highlight.geometry.dispose();scene.remove(highlight);highlight=null;}
 for(const n of nodes.values()){release(n);n.removeFromParent();}nodes.clear();
 for(const o of design.objects){const n=renderObject(placed,o,deckY());nodes.set(o.id,n);position(o);}
 for(const [g,s] of Object.entries(design.finishes))refreshFinish(g,s);
 visibility();list();deckForm();
}
function refreshFinish(g,s){if(G&&!surfaceSources.has(g)&&s.key===finishDefaults[g]?.key&&!activeTextures.has(g))return;const prev=activeTextures.get(g), source=surfaceSources.get(g);const mat=applyFinish(g, s.key==='custom'&&!source?finishDefaults[g]:s,source);activeTextures.set(g,mat);if(prev){prev.map.dispose();prev.dispose();}}
function position(o){const n=nodes.get(o.id);n.position.set(o.x,worldY(o,deckY()),o.z);n.rotation.y=o.turn*Math.PI/2;}
function visible(o){return o.type==='deck'||o.level==='roof'?floor==='both':o.level===1?floor!=='ground':true;}
function visibility(){levels[1].visible=floor!=='ground';roof.visible=floor==='both';for(const o of design.objects)nodes.get(o.id).visible=visible(o);if(selected&&!visible(design.objects.find(o=>o.id===selected)))selected=null;for(const id of ['ground','both','cut'])$(id).setAttribute('aria-pressed',String(id===floor));}
function setFloor(f){floor=f;visibility();list();if(mode==='walk'&&f==='ground'&&walkLevel===1)walk(0);}
function list(){
 const select=$('object-list');select.replaceChildren(new Option('Select an object…',''));
 for(const o of design.objects)select.add(new Option(o.label+(visible(o)?'':' (hidden)'),o.id));
 select.value=selected||'';
 for(const id of ['rotate','delete'])$(id).disabled=!selected;
 $('selection-hint').textContent=selected?'Drag on the model to move · snaps every inch':'Select an object to edit.';
 if(highlight){highlight.geometry.dispose();scene.remove(highlight);highlight=null;}
 if(selected){highlight=new T.BoxHelper(nodes.get(selected),0xb86a36);highlight.material.depthTest=false;highlight.renderOrder=20;scene.add(highlight);}
}
function focusView(eye,target){orbit.target.set(...target);camera.position.set(...eye);orbit.update();}
function clearPoints(){points=[];for(const o of [...guides.children]){o.geometry.dispose();o.material.dispose();o.removeFromParent();}$('measure-result').value='Pick the first point';}
function showFront(on){front=on;$('corners').replaceChildren();if(on){['west','east'].forEach((end,i)=>{const b=document.createElement('button');b.className='corner';b.textContent=String(i+1);b.setAttribute('aria-label',`Front wall ${end} corner`);b.onclick=()=>measureAt(cornerPoint(i));$('corners').append(b);});}}
const cornerPoint=i=>new T.Vector3(P.frontSpan[i][0],.045,P.frontSpan[i][1]);
function measureAt(point){if(points.length===2)clearPoints();points.push(point.clone());const m=new T.Mesh(new T.SphereGeometry(.18,12,8),new T.MeshBasicMaterial({color:'#ad5b26',depthTest:false}));m.position.copy(point);m.renderOrder=50;guides.add(m);
 if(points.length===1){$('measure-result').value='Pick the second point';return;}
 guides.add(new T.Line(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:'#ad5b26',depthTest:false})));const n=fit(points[0].distanceTo(points[1]));$('measure-result').value=`${Math.floor(n/12)}′ ${n%12}″`;
}
function tab(id){active=id;if(id!=='measure-panel'){measuring=false;showFront(false);clearPoints();}
 for(const p of document.querySelectorAll('.panel'))p.hidden=p.id!==id;
 for(const b of document.querySelectorAll('nav [data-tab]'))b.setAttribute('aria-pressed',String(b.dataset.tab===id));
 $('measure').setAttribute('aria-pressed',String(measuring));
}
function orbitMode(reset=false){mode='orbit';orbit.enabled=true;keys.clear();joy.set(0,0);$('joystick').hidden=true;$('orbit').setAttribute('aria-pressed','true');$('walk').setAttribute('aria-pressed','false');$('view-hint').textContent='Drag to orbit · Scroll or pinch to zoom';if(reset)focusView([-27,53,72],[29,7,-8]);}
function walk(level=0){mode='walk';walkLevel=level;orbit.enabled=false;showFront(false);if(level===1) setFloor('cut');camera.position.set(...(G?(level?[G.start[1][0],FF2+5.5,G.start[1][1]]:[G.start[0][0],5.5,G.start[0][1]]):(level?[54,FF2+5.5,-9]:[7.2,5.5,-13])));yaw=level?-Math.PI/2:-1.75;pitch=-.05;look();$('joystick').hidden=false;$('orbit').setAttribute('aria-pressed','false');$('walk').setAttribute('aria-pressed','true');$('view-hint').textContent='Drag to look · WASD, arrows or joystick to move';canvas.focus({preventScroll:true});}
function look(){camera.rotation.set(pitch,yaw,0,'YXZ');}
function doWalk(dt){let x=joy.x+Number(keys.has('d')||keys.has('arrowright'))-Number(keys.has('a')||keys.has('arrowleft'));let z=joy.y+Number(keys.has('s')||keys.has('arrowdown'))-Number(keys.has('w')||keys.has('arrowup'));const norm=Math.max(1,Math.hypot(x,z)),speed=5*dt/norm;
 const pos=camera.position,dx=(Math.cos(yaw)*x+Math.sin(yaw)*z)*speed,dz=(Math.cos(yaw)*z-Math.sin(yaw)*x)*speed;
 const bounds=walkLevel?upperColliders:groundColliders;
 function free(x,z){return x>-24&&x<103&&z>-33&&z<13&&(!walkLevel||inPoly(x,z,(P.floors[1]||P.floors[0]).outline))&&!bounds.some(b=>x>b.min.x-.27&&x<b.max.x+.27&&z>b.min.z-.27&&z<b.max.z+.27);}
 if(free(pos.x+dx,pos.z))pos.x+=dx;if(free(pos.x,pos.z+dz))pos.z+=dz;
}
function inPoly(x,z,poly){let yes=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const [a,b]=poly[i],[c,d]=poly[j];if((b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a)yes=!yes;}return yes;}
function selectObject(id){selected=id||null;if(selected){const o=design.objects.find(o=>o.id===selected);if(!visible(o))setFloor(o.level===1?'cut':'both');}list();}
function eventRay(e){const r=canvas.getBoundingClientRect();v2.set((e.clientX-r.x)/r.width*2-1,1-(e.clientY-r.y)/r.height*2);ray.setFromCamera(v2,camera);return ray;}
function isVisible(o){for(let n=o;n;n=n.parent)if(!n.visible)return false;return true;}
function hitObject(e){const hit=eventRay(e).intersectObject(root,true).find(h=>isVisible(h.object)&&!h.object.material?.transparent);if(!hit)return null;let n=hit.object;while(n&&!n.userData.objectId)n=n.parent;return design.objects.find(o=>o.id===n?.userData.objectId);}

function planeAt(e,y){return eventRay(e).ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-y),new T.Vector3());}
let pointer;
canvas.addEventListener('pointerdown',e=>{
 if(pointer||e.button!==0)return;
 if(mode==='walk'||measuring){pointer={id:e.pointerId,x:e.clientX,y:e.clientY,ox:e.clientX,oy:e.clientY};if(mode==='walk')canvas.setPointerCapture(e.pointerId);return;}
 const o=hitObject(e);if(!o)return;
 const at=planeAt(e,worldY(o,deckY()));if(!at)return;
 e.stopImmediatePropagation();selectObject(o.id);orbit.enabled=false;canvas.setPointerCapture(e.pointerId);pointer={id:e.pointerId,o,dx:o.x-at.x,dz:o.z-at.z,x:e.clientX,y:e.clientY,ox:e.clientX,oy:e.clientY};
},true);
canvas.addEventListener('pointermove',e=>{
 const p=pointer;if(p?.id!==e.pointerId)return;
 if(p.o){const point=planeAt(e,worldY(p.o,deckY()));if(point){const x=snap(T.MathUtils.clamp(point.x+p.dx,-45,123)),z=snap(T.MathUtils.clamp(point.z+p.dz,-57,35));const dx=x-p.o.x,dz=z-p.o.z;p.o.x=x;p.o.z=z;position(p.o);if(p.o.type==='deck')for(const o of design.objects.filter(o=>o.level==='roof'&&o!==p.o)){o.x=snap(o.x+dx);o.z=snap(o.z+dz);position(o);}highlight?.update();}}
 else if(mode==='walk'&&!measuring){yaw-=(e.clientX-p.x)*.005;pitch=T.MathUtils.clamp(pitch-(e.clientY-p.y)*.005,-1.3,1.3);look();}
 p.x=e.clientX;p.y=e.clientY;
});
function endPointer(e){const p=pointer;if(p?.id!==e.pointerId)return;pointer=null;if(p.o){orbit.enabled=mode==='orbit';return;}
 if(measuring&&e.type==='pointerup'&&Math.hypot(e.clientX-p.ox,e.clientY-p.oy)<8){const hit=eventRay(e).intersectObject(root,true).find(h=>isVisible(h.object));if(hit)measureAt(hit.point);else status('Tap a visible surface in the model.');}}
canvas.addEventListener('pointerup',endPointer);canvas.addEventListener('pointercancel',endPointer);
const pad=$('joystick');let joyID=null;
function joystick(e){if(joyID!==e.pointerId)return;const b=pad.getBoundingClientRect();joy.set((e.clientX-b.x-b.width/2)/34,(e.clientY-b.y-b.height/2)/34).clampLength(0,1);pad.firstChild.style.transform=`translate(${joy.x*33}px,${joy.y*33}px)`;}
pad.onpointerdown=e=>{joyID=e.pointerId;pad.setPointerCapture(e.pointerId);joystick(e);};pad.onpointermove=joystick;pad.onpointerup=pad.onpointercancel=e=>{if(e.pointerId===joyID){joyID=null;joy.set(0,0);pad.firstChild.style.transform='';}};
const movement=['w','a','s','d','arrowup','arrowleft','arrowdown','arrowright'];
window.addEventListener('keydown',e=>{if(mode==='walk'&&movement.includes(e.key.toLowerCase())&&!['INPUT','SELECT','TEXTAREA','BUTTON'].includes(e.target.tagName)){e.preventDefault();keys.add(e.key.toLowerCase());}});window.addEventListener('keyup',e=>keys.delete(e.key.toLowerCase()));window.addEventListener('blur',()=>{keys.clear();joy.set(0,0);});
$('orbit').onclick=()=>{orbitMode(true);if(floor==='ground')setFloor('both');};$('walk').onclick=()=>walk(floor==='cut'?1:0);
$('reset').onclick=()=>{if(mode==='walk')walk(walkLevel);else if(front)showFrontView();else focusView([-27,53,72],[29,7,-8]);};
for(const id of ['ground','both','cut'])$(id).onclick=()=>{if(mode==='walk')walk(id==='cut'?1:0);setFloor(id);};
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>tab(b.dataset.tab);
$('measure').onclick=()=>{if(measuring){tab('materials');return;}measuring=true;tab('measure-panel');};
function showFrontView(){orbitMode();setFloor('ground');const dist=Math.max(70,99/camera.aspect);focusView([29.875,21,dist],[29.875,0,0]);showFront(true);}
$('front-view').onclick=showFrontView;$('clear-measure').onclick=clearPoints;
$('object-list').onchange=e=>selectObject(e.target.value);
$('rotate').onclick=()=>{const o=design.objects.find(o=>o.id===selected);if(!o)return;o.turn=(o.turn+1)%4;position(o);highlight?.update();status(`${o.label} rotated 90°.`);};
$('delete').onclick=()=>{const o=design.objects.find(o=>o.id===selected);if(!o)return;design.objects=design.objects.filter(a=>a!==o&&(o.type!=='deck'||a.level!=='roof'));selected=null;redraw();status(`${o.label} removed${o.type==='deck'?' with any furniture on it':''}.`);};

for(const [k,[name]] of Object.entries(palette)){ $('finish').add(new Option(name,k));if(k!=='custom')$('deck-finish').add(new Option(name,k)); }
function chooseFinish(key,spec){$('finish').value=key;$('tile-w').value=spec?.w??palette[key][1];$('tile-l').value=spec?.l??palette[key][2];$('image-field').hidden=key!=='custom';$('image-url').required=key==='custom';$('image-url').value=spec?.url??'';const source=key==='custom'?surfaceSources.get($('surface').value):swatch(key);$('swatch').style.backgroundImage=source?`url(${source.toDataURL()})`:'';}
function materialForm(){const s=design.finishes[$('surface').value];chooseFinish(s.key,s);}
$('surface').onchange=materialForm;$('finish').onchange=()=>chooseFinish($('finish').value);
$('material-form').onsubmit=async e=>{
 e.preventDefault();const g=$('surface').value,key=$('finish').value,spec={key,w:+$('tile-w').value,l:+$('tile-l').value};const button=e.submitter;button.disabled=true;
 try{let img;if(key==='custom'){spec.url=$('image-url').value.trim();status('Loading product image…');img=await productImage(spec.url);}if(img)surfaceSources.set(g,img);else surfaceSources.delete(g);design.finishes[g]=spec;refreshFinish(g,spec);materialForm();deckForm();status(`${palette[key][0]} applied · ${spec.w} × ${spec.l} in.`);}
 catch{status('Could not open that image. Try a direct image link that allows use on other websites.');}finally{button.disabled=false;}
};
function objectForm(){const [label,w,d,h,color]=library[$('object-type').value];$('object-w').value=w;$('object-d').value=d;$('object-h').value=h;$('object-color').value=color;$('object-label').placeholder=label;}
$('object-type').onchange=objectForm;
function add(o){design.objects.push(o);selected=o.id;floor=o.level===1?'cut':o.level==='roof'?'both':floor;redraw();status(`${o.label} added.`);}
$('object-form').onsubmit=e=>{e.preventDefault();const level=+$('object-level').value;const count=design.objects.filter(o=>o.level===level).length,o=definition($('object-type').value,(level?52:20)+count%5*1.4,level?-9:-15,level);Object.assign(o,{w:+$('object-w').value,d:+$('object-d').value,h:+$('object-h').value,color:$('object-color').value,label:$('object-label').value.trim()||o.label});add(o);$('object-label').value='';};
function deckForm(){const d=deck();$('deck-submit').textContent=d?'Update deck':'Add flat deck';$('deck-height').value=d?.lift??12;$('deck-rail').value=d?.rail??'glass';$('deck-finish').value=design.finishes.deck.key==='custom'?'':design.finishes.deck.key;}
$('deck-form').onsubmit=e=>{e.preventDefault();const d=deck()||definition('deck',16.3,-13.45,'roof');d.lift=+$('deck-height').value;d.rail=$('deck-rail').value;const key=$('deck-finish').value;if(key&&key!==design.finishes.deck.key){design.finishes.deck={key,w:palette[key][1],l:palette[key][2]};surfaceSources.delete('deck');}if(!deck())add(d);else{selected=d.id;redraw();status('Roof deck updated.');}orbitMode();setFloor('both');focusView([d.x+37,52,d.z+43],[d.x+6,19,d.z]);materialForm();};
for(const b of document.querySelectorAll('[data-add]'))b.onclick=()=>{
 const type=b.dataset.add,d=deck(),yard=['tree','plant','extstairs'].includes(type);if(!yard&&!d){status('Add a flat deck before placing this object.');return;}
 if(type==='extstairs'&&!d){status('Add the deck first so the stairs reach the right height.');return;}
 const n=design.objects.filter(o=>o.type===type).length;
 const o=definition(type,yard?(type==='extstairs'?d.x:-14+n*3):d.x+(type==='tub'?4:-5),yard?(type==='extstairs'?d.z+6:-6-n*2):d.z,yard?'yard':'roof');if(type==='extstairs')o.turn=2;add(o);
};
$('fence-form').onsubmit=e=>{e.preventDefault();const o=definition('fence',12,-29,'yard');o.w=Math.round(+$('fence-l').value*12);add(o);};

const key='live-oak-design-v1';
function validate(d){
 if(d?.version!==1||!Array.isArray(d.objects)||d.objects.length>250)throw Error('Not a supported design file.');
 const numeric=(v,lo,hi)=>typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi;
 const finishes=Object.fromEntries(Object.keys(finishDefaults).map(g=>{const s=d.finishes?.[g];if(!s||!Object.hasOwn(palette,s.key)||![s.w,s.l].every(n=>numeric(n,1,240))||(s.key==='custom'&&(typeof s.url!=='string'||s.url.length>4096||!/^https?:\/\//i.test(s.url))))throw Error('Invalid material settings.');return [g,{key:s.key,w:s.w,l:s.l,...(s.key==='custom'?{url:s.url}:{})}];}));
 const ids=new Set();const objects=d.objects.map(o=>{
  if(!o||!Object.hasOwn(library,o.type)||!['yard','roof',0,1].includes(o.level)||typeof o.id!=='string'||o.id.length>100||ids.has(o.id)||typeof o.label!=='string'||o.label.length>60||!/^#[0-9a-f]{6}$/i.test(o.color)||!numeric(o.x,-200,200)||!numeric(o.z,-200,200)||![o.w,o.d,o.h].every(n=>numeric(n,1,1560))||![0,1,2,3].includes(o.turn))throw Error('Invalid object settings.');ids.add(o.id);
  if(o.type==='deck'&&(o.level!=='roof'||!numeric(o.lift,4,60)||!['glass','steel','cable'].includes(o.rail)||o.w<36||o.d<36))throw Error('Invalid roof deck.');
  const fields=['id','type','label','level','w','d','h','color','x','z','turn',...(o.type==='deck'?['rail','lift']:[])];return Object.fromEntries(fields.map(k=>[k,o[k]]));
 });
 if(objects.filter(o=>o.type==='deck').length>1||(!objects.some(o=>o.type==='deck')&&objects.some(o=>o.level==='roof')))throw Error('Roof objects need one deck.');return {version:1,finishes,objects};
}
function download(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),60000);}
let loadBusy=false;
async function restore(raw){if(loadBusy)return;loadBusy=true;try{const state=validate(JSON.parse(raw));const s=new Map();let misses=0;
 await Promise.all(Object.entries(state.finishes).filter(([,v])=>v.key==='custom').map(async([g,v])=>{try{s.set(g,await productImage(v.url));}catch{misses++;}}));
 design=state;surfaceSources=s;selected=null;redraw();materialForm();status(misses?`Design loaded. ${misses} product image(s) unavailable; default finishes shown for those surfaces.`:'Design loaded.');
 }catch(e){status(`Design not loaded: ${e instanceof SyntaxError?'file is not valid JSON':e.message}`);}finally{loadBusy=false;}}
$('save').onclick=()=>{try{localStorage.setItem(key,JSON.stringify(design));status('Design saved on this browser.');}catch{status('Browser save unavailable. Download a JSON copy instead.');}};
$('load').onclick=()=>{try{const v=localStorage.getItem(key);if(v)restore(v);else status('No design saved on this browser yet.');}catch{status('Browser save unavailable.');}};
$('json').onclick=()=>{download(new Blob([JSON.stringify(design,null,2)],{type:'application/json'}),'live-oak-design.json');status('Design file downloaded.');};
$('import').onclick=()=>$('json-file').click();$('json-file').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;try{if(f.size>1e6)throw Error();await restore(await f.text());}catch{status('Could not read that design file.');}};
$('glb').onclick=async()=>{
 $('glb').disabled=true;status('Preparing your GLB…');
 try{const model=root.clone(true);model.scale.setScalar(.3048);model.userData={sourceUnits:'feet',exportUnits:'meters'};const bytes=await new GLTFExporter().parseAsync(model,{binary:true,onlyVisible:false});download(new Blob([bytes],{type:'model/gltf-binary'}),'900-w-live-oak.glb');status('Model downloaded.');}
 catch{status('Could not export the model. Try again after product images finish loading.');}finally{$('glb').disabled=false;}
};
new ResizeObserver(()=>{const {clientWidth:w,clientHeight:h}=$('viewport');if(!w||!h)return;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);if(front)showFrontView();}).observe($('viewport'));
let then=performance.now();function frame(now){const dt=Math.min(.05,(now-then)/1000);then=now;
 if(mode==='orbit'&&orbit.enabled)orbit.update();if(mode==='walk'&&!measuring)doWalk(dt);
 renderer.render(scene,camera);
 if(front){const w=$('viewport').clientWidth,h=$('viewport').clientHeight;[...$('corners').children].forEach((b,i)=>{const p=cornerPoint(i).project(camera);b.style.left=`${(p.x+1)*w*.5}px`;b.style.top=`${(1-p.y)*h*.5}px`;b.hidden=p.z>1||Math.abs(p.x)>.98||Math.abs(p.y)>.98;});}
 requestAnimationFrame(frame);
}
window.designView=()=>({camera:camera.position.toArray(),eyeHeight:mode==='walk'?camera.position.y-(walkLevel?FF2:0):null,finishes:structuredClone(design.finishes),objects:structuredClone(design.objects),floorTexture:surfaces('floors')[0]?.userData.finish,deckHeight:deck()?.lift,railHeight:deck()?Math.round(nodes.get(deck().id).children.filter(c=>c.name==='42 in top rail').reduce((m,c)=>Math.max(m,c.position.y+c.geometry.parameters.height/2),0)*12):null,deckCornersY:deck()?(()=>{const d=deck(),n=nodes.get(d.id);n.updateMatrixWorld(true);return [-1,1].flatMap(x=>[-1,1].map(z=>n.localToWorld(new T.Vector3(x*d.w/24,0,z*d.d/24)).y));})():[]});
// Local QA camera only; normal editor controls and saved designs do not change.
if(new URLSearchParams(location.search).has('qa')&&['localhost','127.0.0.1'].includes(location.hostname)){
 window.qaExteriorView=(eye,target,fov,landmarks=[])=>{
  ({target,fov}=frameLandmarks(eye,target,fov,camera.aspect,landmarks));
  camera.fov=fov;camera.updateProjectionMatrix();camera.position.set(...eye);camera.lookAt(...target);
  orbit.enabled=false;mode='photo';renderer.render(scene,camera);
 };
 window.qaScene=scene;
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
redraw();materialForm();objectForm();frame(performance.now());$('startup').hidden=true;document.body.dataset.ready='true';
