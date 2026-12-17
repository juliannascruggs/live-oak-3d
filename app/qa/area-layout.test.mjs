import test from 'node:test';
import assert from 'node:assert/strict';
import {layoutConcepts,feedbackRules} from '../area-layout.js';
const box=(x,z,X,Z)=>[x,z,X,Z];
const footprint=[[0,0],[20,0],[20,15],[0,15]];
const area={rooms:[{poly:footprint}],strokes:[],anchor:[8,6]};
const base={outline:footprint,area,stairs:[{bounds:box(10,4,14,12),headroom:8}],walls:[],obstacles:[],level:0};
test('dirty kitchen yields distinct layouts and a fully under-stair half bath with a hall-side doorway',()=>{
 const concepts=layoutConcepts(base,'Reimagine this area as a dirty kitchen, with a half bath underneath the second level of stairs with a doorway',feedbackRules(['make the half bath door face the hall']));
 assert.ok(concepts.length>=2);assert.notDeepEqual(concepts[0].pieces,concepts[1].pieces);
 for(const c of concepts){assert.equal(c.bath.door,'hall');assert.equal(c.bath.headroom>=80/12,true);assert.ok(c.pieces.some(p=>p.kind==='toilet'));assert.ok(c.pieces.some(p=>p.kind==='sink'));assert.ok(c.pieces.some(p=>p.kind==='dishwasher'));}
});
test('rejects the Live Oak upper flight footprint: 3.25 × 4.92 ft above the prototype clearance',()=>{
 const outline=[[33,-17],[49,-17],[49,-3],[33,-3]];
 const ctx={...base,outline,area:{rooms:[{poly:outline}],strokes:[],anchor:[38,-10]},stairs:[{bounds:[36,-12,39.25,-7.08],headroom:7.23}]};
 assert.equal(layoutConcepts(ctx,'Now reimagine this area as a dirty kitchen, with a half bath underneath the second level of stairs with a doorway').length,0);
});
 test('does not put a bath beneath a low stair or outside selected paint',()=>{
 assert.equal(layoutConcepts({...base,stairs:[{bounds:box(10,4,14,12),headroom:6}]},'dirty kitchen and half bath under the stairs',{}).length,0);
 assert.equal(layoutConcepts({...base,area:{rooms:[],strokes:[{radius:1,points:[[8,6]]}],anchor:[8,6]}},'dirty kitchen and half bath under the stairs',{}).length,0);
});
