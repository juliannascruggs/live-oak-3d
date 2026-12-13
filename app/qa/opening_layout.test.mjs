import test from 'node:test';
import assert from 'node:assert/strict';
import * as layout from '../opening-layout.js';
const {resolveOpenings}=layout;
test('clear leaf leaves more transmitted light than smoked glazing',()=>{
 const clear=layout.glazingSpec('clear-leaf');
 const smoked=layout.glazingSpec('smoked');
 assert.ok(clear.opacity<smoked.opacity && clear.opacity<=.35);
 assert.ok(clear.roughness<.25 && clear.depthWrite===false);
});
test('framing includes off-center landmark rays without moving the eye',()=>{
 const lens=layout.frameLandmarks([0,0,0],[0,0,10],34,1.5,[[-7,0,10],[3,0,10]]);
 assert.ok(lens.fov>34);
 assert.ok(lens.target[0]<0);
});
test('entry run keeps its landing low and puts risers toward the approach',()=>{
 const p=layout.entryRun({door:30,runEnd:55,threshold:0,arrival:-1.6});
 assert.equal(p.landing.top,-.15);
 assert.equal(p.landing.end-p.landing.start,8);
 assert.equal(p.steps.at(-1).end,55);
 assert.ok(p.steps.every((s,i)=>s.top<(i?p.steps[i-1].top:p.walk.endTop)));
 assert.ok(p.steps.every((s,i)=>s.start===(i?p.steps[i-1].end:p.walk.end)));
});
test('a reviewed unequal sash overrides the facade default without altering the aperture',()=>{
 assert.deepEqual(layout.railStations([0,.17,.43,1]),[0,.17,.43,1]);
 assert.throws(()=>layout.railStations([0,.5,.25,1]), /rail stations/);
});
test('three stacked sections use two interior rails and two perimeter rails',()=>{
 assert.deepEqual(layout.railStations('three-stack'),[0,1/3,2/3,1]);
});
const cut = (id, startIn, widthIn) => ({id,startIn,widthIn,kind:'window',source:'FPG LINE '+id,sillIn:20,headIn:90});
const fact = (id,span) => ({id,span,kind:'window',height:[.2,.8],photos:['a','b']});
const wall = (...openings) => ({length:40,label:'example',openings,complete:true,clear:[]});
test('a remote photo fact cannot steal the surveyed sash from an overlapping fact',()=>{
 const result=resolveOpenings([cut('A',400,34)],wall(fact('left',[.2,.3]),fact('right',[.82,.92])),40);
 assert.equal(result[0].factId,'right');
});
test('a continuous assembly uses touching plan spans, not the photographed span',()=>{
 const result=resolveOpenings([cut('A',200,34),cut('B',234,34),cut('C',280,30)],
   wall({...fact('P',[.38,.65]),identity:'bank'}),40,{bank:{continuous:true}});
 assert.deepEqual(result.map(p=>[p.startIn,p.widthIn]),[[200,68],[280,30]]); // the non-touching measured cut also survives
});
test('two confirming photos may identify a nearby cut but never set its dimensions',()=>{
 const result=resolveOpenings([cut('A',200,34)],wall(fact('P',[.32,.39])),40,10);
 assert.deepEqual(result.map(p=>[p.id,p.startIn,p.widthIn]),[['A',200,34]]);
});
test('photo-only facts do not cut a wall',()=>{
 assert.deepEqual(resolveOpenings([],wall(fact('P',[.2,.3])),40,10),[]);
});
test('corroborated landmark opening uses the measured reference width, not photo stations',()=>{
 const door={...cut('D',240,36),kind:'entry'};
 const p={...fact('P',[.2,.24]),identity:'slit'};
 const evidence={stationIn:118.2,edge:'start',widthRatio:.46,referenceId:'D',photos:['a','b']};
 const [slit]=resolveOpenings([door],wall(p,{...fact('Q',[.49,.6]),kind:'door'}),40,{slit:{landmark:evidence}});
 assert.deepEqual([slit.source,slit.startIn,slit.widthIn,slit.planIds],['photo-landmark',118.2,16,[]]);
 for(const landmark of [{...evidence,photos:['a','a']},{...evidence,stationIn:235}])
  assert.equal(resolveOpenings([door],wall(p),40,{slit:{landmark}}).some(o=>o.factId==='P'),false);
});
test('an opening can abut the start of a wall at the adjacent volume corner',()=>{
 const d={...cut('D',240,36),kind:'entry'};
 const p={...fact('P',[.2,.24]),identity:'slit'};
 const e={anchor:'adjacent-volume-corner',endpoint:'start',edge:'start',widthRatio:20/36,referenceId:'D',photos:['a','b']};
 const o=resolveOpenings([d],wall(p,{...fact('Q',[.49,.6]),kind:'door'}),40,{slit:{landmark:e}})[0];
 assert.deepEqual([o.id,o.startIn,o.widthIn],['P',0,20]);
});
test('a photo marked clear cannot erase an as-built cut',()=>{
 const measured=[cut('A',200,34)];
 assert.deepEqual(resolveOpenings(measured,{...wall(),clear:[[0,1]]},40),measured);
});
test('an occluded measured opening survives',()=>{
 const measured=[cut('A',200,34)];
 assert.deepEqual(resolveOpenings(measured,{...wall(),complete:false},40,10),measured);
});
