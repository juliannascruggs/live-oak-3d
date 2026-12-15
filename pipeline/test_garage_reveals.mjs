import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

const src='fixture: measured bay jambs and inset leaf';
const room={level:0,z:0,ceiling:9,outline_src:src,outline:[[0,-.25],[18,-.25],[18,15],[0,15]],walls:[{id:'bay',a:[1,0],b:[17,0],t:.5,exterior:true,src}]};
const opening={wall:'bay',id:'garage',kind:'garage',at:0,width:16,head:7,sill:0,src,garage_leaf:{offset_ft:.35,thickness_ft:.17}};
const meshes=o=>{const root=buildHouse(T,{house:{floors:[{...room,openings:[o]}]}});root.updateMatrixWorld(true);const out=[];root.traverse(m=>{if(m.isMesh)out.push(m)});return out;};
const hit=(objects,a,b)=>{const p=new T.Vector3(...a),q=new T.Vector3(...b);return new T.Raycaster(p,q.clone().sub(p).normalize(),0,p.distanceTo(q)).intersectObjects(objects)[0]?.object.userData.kind;};
test('inset sectional bay has sourced jamb and head reveals without blocking the opening',()=>{
 const sound=meshes(opening), broken=meshes({...opening,garage_leaf:undefined});
 for(const [a,b] of [[[1.4,4,1],[.8,4,-.20]],[[16.6,4,1],[17.2,4,-.20]],[[9,6.65,1],[9,7.2,-.20]]]){
  assert.equal(hit(sound,a,b),'garage-reveal');
  assert.notEqual(hit(broken,a,b),'garage-reveal');
 }
 assert.equal(hit(sound,[9,4,1],[9,4,-1]),'garage-door');
});
