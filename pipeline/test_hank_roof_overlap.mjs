import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

// The browser resolves bare 'three' through its import map. Bind the same
// module for Node without requiring an app-local node_modules directory.
const four = new URL('../build/node_modules/three/build/three.module.js', import.meta.url);
const js = readFileSync(new URL('../app/qa/overlap_check.js', import.meta.url),'utf8')
  .replace("from 'three'",`from ${JSON.stringify(four.href)}`);
const {check} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const house = JSON.parse(readFileSync(new URL('../app/data/scenes/4513-hank-ave/house.json',import.meta.url),'utf8'));
const filter = o=>['roof','roof-wall','story-band'].includes(o.userData.kind);

test('Hank roof skin, returns and story band have no same-facing coplanar overlap',()=>{
  assert.equal(check(buildHouse(T,{house}),{planeIn:.1,filter}).conflicts,0);
  const mutant=structuredClone(house);
  mutant.roof_walls.push(structuredClone(mutant.roof_walls.find(w=>w.name==='Side eave return')));
  assert.ok(check(buildHouse(T,{house:mutant}),{planeIn:.1,filter}).conflicts>0);
});
