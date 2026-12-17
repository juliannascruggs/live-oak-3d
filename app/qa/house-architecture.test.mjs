import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {proposeHouses} from '../house-concepts.js';
import {houseMassing} from '../house-massing.js';
const terrain={vertices:[[-15,100,0],[100,100,12],[-15,-15,-4],[100,-15,8]],triangles:[[0,2,1],[1,2,3]],grid_size:[2,2],cell_ft:[115,115]};
const site={lot:[[0,0],[80,0],[80,100],[0,100]],terrain,streetPoint:[40,-1]};
for(const kind of ['stack','court','porch'])test(`${kind}: articulated roof, street entry, fenestration and terrain contact`,()=>{
 const h=proposeHouses(kind==='porch'?{...site,streetPoint:null}:site).houses.find(o=>o.kind===kind);assert.ok(h);
 const m=houseMassing(h,terrain), nodes=[];m.traverse(o=>nodes.push(o));
 const roofs=nodes.filter(o=>o.userData.role==='roof');assert.ok(roofs.length,'Missing articulated roof');
 for(const r of roofs){assert.ok(r.userData.overhang>=.6);r.geometry.computeBoundingBox();assert.ok(r.geometry.boundingBox.max.z>r.userData.eave);}
 const entries=nodes.filter(o=>o.userData.role==='street-entry');assert.equal(entries.length,1);assert.equal(entries[0].userData.facing,'front');
 const windows=nodes.filter(o=>o.userData.role==='window');assert.ok(windows.length>=7);
 m.updateMatrixWorld(true);
 for(const r of roofs){const pos=r.geometry.getAttribute('position');for(let i=0;i<pos.count;i++){
  const p=r.localToWorld(new T.Vector3().fromBufferAttribute(pos,i));assert.ok(p.x>=5&&p.x<=75&&p.y>=25&&p.y<=90);assert.ok(p.z<=h.base+22);
 }}
 const f=m.getObjectByName('Terrain-contact foundation');assert.ok(f);const pos=f.geometry.getAttribute('position');
 for(let i=0;i<h.grade.length;i++){const p=f.localToWorld(new T.Vector3().fromBufferAttribute(pos,2*i));assert.ok(Math.abs(p.z-h.grade[i][2])<=2/12);}
});
