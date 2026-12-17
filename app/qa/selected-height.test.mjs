import test from 'node:test';
import assert from 'node:assert/strict';
import {selectedRequest} from '../selected-request.js';
const subject={names:['Test cabinet'],categories:['cabinet']};
for(const [text,kind,size,dir] of [['move it up 6 inches','move',6,'up'],['raise this 1 foot','move',12,'up'],['lower it 3 inches','move',3,'down'],['put it on the counter','height',undefined,'counter'],['set it 36 inches off the floor','height',36,'floor']])test(text,()=>{const c=selectedRequest(text,{},subject);assert.deepEqual([c?.target,c?.kind,c?.size,c?.dir],['selected',kind,size,dir]);});
