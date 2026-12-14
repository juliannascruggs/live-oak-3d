import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Box3, Vector3} from '../../build/node_modules/three/build/three.module.js';
import {parseObjectEdit, resolveObjectEdit} from '../ace-edits.js';
const box=(a,b)=>new Box3(new Vector3(...a),new Vector3(...b));
for(const offset of [0,40])test(`descriptive removal, rotated compass and ambiguity (${offset})`,()=>{
 const b=(a,c)=>box([a[0]+offset,...a.slice(1)],[c[0]+offset,...c.slice(1)]);
 const row=(name,categories,a,c)=>({name,categories,level:1,box:b(a,c)});
 const desk=row('Work surface',['desk'],[-3,10,2],[1,13,4]);
 const cabinet=row('Blocky built-in',['cabinet'],[7,10,7],[9,16,9]);
 const window={...row('Sash',['window'],[-2.7,14,1],[-2.5,19,5]),side:'south'};
 const other={...row('Sash',['window'],[6,17,9],[10,20,9.2]),side:'east'};
 const shell=b([-2.8,10,0],[-2.3,14,10]);shell.side='south';
 const rooms=[{name:'primary bedroom',level:1,poly:[[-2,0],[10,0],[10,10],[-2,10]].map(([x,z])=>[x+offset,z])}];
 const resolve=(s,items=[cabinet,desk,window,other])=>resolveObjectEdit(parseObjectEdit(s,{}),items,rooms,[[],[shell]],()=>10);
 for(const text of ["There's a random cabinet floating through the exterior wall under one of the windows in the primary bedroom. Get rid of it.", 'the cabinet is under the primary bedroom window - on the south facing wall', 'Remove the cupboard sticking through the south wall in the master bedroom', 'Please delete the cabinet beneath the south-facing window in the main bedroom', 'Could you take out the cabinet below the primary bedroom window on the south wall?', 'Get rid of the boxy cabinet poking out through the exterior wall upstairs']) assert.deepEqual(resolve(text),[desk],text);
 assert.deepEqual(resolve('Remove the blocky built-in'),[cabinet]);
 assert.deepEqual(resolve('Remove the cabinet under the south wall window in the primary bedroom',[cabinet,other]),[]);
});
