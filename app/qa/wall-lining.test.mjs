import assert from 'node:assert/strict';
import test from 'node:test';
import {liningJoins} from '../wall-lining.js';

const perimeter=[[0,0],[0,10],[8,10],[8,5],[13,5],[13,0]];
const depths=[.4,.6,.5,.45,.4,.35], skin=1/48;
const rotated=perimeter.map(([x,z])=>[7+x*Math.cos(.37)-z*Math.sin(.37),-9+x*Math.sin(.37)+z*Math.cos(.37)]);
function endpoint(poly,i,end,front){
 const a=poly[i],b=poly[(i+1)%poly.length],l=Math.hypot(b[0]-a[0],b[1]-a[1]);
 const u=[(b[0]-a[0])/l,(b[1]-a[1])/l], d=depths[i]+(front?skin:0);
 const s=(end?l:0)+liningJoins(poly,depths,i,skin)[end][front];
 return [a[0]+u[0]*s+u[1]*d,a[1]+u[1]*s-u[0]*d];
}
test('convex and concave lining faces meet at the same point on a rotated second house',()=>{
 for(const poly of [perimeter,rotated])for(let i=0;i<poly.length;i++)for(const front of [0,1]){
  const a=endpoint(poly,i,1,front), b=endpoint(poly,(i+1)%poly.length,0,front);
  assert.ok(Math.hypot(a[0]-b[0],a[1]-b[1])<1e-9, `${i} ${front}: ${a} != ${b}`);
 }
});
test('a missing adjoining wall or collinear split does not grow the lining',()=>{
 assert.deepEqual(liningJoins(perimeter,[0,...depths.slice(1)],1,skin)[0],[0,0]);
 assert.deepEqual(liningJoins([[0,0],[0,5],[0,10],[8,10],[8,0]],depths,1,skin)[0],[0,0]);
});
