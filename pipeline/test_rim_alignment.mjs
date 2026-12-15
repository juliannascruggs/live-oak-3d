import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

const outline=[[0,0],[20,0],[20,16],[0,16]], src='permit wall and floor face';
function probe(offset){
 const house={floors:[{level:0,z:0,ceiling:9,outline,outline_src:src,walls:[]},
   {level:1,z:10,ceiling:9,outline,walls:[{a:[0,.25+offset],b:[20,.25+offset],t:.5,id:'outer',exterior:true,src}]}],
   story_bands:[{level:1,bottom:9,top:10,src,align_wall_faces:true,sections:[{poly:outline}]}]};
 const root=buildHouse(T,{house});root.updateMatrixWorld(true);
 const rays=[9.5,10.5].map(y=>new T.Raycaster(new T.Vector3(10,y,2),new T.Vector3(0,0,-1),0,4)
   .intersectObject(root.getObjectByName('floor1'),true)[0].point.z);
 return Math.abs(rays[0]-rays[1]);
}

test('a sub-inch registered rim discrepancy does not show as a shelf at a witnessed wall face',()=>{
 assert.ok(probe(.06)<.25/12,'story band and wall face differ by more than ¼ inch');
 assert.ok(probe(.5)>.25,'out-of-tolerance geometry is not silently pulled over to a different wall');
});
