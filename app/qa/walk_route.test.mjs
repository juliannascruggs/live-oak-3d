import test from 'node:test';
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import * as T from '../../build/node_modules/three/build/three.module.js';
import {walkRoute} from './walk_route.js';
import {buildHouse as buildStudio} from '../data/build.js';
import {buildHouse as buildPipeline} from '../../pipeline/build.js';
registerHooks({resolve(specifier, context, next){
 return specifier==='three'?next(new URL('../../build/node_modules/three/build/three.module.js',import.meta.url).href,context):next(specifier,context);
}});
const {navigation,obstacle}=await import('../walk-mode.js');
const rect=(a,b,c,d)=>[[a,b],[c,b],[c,d],[a,d]];
const rooms=[{id:'living',name:'living',level:0,y:0,poly:rect(0,-5,5,5)},
 {id:'bedroom',name:'bedroom',level:0,y:0,poly:rect(6,-5,11,5)}];
test('an open-plan living room with a stray closet label is eligible for entry spawn',()=>{
 const living={...rooms[0],labels:['LIVING','KITCHEN','CLOSET']};
 const floors=[{level:0,z:0,ceiling:8,outline:living.poly,outline_src:'plan',walls:[],rooms:[{...living,src:'plan'}]}];
 const mesh=buildPipeline(T,{house:{floors}});mesh.updateMatrixWorld(true);
 const supports=mesh.getObjectByName('floor0').children;
 const nav=navigation({supports,solids:[],rooms:[living],datum:0,entries:[{x:0,z:0,nx:1,nz:0}]});
 assert.ok(nav.spawn(), 'entry spawn should use the primary room classification');
});
function fixture(build,portal,brokenThreshold=false){
 const planRooms=rooms.map(r=>({...r,src:r.id,poly:r.poly.map(([x,z])=>[x,-z])}));
 const mesh=build(T,{house:{floors:[{level:0,z:0,ceiling:8,outline:rect(0,-5,11,5),rooms:planRooms,
 walls:[{id:'w',a:[5.5,-5],b:[5.5,5],t:1,src:'wall'}],
 openings:portal?[{wall:'w',kind:'opening',at:3.5,width:3,src:'portal'}]:[]}]}});
 mesh.updateMatrixWorld(true);
 const supports=[], solids=[];
 mesh.getObjectByName('floor0').traverse(m=>{
  if(m.userData.kind==='floor'||m.userData.kind==='threshold'&&!brokenThreshold)supports.push(m);
  if(m.userData.kind==='wall')solids.push(obstacle(m));
 });
 const nav=navigation({supports,solids,rooms,datum:0,entries:[{x:0,z:0,nx:1,nz:0}]});
 const start=nav.spawn();
 assert.ok(start[0]>0&&start[0]<5);
 assert.ok(Math.sin(start[3])<0,'entry heading must point inward');
 return (p=start.slice(0,3),d)=>{const v=new T.Vector3(...p);if(d)nav.advance(v,...d);return v.toArray();};
}
for(const [name,build] of [['studio',buildStudio],['pipeline',buildPipeline]])test(`${name}: a doorway joins rooms; a solid wall does not`,()=>{
 const walk=fixture(build,true), report=walkRoute(walk,rooms);
 assert.equal(report.reached,2);
 const {path,feet}=report.rooms.find(r=>r.id==='bedroom');
 assert.deepEqual(path[0],walk());
 assert.deepEqual(path.at(-1),feet);
 assert.ok(path.every((p,i)=>!i||Math.hypot(p[0]-path[i-1][0],p[2]-path[i-1][2])<.7),'route may not jump across a gap');
 assert.equal(walkRoute(fixture(build,true,true),rooms).reached,1);
 assert.equal(walkRoute(fixture(build,false),rooms).rooms.find(r=>r.id==='bedroom').feet,null);
});
