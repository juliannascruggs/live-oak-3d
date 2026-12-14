// Run after the Python harness supplies a freshly parsed and frozen fixture.
import fs from 'node:fs';
import {registerHooks} from 'node:module';
const three=new URL('../build/node_modules/three/build/three.module.js',import.meta.url).href;
registerHooks({resolve:(s,c,next)=>s==='three'?{url:three,shortCircuit:true}:next(s,c)});
const T=await import(three);
const {buildHouse}=await import('./build.js');
const {audit,stations}=await import('./transfer_scene_checks.mjs');
const source=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
Object.assign(source,stations(source.house,source.interior));
const root=buildHouse(T,source);
const f=source.house.floors[0];
const group=root.getObjectByName('floor0');
const wall=group.children.find(m=>m.userData.kind==='wall');
const room=group.children.find(m=>m.userData.kind==='floor'&&f.rooms.some(r=>r.id===m.userData.roomId));
const roofs=root.getObjectByName('roof')?.children;
const foundation=root.getObjectByName('site')?.children.find(m=>m.userData.kind==='foundation');
const upper=root.getObjectByName('floor1');
// A mutation is applied after assembly unless it needs to exercise the builder input itself.
const mutate=(mesh,fn)=>()=>{if(!mesh)throw Error('Missing mutation target');fn(mesh);return root;};
const window=f.openings.find(o=>o.kind==='window'&&f.walls.some(w=>w.id===o.wall&&Math.hypot(w.a[0]-w.b[0],w.a[1]-w.b[1])>o.at+o.width+.8));
function changeWindow(fn){return ()=>{if(!window)throw Error('No suitable ground-floor window');const input=structuredClone(source); const floor=input.house.floors[0];fn(floor.openings.find(o=>o.id===window.id),floor);return buildHouse(T,input);};}
const cases=[
 ['missing-room','rooms','missing-room',mutate(room,m=>m.visible=false),e=>e.detail===`0:${room.userData.roomId}`],
 ['cabinet-line-as-wall','walls','extra-partition',mutate(wall,m=>{const added=m.clone();added.userData.renderWallId='mutation:cabinet-line';group.add(added);}),e=>e.detail==='0:mutation:cabinet-line'],
 ['window-wrong-wall','openings','opening-mismatch',changeWindow((o,g)=>{const w=g.walls.find(w=>w.exterior&&w.id!==o.wall&&!g.openings.some(p=>p.wall===w.id)&&Math.hypot(w.a[0]-w.b[0],w.a[1]-w.b[1])>o.width+1);if(!w)throw Error('No alternate exterior wall');o.wall=w.id;o.at=.5;}), windowTarget],
 ['window-wrong-station','openings','opening-mismatch',changeWindow(o=>o.at+=.65),windowTarget],
 ['window-wrong-width','openings','opening-mismatch',changeWindow(o=>o.width-=.55),windowTarget],
 ['window-wrong-height','openings','opening-mismatch',changeWindow(o=>o.head=(o.head??7)-.65),windowTarget],
 ['floating-foundation','grade','grade-gap',mutate(foundation,m=>m.position.z+=1)],
 ['invented-fence','site','unsupported-fence',()=>{const input=structuredClone(source);input.site.fences.push({line:[[4,4],[8,4]],src:'photo:plausible-but-unsupported'});return buildHouse(T,input);}],
 ['wrong-floor-offset','registration','story-offset',mutate(upper,g=>g.position.add(new T.Vector3(3.6,2,0)))],
 ['roof-not-covering','roof','roof-coverage',mutate(roofs?.[0],m=>m.visible=false)],
 ['coplanar-overlap','overlap','coplanar-overlap',mutate(wall,m=>group.add(m.clone()))],
];
function windowTarget(e){return e.detail.startsWith(`0:${window.id} `);}
const result={};
for(const [id,scope,code,inject,target=()=>true] of cases){
 const before=audit(root,source,scope);
 const baseline=new Set(before.map(e=>JSON.stringify(e)));
 try{
  const changed=inject();const after=audit(changed,source,scope);
  const evidence=after.filter(e=>e.code===code&&target(e)&&!baseline.has(JSON.stringify(e)));
  result[id]={status:evidence.length?'CAUGHT':'MISSED', check:'pipeline/transfer_scene_checks.mjs#'+scope,baseline_issues:before.length,evidence:evidence.slice(0,4)};
 }catch(error){result[id]={status:'UNEXERCISED',reason:error.message};}
 finally {
  if(room)room.visible=true;
  if(upper)upper.position.set(0,0,0);
  if(foundation)foundation.position.z=source.site.grade;
  if(roofs?.[0])roofs[0].visible=true;
  // A mutation must not contaminate the next control.
  if(id==='cabinet-line-as-wall'||id==='coplanar-overlap'){
   for(const m of [...group.children])if(m.userData.renderWallId==='mutation:cabinet-line'||(id==='coplanar-overlap'&&m!==wall&&m.geometry===wall.geometry))m.removeFromParent();
  }
 }
}
console.log(JSON.stringify(result));
