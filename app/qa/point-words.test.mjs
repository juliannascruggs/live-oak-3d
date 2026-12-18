import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {houseMassing} from '../house-architecture.js';
import {projectBudget} from '../project-budget.js';
import {interpretPointWords} from '../point-words.js';
import {site} from './point-words-fixture.mjs';
const h=proposeHouses(site).houses.find(h=>h.kind==='stack');
const lot={kind:'lot',point:[25,110]};
const change=(house,text,target=lot,opts={})=>refineHouse(site,house,text,target.point,{target,...opts});
const total=house=>projectBudget(site,house,{base:h}).total;
const geometry=house=>houseMassing(house,site.terrain);
const windows=m=>m.children.filter(o=>o.userData.opening&&o.userData.role==='window'&&o.userData.primaryOpening);
test('pool sentence maps to a bounded operation at the exact selected point',()=>{
 assert.deepEqual(interpretPointWords('put a pool here',lot).op,{type:'add_feature',feature:'pool',width:12,depth:24,point:[25,110]});
 const before=JSON.stringify(h),r=change(h,'put a pool here');assert.ok(r.house,r.error);assert.equal(JSON.stringify(h),before);
 const f=r.house.features[0];assert.deepEqual(f.point,lot.point);assert.equal(f.depth,24);assert.ok(total(r.house).low>total(h).low);
 const model=geometry(r.house);model.updateMatrixWorld(true);const water=model.children.find(o=>o.userData.featureId===f.id&&o.userData.water);assert.ok(water);const p=water.getWorldPosition(new T.Vector3());assert.ok(Math.abs(p.x-25)<1e-6&&Math.abs(p.y-110)<1e-6);
});
test('pool checks parcel, house, grade, and mapped tree clearance',()=>{
 assert.ok(change(h,'put a pool here',{kind:'lot',point:[2,110]}).house);
 const blocked=h.origin.map((v,i)=>v+h.u[i]*15+h.n[i]*15),fit=change(h,'put a pool here',{kind:'lot',point:blocked});
 assert.ok(fit.alternatives?.length||fit.adjustment?.distance>0);
 if(fit.house)assert.ok(fit.adjustment.distance<=25);
 const steep={...site,terrain:{...site.terrain,vertices:site.terrain.vertices.map(([x,y])=>[x,y,x*.4])}};
 assert.match(refineHouse(steep,h,'put a pool here',lot.point,{target:lot}).error,/steep|grade/);
 const trees={...site,context:{schema_version:1,frame:{epsg:2277,units:'us_survey_foot'},trees:{status:'ok',features:[{xy:lot.point}]}}};
 assert.ok(refineHouse(trees,h,'put a pool here',lot.point,{target:lot}).adjustment||refineHouse(trees,h,'put a pool here',lot.point,{target:lot}).alternatives?.length);
});
test('patio and deck dimensions are measured, priced and reject overlap',()=>{
 const p=change(h,'add a 10 x 12 ft patio here').house;assert.ok(p);assert.equal(p.features[0].width,10);
 assert.ok(total(p).low>total(h).low);assert.ok(change(p,'put a pool here').adjustment||change(p,'put a pool here').alternatives?.length);
 const d=change(p,'build a deck here',{kind:'lot',point:[95,110]}).house;assert.ok(d);assert.ok(total(d).low>total(p).low);
 const removed=change(d,'remove this',{kind:'feature',id:d.features[1].id}).house;assert.deepEqual(removed,p);assert.deepEqual(total(removed),total(p));
 assert.ok(geometry(d).children.some(o=>o.userData.featureId===d.features[1].id));
});
test('window enlargement cuts just the selected bay and increases the priced project',()=>{
 const old=geometry(h),ws=windows(old);assert.ok(ws.length>2,'each pane needs a stable individual opening identity');
 const selected=ws.find(w=>w.userData.opening.maxWidth>w.userData.opening.width*1.25);assert.ok(selected);
 const target={kind:'window',id:selected.userData.opening.id,opening:selected.userData.opening};
 const r=change(h,'make this window bigger',target);assert.ok(r.house,r.error);assert.ok(total(r.house).low>total(h).low);
 const next=windows(geometry(r.house));const after=next.find(w=>w.userData.opening.id===target.id);assert.ok(after.userData.opening.width>target.opening.width);
 for(const w of ws.filter(w=>w.userData.opening.id!==target.id))assert.deepEqual(next.find(n=>n.userData.opening.id===w.userData.opening.id).geometry.parameters,w.geometry.parameters);
 assert.match(change(h,'make this window 500% bigger',target).error,/fit|wide|room|limit/);
 assert.match(change(h,'make this window bigger').error,/window/i);
});
test('wrong target, combined and unsupported requests do not mutate',()=>{
 assert.match(change(h,'put a pool here',{kind:'window',id:'window:0'}).error,/lot/i);
 assert.ok(!interpretPointWords('put a pool here and remove the house',lot)?.op);
 assert.ok(!interpretPointWords('make it gorgeous',lot)?.op);
 assert.match(change(h,'remove this',{kind:'feature',id:'missing'}).error,/select|no longer/i);
});

test('known impervious limit screens entire pool and apron',()=>{
 const rules={front:25,rear:10,side:5,height:32,coverage:.4,impervious:.14,gross:null};
 assert.match(change(h,'put a pool here',lot,{rules}).error,/impervious/);
 const r=change(h,'put a pool here',lot,{rules:{...rules,impervious:.9}});assert.ok(r.house,r.error);assert.ok(r.house.metrics.impervious>=448);
});
