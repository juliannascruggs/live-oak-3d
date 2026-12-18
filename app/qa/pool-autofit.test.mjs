import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {site} from './point-words-fixture.mjs';
const stack=site=>proposeHouses(site).houses.find(h=>h.kind==='stack');
const pool=(site,h,point,text='put a pool here')=>refineHouse(site,h,text,point);
test('defaults shift near a boundary without committing, exact dimensions do not silently shrink',()=>{
 const h=stack(site),before=JSON.stringify(h),point=[5,110],r=pool(site,h,point);
 assert.ok(r.house,r.error);assert.equal(JSON.stringify(h),before);assert.ok(r.adjustment.distance>0&&r.adjustment.distance<=15);
 assert.equal(r.house.features[0].width,12);assert.equal(r.house.features[0].depth,24);
 assert.ok(pool(site,h,point,'put a 40 x 50 pool here').error);
});
test('when outside nearby range, offer checked alternatives rather than move the request across the parcel',()=>{
 const h=stack(site),r=pool(site,h,[1,1]);assert.ok(r.error);assert.ok(r.alternatives.length&&r.alternatives.length<=2);
 for(const f of r.alternatives)assert.ok(Math.hypot(f.point[0]-1,f.point[1]-1)>15);
});
test('real lookup: tight Stack House yard yields a nearby modeled pool fit',{skip:!process.env.QA_REAL_PARCEL},()=>{
 const {site}=JSON.parse(fs.readFileSync(process.env.QA_REAL_PARCEL)).bundle,h=stack(site),point=[-47,18];
 assert.ok(pool(site,h,point,'put a 12 x 24 pool here').adjustment);
 const r=pool(site,h,point);assert.ok(r.house,r.error);assert.ok(r.adjustment&&r.adjustment.distance<=15);
 const f=r.house.features[0];assert.ok(f.width>=10&&f.depth>=20);assert.ok(Number.isFinite(f.top));
});

test('nearby search extends to 25 ft before proposing a distant alternative',()=>{
 const h=stack(site),point=[10,20],r=pool(site,h,point);
 assert.ok(r.house,r.error);assert.ok(r.adjustment.distance<=25);
 assert.deepEqual(r.adjustment.point,r.house.features[0].point);
});
