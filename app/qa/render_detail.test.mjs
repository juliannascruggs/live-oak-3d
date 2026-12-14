// Bundle with esbuild --bundle --platform=node --format=esm before running.
// Set NODE_PATH=build/node_modules if Three is installed there.
import assert from 'node:assert/strict';
import * as T from 'three';
import {buildHouse} from '../../pipeline/build.js';
import {addRenderDetail} from '../render-detail.js';
const wall={id:'test',a:[0,0],b:[0,10],t:.5,exterior:true,src:'test plan'};
const root=buildHouse(T,{house:{floors:[{level:0,z:0,ceiling:9,outline:[[0,0],[10,0],[10,10],[0,10]],
  walls:[wall],openings:[{wall:'test',kind:'door',at:3,width:3,head:7,src:'test opening'}]}]}},{site:false});
const model=root.clone(true), releases=[];
addRenderDetail(model,releases);
const frame=model.getObjectByName('Interior finish trim');
assert(frame,'generated house must use the common trim recipe');
const trim=frame.children;
assert.equal(trim.filter(m=>/casing|stool/.test(m.name)).length,0,'No artificial outline framing the opening');
const bases=trim.filter(m=>m.name==='baseboard');
assert.equal(bases.length,2);
model.updateMatrixWorld(true);
for(const mesh of bases){
  const b=new T.Box3().setFromObject(mesh,true);
  // Wall runs parallel to world Z; trim projects onto the inward (+X) side.
  assert(b.min.x>.235 && b.max.x<.31, String(b.min.x));
  assert(b.min.y<-.008 && b.max.y<.44,'trim bottom must embed below the finished floor, not sit coplanar');
  assert(b.min.x<.249 && b.max.x>.251,'trim back must embed in wall, with visible face clear');
  assert(b.min.z>=-3 || b.max.z<=-6,'baseboard must not cross the door opening');
}
assert.equal(root.getObjectByName('baseboard'),undefined);
const removed=root.clone(true);
removed.getObjectByName('floor0').children.find(n=>n.userData.renderWallBase?.[0]===0).removeFromParent();
addRenderDetail(removed,releases);
assert.equal(removed.getObjectByName('Interior finish trim').children.filter(m=>m.name==='baseboard').length,1);
for(const item of releases)item.dispose();
console.log('PASS rotated generated wall: inward trim, clear door, pruned wall honored, default editorial geometry unchanged');
