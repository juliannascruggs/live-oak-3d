import assert from 'node:assert/strict';
import { canopyClearance, fitCanopyPoint } from '../canopy-clearance.js';
const rect=[[0,0],[12,0],[12,8],[0,8]];
for(const angle of [0,.75]) {
  const v=([x,z])=>[x*Math.cos(angle)-z*Math.sin(angle)+10,x*Math.sin(angle)+z*Math.cos(angle)-8];
  const anchor=v([15,4]);
  const frame=canopyClearance(anchor,rect.map(v));
  const distance=p=>Math.hypot(...p.map((x,i)=>x-anchor[i]));
  assert(distance(fitCanopyPoint(v([9,4]),frame,6))>2);
  assert(distance(fitCanopyPoint(v([9,4]),frame,6))<3);
  assert.deepEqual(fitCanopyPoint(v([18,4]),frame,6),v([18,4]));
  assert.equal(canopyClearance(v([8,4]),rect.map(v)),null);
}
