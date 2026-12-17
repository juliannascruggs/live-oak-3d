import test from 'node:test';
import assert from 'node:assert/strict';
import {planRoomCorrection,roomCorrectionIntent} from '../plan-room-corrections.js';
const room=(id,name,x,width)=>({id,name,level:0,poly:[[x,0],[x+width,0],[x+width,2],[x,2]]});
const a=room('a','closet',0,1), b=room('b','kitchen',1,4);
const wall={correction:['wall'],doors:['door'],opens:['room:0:a'],rooms:['room:0:a','room:0:b']};
const deps=(rooms,walls)=>({area:{rooms,strokes:[]},rooms,walls});
test('make this open space removes the reviewed enclosure and attached door, not the neighboring partition',()=>{
 const {ops}=planRoomCorrection(roomCorrectionIntent('make this open space'),deps([a],[wall,{doors:['other door'],opens:['room:0:a']} ]));
 assert.deepEqual(ops.filter(o=>o.kind==='delete').map(o=>o.target),['wall','door']);
});
test('merge retains the bigger room’s name and removes the shared partition and door',()=>{
 const {ops}=planRoomCorrection(roomCorrectionIntent('merge these rooms'),deps([a,b],[wall]));
 assert.deepEqual(ops,[{kind:'room-label',target:'room:0:a',label:'open space'},{kind:'delete',target:'wall'},{kind:'delete',target:'door'}]);
});
test('a boundary without a reviewed removable wall remains intact',()=>{
 assert.throws(()=>planRoomCorrection(roomCorrectionIntent('make this open space'),deps([a],[{doors:['door'],opens:['room:0:a']}])),/Nothing changed/);
});
