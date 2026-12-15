import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../build/node_modules/three/build/three.module.js';
import {applyPhotoFinishes, generatedFinishTargets} from '../photo-finish.js';

test('exterior application changes only the exterior slot and never mutates a shared material',()=>{
 const root=new T.Group(), floor=new T.Group(); floor.name='floor0';root.add(floor);
 const neutral=new T.MeshStandardMaterial({color:'#dddddd'});
 const wall=new T.Mesh(new T.BoxGeometry(),Array(6).fill(neutral));
 wall.userData={kind:'wall',exterior:true,outerFace:2}; floor.add(wall);
 const position=wall.geometry.attributes.position.array.slice();
 const table={version:1,finishes:{'exterior.walls':{color:'#234567',family:'paint'}}};
 assert.deepEqual(applyPhotoFinishes(root,table,generatedFinishTargets),{'exterior.walls':1});
 assert.equal(wall.material[2].color.getHexString(),'234567');
 assert.equal(wall.material[0],neutral);
 assert.equal(neutral.color.getHexString(),'dddddd');
 assert.deepEqual(wall.geometry.attributes.position.array,position);
});
