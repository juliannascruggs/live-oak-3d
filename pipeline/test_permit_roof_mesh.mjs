import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse as editor} from '../app/data/build.js';
import {buildHouse as generated} from './build.js';

const src='test: roof plan and elevation';
const floor={level:0,z:0,ceiling:10,outline:[[0,0],[8,0],[8,6],[0,6]],walls:[],openings:[]};
const roof_facets=[{vertices:[[0,0,10],[8,0,10],[8,3,13],[0,3,13]],src},
                   {vertices:[[0,3,13],[8,3,13],[8,6,10],[0,6,10]],src}];
const roof_walls=[{vertices:[[0,0,10],[0,3,10],[0,3,13],[0,0,10]],src,name:'Gable closure'}];
for (const buildHouse of [editor,generated]) test('roof skin and gable contact in world-space ray tests',()=>{
  function generate(walls){
    const root=buildHouse(T,{house:{floors:[floor],roof_facets,roof_walls:walls}});
    root.updateMatrixWorld(true);return root.getObjectByName('roof');
  }
  function contacts(group){
    for(const y of [.13,1.2,2.9]){
      const wall=new T.Raycaster(new T.Vector3(-1,10+y-.015,-y),new T.Vector3(1,0,0),0,1.1);
      const roof=new T.Raycaster(new T.Vector3(.006,18,-y),new T.Vector3(0,-1,0),0,8);
      if(!wall.intersectObject(group,true).some(i=>i.object.userData.kind==='roof-wall'))return false;
      const top=roof.intersectObject(group,true)[0];
      if(!top||Math.abs(top.point.y-(10+y))>1/12)return false;
    }
    return true;
  }
  assert.ok(contacts(generate(roof_walls)));
  const broken=[{...roof_walls[0],vertices:[[0,0,10],[0,3,10],[0,3,12.5],[0,0,10]]}];
  assert.ok(!contacts(generate(broken)));
});
