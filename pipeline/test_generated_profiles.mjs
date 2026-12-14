import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from './build.js';
const floor={level:0,z:0,ceiling:10,outline:[[0,0],[10,0],[10,10],[0,10]], walls:[{id:'w',a:[0,0],b:[10,0],t:.5,src:'test'}], openings:[{wall:'w',at:2,width:4,head:8,spring:6,kind:'opening',head_shape:'arch',profile_src:'pdf:p4:profile',src:'test'}]};
function wallHit(house,x,y){const scene=buildHouse(T,{house});scene.updateMatrixWorld(true);const ray=new T.Raycaster(new T.Vector3(x,y,1),new T.Vector3(0,0,-1),0,2);return ray.intersectObject(scene,true).some(h=>h.object.userData.kind==='wall');}
test('a measured arch keeps its crown open and fills its shoulders',()=>{
 const house={floors:[floor]};assert.ok(!wallHit(house,4,7.75));assert.ok(wallHit(house,2.12,7.75));assert.ok(!wallHit(house,2.12,5.5));
});
test('scheduled garage bay has a separate closed panel below its lintel',()=>{
 const house={floors:[{...floor,openings:[{wall:'w',at:1,width:8,head:8,kind:'garage',src:'pdf:p2:garage-schedule'}]}]};
 const scene=buildHouse(T,{house});scene.updateMatrixWorld(true);
 let panel;scene.traverse(o=>{if(o.userData.kind==='garage-door')panel=o;});
 assert.ok(panel);assert.equal(panel.userData.src,'pdf:p2:garage-schedule');
 assert.equal(new T.Box3().setFromObject(panel).getSize(new T.Vector3()).y,8);
 assert.ok(!wallHit(house,5,4));assert.ok(wallHit(house,5,9));
});
test('registered roof facets replace the flat proxy',()=>{
 const house={floors:[floor],roof_facets:[{vertices:[[0,0,10],[10,0,10],[5,10,15]],src:'pdf:p5:roof+elevation'}]};
 const scene=buildHouse(T,{house});scene.updateMatrixWorld(true);const roof=scene.getObjectByName('roof');
 assert.equal(roof.children[0].userData.src,'pdf:p5:roof+elevation');
 assert.ok(Math.abs(new T.Box3().setFromObject(roof).max.y-15)<.001);
});