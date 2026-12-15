import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../data/build.js';
import {alignRim} from '../data/story-rim.js';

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

test('a sourced exterior approach is distinct from an indoor tread; moving it is still a failure',()=>{
  const house=base();
  const poly=[[1,-2],[3,-2],[3,0],[1,0]];
  const step={poly:structuredClone(poly),rise:.5,src:'fixture:drawn approach',
    exterior_support:{kind:'exterior-step',poly,src:'fixture:independently located nosings and exterior jamb'}};
  house.floors[0].local_steps=[step];
  assert.equal(run(house).checked.exteriorStep,1);
  assert.equal(run(house).pass,true);
  step.poly=step.poly.map(([x,y])=>[x,y-.5]);
  assert.equal(run(house).issues[0]?.kind,'exteriorStep');
  step.exterior_support.kind='unsourced-exception';
  assert.equal(run(house).issues[0]?.kind,'tread');
});

test('rim alignment cannot extend beyond the independently drawn outer face',()=>{
  const poly=[[0,0],[12,0],[12,10],[0,10]];
  const walls=[{a:[0,.20],b:[12,.20],t:.52}];
  assert.deepEqual(alignRim(poly,walls),poly);
  walls[0].a[1]=walls[0].b[1]=.28;
  assert.ok(alignRim(poly,walls)[0][1]>.019);
});

test('parser-face simplification cannot create slivers outside its generating outline',()=>{
  const house=base(), f=house.floors[0];
  f.outline_src='pdf:p1:wall-envelope';
  f.rooms=[{id:'sliver',poly:[[2,3],[6,3],[8.2,5.048],[6,5.048],[2,5]],src:'pdf:p1:face:label'}];
  assert.equal(run(house).pass,true);
  f.rooms[0].poly[3][1]=6;
  assert.equal(run(house).issues[0]?.kind,'floor');
});

test('a structural rim uses the enclosure independently registered for its plate, not the room mask',()=>{
  const house=base();
  const wall=house.floors[1].outline;
  house.floors[1].outline=ring;
  house.story_bands=[{level:1,bottom:9,top:10,src:'fixture:rim',wall_envelope:{poly:wall,src:'fixture:registered exterior walls'},
    sections:[{poly:structuredClone(wall)}]}];
  assert.equal(run(house).pass,true);
  house.story_bands[0].sections[0].poly[1][0]=13;
  assert.equal(run(house).issues[0]?.kind,'floor');
});

test('the registered exterior-wall ring governs a slab even when the floor parse has a notch',()=>{
  const house=base();
  house.floors[0].exterior_outline=house.floors[1].outline;
  house.floors[0].rooms=[{id:'contained',poly:[[3,6],[9,6],[9,7],[3,7]],src:'fixture:floor at registered wall'}];
  assert.equal(run(house).pass,true);
  house.floors[0].rooms[0].poly[1][0]=13;
  assert.equal(run(house).issues[0]?.kind,'floor');
});
