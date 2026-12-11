import test from 'node:test';
import assert from 'node:assert/strict';
import {resolveOpenings} from '../opening-layout.js';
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
 assert.deepEqual(result.map(p=>[p.startIn,p.widthIn]),[[200,68]]);
});
test('two confirming photos may identify a nearby cut but never set its dimensions',()=>{
 const result=resolveOpenings([cut('A',200,34)],wall(fact('P',[.32,.39])),40,10);
 assert.deepEqual(result.map(p=>[p.id,p.startIn,p.widthIn]),[['A',200,34]]);
});
test('photo-only facts do not cut a wall',()=>{
 assert.deepEqual(resolveOpenings([],wall(fact('P',[.2,.3])),40,10),[]);
});
test('an occluded measured opening survives',()=>{
 const measured=[cut('A',200,34)];
 assert.deepEqual(resolveOpenings(measured,{...wall(),complete:false},40,10),measured);
});
