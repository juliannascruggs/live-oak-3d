import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {groundBloom} from '../lot-bloom.js';
import {site} from './point-words-fixture.mjs';

const real=process.env.QA_REAL_PARCEL && JSON.parse(fs.readFileSync(process.env.QA_REAL_PARCEL)).bundle.site;
test('real narrow yard: smaller pool can use the tapped center before moving it',{skip:!real},()=>{
 const h=proposeHouses(real).houses.find(h=>h.kind==='stack'),p=[-40,36];
 const r=refineHouse(real,h,'put a pool here',p);
 assert.ok(r.house,r.error);assert.deepEqual(r.house.features.at(-1).point,p);assert.ok(r.adjustment.resized);
});
test('Bloom fits at the literal tap when the actual square clears the boundary',()=>{
 const h=proposeHouses(site).houses.find(h=>h.kind==='stack'),p=[1.65,110];
 const b=groundBloom(site,h,p);assert.deepEqual(b.point,p,b.error);
});
test('Bloom near the boundary receives a small disclosed correction, not a dead end',()=>{
 const h=proposeHouses(site).houses.find(h=>h.kind==='stack'),p=[.25,110];
 const b=groundBloom(site,h,p);assert.ok(b.point,b.error);assert.ok(Math.hypot(b.point[0]-p[0],b.point[1]-p[1])<=2);
 assert.match(groundBloom(site,h,[-.25,110]).error,/lot/);
});
