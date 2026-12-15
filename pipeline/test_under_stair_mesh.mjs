import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse as editor} from '../app/data/build.js';
import {buildHouse as pipeline} from './build.js';

for(const [name,buildHouse] of Object.entries({editor,pipeline})){
  test(`${name}: only the witnessed wall span stops below the stair`,()=>{
    const wall={a:[0,5],b:[10,5],id:'partition',t:.5,src:'pdf:p1:fill'};
    function scan(clip){
      const scene=buildHouse(T,{house:{floors:[{level:0,z:0,ceiling:9,outline:[[0,0],[12,0],[12,10],[0,10]],
        walls:[{...wall,under_stair:clip}]}]}});
      scene.updateMatrixWorld(true);
      const walls=scene.getObjectByName('floor0').children.filter(m=>m.userData.wall===wall.id);
      return [2,5,8].map(x=>new T.Raycaster(new T.Vector3(x,12,-5),new T.Vector3(0,-1,0))
        .intersectObjects(walls)[0]?.point.y.toFixed(5)).map(Number);
    }
    assert.deepEqual(scan(),[9,9,9]); // Deliberately restore the full-height wall.
    assert.deepEqual(scan([{start:4,end:6,top:4.5,src:'pdf:p1,p2:crossing'}]),[9,4.5,9]);
  });
}
