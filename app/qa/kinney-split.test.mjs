import {readFileSync} from 'node:fs';
import {homedir} from 'node:os';
import test from 'node:test';
import assert from 'node:assert/strict';
import {proposeHouses} from '../house-concepts.js';
import {terrainHeight} from '../site-terrain.js';
const fixture=process.env.QA_REAL_FIXTURE||`${homedir()}/.hermes/projects/ux-program/designease/concepts-b/kinney.json`;
const {bundle:{site}}=JSON.parse(readFileSync(fixture));
const concept=s=>proposeHouses(s).houses.find(h=>h.kind==='kinney-split');

test('Kinney replaces only one option with a split section driven by two local grade datums',()=>{
 const h=concept(site);assert.ok(h,'Missing Kinney split house');
 assert.deepEqual(proposeHouses(site).houses.map(h=>h.kind),['kinney-split','court','stack']);
 assert.ok(h.rear.floor-h.front.floor>=.75);
 for(const wing of [h.front,h.rear]){
  assert.ok(wing.floor-wing.high<=2/12+1e-8);
  assert.ok(wing.floor>wing.high);
  for(const [x,y,z] of wing.grade)assert.equal(z,terrainHeight(site.terrain,x,y));
 }
 assert.ok(h.roofOutline.every(([x,y])=>Number.isFinite(terrainHeight(site.terrain,x,y))));
});

test('arrival is continuous, points in from mapped frontage and meets the snapped threshold',()=>{
 const h=concept(site);assert.ok(h,'Missing Kinney split house');
 const {walk,entry,inside:interior,door,section}=h;
 assert.ok(walk.length>=3);assert.ok(entry.steps.length>=2&&interior.steps.length>=2);
 assert.deepEqual(walk.at(-1),[entry.start,entry.low]);
 assert.equal(entry.end,h.landing.start);assert.equal(entry.high,h.landing.top);
 assert.equal(h.landing.end,door.y);assert.equal(h.landing.top,door.floor);assert.equal(door.floor,h.front.floor);
 assert.deepEqual(door.facing,h.n.map(v=>-v));
 for(const flight of [entry,interior]){
  let y=flight.start,z=flight.low;
  for(const step of flight.steps){assert.ok(Math.abs(y-step.y)<1e-8);assert.ok(step.top-z>0&&step.top-z<=7.75/12);assert.ok(step.depth>=.92);y+=step.depth;z=step.top;}
  assert.ok(Math.abs(y-flight.end)<1e-8);assert.equal(z,flight.high);
 }
 for(const [y,z] of section){const [x,n]=h.origin.map((p,i)=>p+h.u[i]*door.x+h.n[i]*y);assert.ok(Math.abs(z-terrainHeight(site.terrain,x,n))<1e-8);}
 assert.ok(h.streetY<walk[0][0]&&walk[0][0]<entry.start);
});

test('missing frontage, NoData or inverted grade never shows a false Kinney design',()=>{
 assert.equal(concept({...site,streetPoint:null}),undefined);
 for(const z of [null,NaN]){
  assert.equal(concept({...site,terrain:{...site.terrain,vertices:site.terrain.vertices.map(([x,y])=>[x,y,z])}}),undefined);
 }
 assert.equal(concept({...site,terrain:{...site.terrain,vertices:site.terrain.vertices.map(([x,y,z])=>[x,y,-z])}}),undefined);
});

 test('the street room projects past a lower sheltered threshold, without pricing the open porch as interior',()=>{
 const h=concept(site);assert.ok(h);
 assert.ok(h.door.y>=3,'Door must sit behind the projecting street room');
 assert.ok(h.landing.end-h.landing.start>=7,'Covered entry needs usable depth');
 assert.equal(h.sqft,h.w*h.d-(h.w-h.streetRoomWidth)*h.door.y);
 assert.ok(h.sqft<h.w*h.d);
});
