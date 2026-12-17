import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {terrainHeight} from '../site-terrain.js';
const url=new URL('../house-concepts.js',import.meta.url);
const terrain={vertices:[[-15,100,0],[100,100,12],[-15,-15,-4],[100,-15,8]],triangles:[[0,2,1],[1,2,3]],grid_size:[2,2],cell_ft:[115,115]};
const site={lot:[[0,0],[80,0],[80,80],[0,80]],terrain};
test('three different, priced houses fit the setback envelope and meet the DEM',async()=>{
 assert.ok(existsSync(url),'Missing house proposal generator');
 const {proposeHouses}=await import(url);const p=proposeHouses(site);
 assert.equal(p.houses.length,3);assert.equal(new Set(p.houses.map(h=>h.kind)).size,3);
 assert.equal(new Set(p.houses.map(h=>h.sqft)).size,3);
 for(const h of p.houses){
  assert.ok(h.coverage<=.4&&h.height<=32);
  assert.ok(h.outline.every(([x,y])=>x>=5-1e-6&&x<=75+1e-6&&y>=25-1e-6&&y<=70+1e-6));
  assert.ok(h.grade.length>=h.outline.length);
  for(const [x,y,z] of h.grade){assert.ok(Math.abs(terrainHeight(terrain,x,y)-z)<.001);assert.ok(h.base>=z);}
  const [lo,hi]=h.range;assert.ok(lo>0&&hi>lo&&(hi-lo)/((hi+lo)/2)<=.30);
  assert.equal(lo%5000,0);assert.equal(hi%5000,0);
  assert.ok(lo<=h.sqft*h.rate[0]+(h.covered||0)*55+8000);
  assert.ok(hi>=h.sqft*h.rate[1]);
 }
 assert.deepEqual(proposeHouses(site),p);
});
test('small or uncovered lots do not fabricate a build or a price',async()=>{
 assert.ok(existsSync(url),'Missing house proposal generator');
 const {proposeHouses}=await import(url);
 assert.equal(proposeHouses({...site,lot:[[0,0],[18,0],[18,25],[0,25]]}).houses.length,0);
 assert.equal(proposeHouses({...site,lot:site.lot.map(([x,y])=>[x+300,y])}).houses.length,0);
});
