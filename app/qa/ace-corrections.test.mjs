import test from 'node:test';
import assert from 'node:assert/strict';
import {roomCorrectionIntent,planRoomCorrection} from '../plan-room-corrections.js';
import * as restore from '../instant-edits.js';
const room=(id,name,x)=>({id,name,level:0,poly:[[x,0],[x+1,0],[x+1,1],[x,1]]});
const rooms=[room('a','closet',0),room('b','closet',1),room('c','kitchen',2),room('d','stair',3)];
const walls=[{correction:['screen'],opens:['room:0:a']},{correction:['stairs'],opens:['room:0:d'],protected:true}];
const reviewed=[{rooms:['room:0:b'],remove:[]}];
const area={rooms:[],strokes:[{points:rooms.map((_,x)=>[x+.5,.5]),radius:.5}]};
for(const text of ["These are not closets. They're open space. fix it",'these areas are incorrect and should just be open','remove these closets','make this open','this should be open space'])test(text,()=>{
 const intent=roomCorrectionIntent(text);assert.equal(intent?.kind,'open');
 const {ops}=planRoomCorrection(intent,{area,rooms,walls,reviewed});
 assert.deepEqual(ops.map(o=>o.target),['room:0:a','room:0:b','screen']);
});
test('does not mistake an opening or a compound redesign for a room correction',()=>{
 for(const text of ['add an opening here','make this open and put in a sink','do not make this open'])assert.equal(roomCorrectionIntent(text),null);
 assert.throws(()=>planRoomCorrection(roomCorrectionIntent('make this open'),{area:{rooms:[rooms[2]],strokes:[]},rooms,walls,reviewed}),/confirm/);
});
test('restore the selected built-in island only, retaining finishes and other edits',()=>{
 const id='0:cabinet:island', other={target:'object:other',kind:'move'}, finish={target:id,kind:'finish'}, face={target:id,kind:'face'};
 for(const text of ['put the island back where it was in the original floorplan.','put it back','undo the move','reset this to its original position',"Put the kitchen island in it's original position from the original floorplan",'move the island back to where it was'])assert.ok(restore.originalPositionIntent?.(text));
 assert.ok(!restore.originalPositionIntent?.('reset the island finish'));
 const state={directEdits:[other,finish,{target:id,kind:'move'},{target:id,kind:'rotate'},face],cabinets:{'0:island':{w:88}}};
 const after=restore.stageOriginalPosition(state,id);
 assert.deepEqual(after.directEdits,[other,finish,face]);assert.deepEqual(after.cabinets,state.cabinets);assert.equal(state.directEdits.length,5);
 assert.throws(()=>restore.stageOriginalPosition(state,'object:other'),/baseline|original/i);
});
