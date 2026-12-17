import test from 'node:test';
import assert from 'node:assert/strict';
import {layoutConcepts,feedbackRules} from '../area-layout.js';
const box=(x,z,X,Z)=>[x,z,X,Z];
const footprint=[[0,0],[20,0],[20,15],[0,15]];
const area={rooms:[{poly:footprint}],strokes:[],anchor:[8,6]};
const base={outline:footprint,area,stairs:[{bounds:box(10,4,14,12),headroom:8}],walls:[],obstacles:[],halls:[[[9,0],[15,0],[15,4],[9,4]]],level:0};
test('dirty kitchen yields distinct layouts and a fully under-stair half bath with a hall-side doorway',()=>{
 const concepts=layoutConcepts(base,'Reimagine this area as a dirty kitchen, with a half bath underneath the second level of stairs with a doorway',feedbackRules(['make the half bath door face the hall']));
 assert.ok(concepts.length>=2);assert.notDeepEqual(concepts[0].pieces,concepts[1].pieces);
 for(const c of concepts){assert.equal(c.bath.door,'hall');assert.equal(c.bath.headroom>=80/12,true);assert.ok(c.pieces.some(p=>p.kind==='toilet'));assert.ok(c.pieces.some(p=>p.kind==='sink'));assert.ok(c.pieces.some(p=>p.kind==='dishwasher'));}
});
test('fits compact bath across contiguous real tread cells without crossing landing and partitions',()=>{
 const outline=[[30,-17],[49,-17],[49,-3],[30,-3]];
 const stairs=Array.from({length:6},(_,i)=>({bounds:[36,-12+i*.819444,39.25,-12+(i+1)*.819444],headroom:7.23+i*.6574}));
 const ctx={...base,outline,area:{rooms:[{poly:outline}],strokes:[],anchor:[38,-10]},stairs,walls:[[35.04,-9,36.125,-8.58],[38.96,-11.08,42.95,-10.66]],obstacles:[[36,-14.916,42.83,-11.8333]]};
 const out=layoutConcepts(ctx,'Reimagine this area as a dirty kitchen with a half bath under the stairs');
 assert.ok(out.length>=3);for(const c of out){assert.ok(c.bath.box[0]>36.125&&c.bath.box[2]<38.96);assert.ok(c.bath.headroom>=80/12);}
});
 test('does not put a bath beneath a low stair or outside selected paint',()=>{
 assert.equal(layoutConcepts({...base,stairs:[{bounds:box(10,4,14,12),headroom:6}]},'dirty kitchen and half bath under the stairs',{}).length,0);
 assert.equal(layoutConcepts({...base,area:{rooms:[],strokes:[{radius:1,points:[[8,6]]}],anchor:[8,6]}},'dirty kitchen and half bath under the stairs',{}).length,0);
});
