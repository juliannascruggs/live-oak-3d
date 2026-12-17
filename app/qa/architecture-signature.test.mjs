import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {readFileSync} from 'node:fs';
import {homedir} from 'node:os';
import {proposeHouses} from '../house-concepts.js';
import {houseMassing} from '../house-architecture.js';
const terrain={vertices:[[-25,160,4],[115,160,4],[-25,-25,-4],[115,-25,-4]],triangles:[[0,2,1],[1,2,3]],grid_size:[2,2],cell_ft:[140,185]};
const lot=[[0,0],[66,0],[66,122],[0,122]];
for(const [kind,roof,dominant,depth] of [['stack','rising-shed','limestone',5],['court','court-fold','limestone',4],['porch','asymmetric-gable','plaster',5],['kinney-split','offset-ridge','limestone',4]])test(`${kind}: legible depth, roof silhouette, and finish hierarchy in the actual mesh`,()=>{
 const site=kind==='kinney-split'?JSON.parse(readFileSync(process.env.QA_REAL_FIXTURE||`${homedir()}/.hermes/projects/ux-program/designease/concepts-b/kinney.json`)).bundle.site:{lot,terrain,streetPoint:[33,-5]};
 const h=proposeHouses(site).houses.find(o=>o.kind===kind);assert.ok(h,kind);
 const model=houseMassing(h,site.terrain);model.position.set(0,0,0);model.rotation.set(0,0,0);model.updateMatrixWorld(true);
 const byRole=r=>model.children.filter(m=>m.userData.role===r);
 const bounds=m=>new T.Box3().setFromObject(m);
 const [entry]=byRole('street-entry'), approach=byRole('arrival-edge');
 assert.ok(entry&&approach.length,'A real wall/pier should define the arrival, not door trim');
 assert.ok(bounds(entry).min.y-Math.min(...approach.map(m=>bounds(m).min.y))>=depth-.05,'Entry should sit several feet behind the first architectural edge');
 assert.ok(bounds(entry).getSize(new T.Vector3()).x>=3.4,'Door is human-scaled, not shrunk with the footprint');
 const gesture=byRole('roof').filter(m=>m.userData.gesture===roof);
 assert.ok(gesture.length,'Missing dominant roof gesture');
 const silhouette=new T.Box3();for(const m of gesture)silhouette.union(bounds(m));
 assert.ok(silhouette.max.z-silhouette.min.z>=2.2,'Roof gesture must be geometry, not color');
 assert.ok(Math.max(...byRole('roof').map(m=>bounds(m).max.z))<=h.height+.01,'Roof exceeds declared total height');
 const [material]=byRole('arrival-edge');assert.equal(material.userData.finish,dominant);
 assert.ok(byRole('window').some(m=>bounds(m).getSize(new T.Vector3()).z>=6),'A primary glazed bay anchors the elevation');
 if(kind==='stack')assert.ok(h.sqft>=2200,'Do not shrink a main house where there is room');
 if(kind==='stack'||kind==='court'){
  const e=bounds(entry),x=(e.min.x+e.max.x)/2, ray=new T.Raycaster(new T.Vector3(x,-5,e.min.z+3),new T.Vector3(0,1,0));
  assert.ok(ray.intersectObjects(model.children).every(hit=>hit.point.y>=e.min.y-.25),'Door axis is blocked by cladding or a screen');
 }
});
