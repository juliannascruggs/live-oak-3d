import test from 'node:test';
import assert from 'node:assert/strict';
import {buriedApproachPoints} from './critic_approach.js';

const path = {};
const arrival = {};
const points = [{x: 9.98,z: 2, hit:{object:path,point:{y:0}}}, {x:10.015,z:2,hit:{object:arrival,point:{y:0}}}];
const grade = () => ({point:{y: .1}});
test('report soil over actual route paving but not beyond it on the separate arrival slab',()=>{
 assert.deepEqual(buriedApproachPoints(points,new Set([path]),grade).map(p=>p.x),[9.98]);
});
test('keep the one-inch threshold and keep a lone buried paving station',()=>{
 assert.equal(buriedApproachPoints(points,new Set([path]),()=>({point:{y:1/12}})).length,0);
 assert.equal(buriedApproachPoints(points,new Set([path]),grade).length,1);
});
