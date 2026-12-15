import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../data/build.js';

const ring=[[0,0],[12,0],[12,12],[8,12],[8,5],[4,5],[4,12],[0,12]];
const floor=(level,z,outline)=>({level,z,outline,outline_src:'fixture:exterior faces',ceiling:10,walls:[],openings:[],rooms:[]});
const base=()=>({floors:[floor(0,0,ring),floor(1,10,[[0,0],[12,0],[12,12],[0,12]])]});
const run=house=>buildHouse(T,{house},{site:false}).userData.containment;

test('routine generated build checks physical meshes against their own story, including a notch',()=>{
  const house=base();
  house.floors[0].stairs=[{up_to:1,risers:16,flights:[],landings:[{step:8,poly:[[3,6],[9,6],[9,7],[3,7]]}],src:'fixture:spans the notch'}];
  const result=run(house);
  assert.equal(result?.pass,false);
  assert.equal(result.issues.find(i=>i.kind==='landing')?.level,0);
});

test('an upper cantilever is valid; a shifted floor, tread, or fixture is not',()=>{
  const house=base();
  assert.equal(run(house)?.pass,true);
  house.floors[0].rooms=[{id:'shifted',poly:[[-.5,1],[2,1],[2,2],[-.5,2]],src:'fixture:shifted floor'}];
  house.floors[0].local_steps=[{poly:[[10,1],[12.5,1],[12.5,2],[10,2]],rise:.5,src:'fixture:shifted tread'}];
  house.floors[0].fixtures=[{kind:'desk',poly:[[2,-1],[3,-1],[3,1],[2,1]],src:'fixture:shifted fixture'}];
  assert.deepEqual(new Set(run(house).issues.map(i=>i.kind)),new Set(['floor','tread','fixture']));
});

test('a sourced outdoor slab is checked against its own outline, not the indoor wall',()=>{
  const house=base();
  house.exterior_slabs=[{level:0,name:'Porch',top:0,depth:.4,src:'fixture:measured porch',poly:[[0,-3],[3,-3],[3,0],[0,0]]}];
  const report=run(house);
  assert.equal(report?.pass,true);
  assert.equal(report.checked.exteriorFloor,1);
});
