import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from './build.js';
const rect=(x,y,X,Y)=>[[x,y],[X,y],[X,Y],[x,Y]];
test('return flights climb to the upper deck; floor mesh leaves the void open',()=>{
 const poly=rect(0,0,16,10),hole=rect(2,2,12,8);
 const src='pdf:p1,p2:steps';
 const story={walls:[],outline:poly,ceiling:9};
 const scene=buildHouse(T,{house:{floors:[{...story,level:0,z:0,stairs:[{id:'s',src,up_to:1,risers:16,flights:[
  {poly:rect(2,2,9,5),run_dir:[1,0],steps:8,base_step:0},
  {poly:rect(2,5,9,8),run_dir:[-1,0],steps:8,base_step:8}],landings:[{poly:rect(9,2,12,8),step:8}]}]},
  {...story,level:1,z:10,rooms:[{poly,holes:[hole],src,id:'upper'}]}]}});
 scene.updateMatrixWorld(true);
 const top=(x,y)=>new T.Raycaster(new T.Vector3(x,11,-y),new T.Vector3(0,-1,0),0,11).intersectObject(scene,true)
  .find(({object})=>['stair','floor'].includes(object.userData.kind))?.point.y;
 for (const [x,y,z] of [[2.25,3,.625],[8.75,3,4.375],[10,4,5],[8.75,6,5.625],[2.25,6,9.375],[1.75,6,10]]) {
  assert.ok(Math.abs(top(x,y)-z)<.001,`${x},${y}: expected ${z}, got ${top(x,y)}`);
 }
});
