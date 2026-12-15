import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';
import {addMeasuredSite, measuredTerrain} from '../app/site-terrain.js';

const ring = x=>[[x,1],[x+10,1],[x+10,11],[x,11]];
const floors = [[0,'A',0,2,1],[1,'A',1,12,1],[2,'B',0,4,21]].map(([level,building,story,z,x])=>({
 level,building,story,z,ceiling:9,outline:ring(x),outline_src:'fixture',walls:[],
 ...(story?{registration_src:'fixture'}:{})
}));
const terrain={src:'fixture',grid_size:[2,2],cell_ft:[40,40],vertices:[[0,40,0],[40,40,0],[0,0,0],[40,0,0]],triangles:[[0,2,1],[1,2,3]]};
const site={terrain,lot:[[0,0],[40,0],[40,40],[0,40]],lot_src:'fixture',foundations:floors.filter(f=>!f.story).map(f=>({building:f.building,top_ft:f.z,src:'fixture',perimeter:f.outline}))};

test('two buildings share terrain but not stories or foundation levels',()=>{
 const root=buildHouse(T,{house:{floors},site},{site:false});
 assert.equal(measuredTerrain(site),terrain);
 addMeasuredSite(T,root,site);root.updateMatrixWorld(true);
 const bases=root.children.filter(o=>o.userData.kind==='foundation');
 assert.deepEqual(bases.map(o=>o.userData.building),['A','B']);
 const dem=root.getObjectByName('LiDAR terrain');
 const ray=new T.Raycaster(),down=new T.Vector3(0,-1,0);
 function gap(base){
   const pos=base.geometry.attributes.position;
   let max=0;
   for(let i=0;i<pos.count;i+=2){
     const a=base.localToWorld(new T.Vector3().fromBufferAttribute(pos,i));
     const b=base.localToWorld(new T.Vector3().fromBufferAttribute(pos,(i+2)%pos.count));
     const p=a.lerp(b,.4);ray.set(new T.Vector3(p.x,20,p.z),down);
     max=Math.max(max,Math.abs(p.y-ray.intersectObject(dem)[0].point.y));
   }
   return max;
 }
 assert.deepEqual(bases.map(b=>Math.round(new T.Box3().setFromObject(b).max.y)),[2,4]);
 assert.ok(bases.every(b=>gap(b)<.01));
 bases[1].position.z+=.5;root.updateMatrixWorld(true);
 assert.ok(gap(bases[1])>.49&&gap(bases[0])<.01);
 assert.ok(root.getObjectByName('floor1').children.some(o=>o.userData.kind==='story-band'));
 assert.ok(!root.getObjectByName('floor2').children.some(o=>o.userData.kind==='story-band'));
});
