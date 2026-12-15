import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from './build.js';

const rect=(x,y,u,v)=>[[x,y],[u,y],[u,v],[x,v]];
const src='pdf:p2,tread-bay';
const flightCut=rect(4,3,10,7);
function roofAt(x,y,openings){
  const common={walls:[],outline:rect(0,0,15,12),ceiling:9,outline_src:src};
  const cap=openings.length ? [{poly:common.outline,holes:openings.map(o=>o.poly)}] : undefined;
  const house={floors:[{level:0,z:0,...common,preview_cap_faces:cap},{level:1,z:11,...common}]};
  const scene=buildHouse(T,{house});
  scene.updateMatrixWorld(true);
  const ray=new T.Raycaster(new T.Vector3(x,17,-y),new T.Vector3(0,-1,0));
  return ray.intersectObjects(scene.getObjectByName('roof').children).map(hit=>hit.point.y);
}

test('the intermediate fallback slab does not cross a sourced upper stair opening',()=>{
  const cut=[{poly:flightCut,src}];
  assert.deepEqual(roofAt(5,4,cut),[]);
  assert.deepEqual(roofAt(11,4,cut),[9.5]);
  assert.deepEqual(roofAt(5,4,[]),[9.5]);
});
