import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';
import {addMeasuredSite, measuredTerrain, terrainHeight} from '../app/site-terrain.js';

const load=(id,key)=>JSON.parse(readFileSync(new URL(`../app/data/scenes/${id}/${key}.json`,import.meta.url)));
for(const id of ['4700-banister-ln','803-herndon-ln'])test(`${id} has supported grade and finished roof edges`,()=>{
 const house=load(id,'house'),site=load(id,'site');
 const dem=measuredTerrain(site);
 const root=buildHouse(T,{house,site},{site:false,terrain:dem});addMeasuredSite(T,root,site,dem);root.updateMatrixWorld(true);
 for(const pad of [site.foundation,...site.grade_pads??[]]){
   for(const [i,a] of pad.perimeter.entries()){
     const b=pad.perimeter[(i+1)%pad.perimeter.length];
     for(let j=0;j<=16;j++){
       const x=a[0]+(b[0]-a[0])*j/16,y=a[1]+(b[1]-a[1])*j/16;
       assert.ok(terrainHeight(dem,x,y)<=pad.top_ft-.5+1e-5,'grade crosses a modeled footprint edge');
     }
   }
 }
 const terrain=root.getObjectByName('LiDAR terrain'),base=root.getObjectByName('Terrain-contact foundation preview');
 assert.ok(base);
 const ray=new T.Raycaster(),down=new T.Vector3(0,-1,0), pos=base.geometry.attributes.position;
 let exposure=0;
 for(let i=0;i<pos.count;i+=2){
   const a=base.localToWorld(new T.Vector3().fromBufferAttribute(pos,i));
   const b=base.localToWorld(new T.Vector3().fromBufferAttribute(pos,(i+2)%pos.count));
   for(const t of [0,.37,.7]){
     const p=a.clone().lerp(b,t);ray.set(new T.Vector3(p.x,100,p.z),down);
     const grade=ray.intersectObject(terrain)[0].point.y;
     assert.ok(Math.abs(grade-p.y)<1e-4);assert.ok(grade<=house.floors[0].z-.5+1e-4);
     exposure=Math.max(exposure,house.floors[0].z-grade);
   }
 }
 assert.ok(exposure>.75,'downhill foundation remains exposed');
 assert.ok(root.getObjectByName('Permit fascia'));
 if(id==='4700-banister-ln'){
  // The former pale stripes were upper partition ends extending beyond the verified roof/wall perimeter.
  const level=root.getObjectByName('floor1');
  assert.ok(!level.children.some(m=>m.userData.wall==='w1_35'&&new T.Box3().setFromObject(m).min.x<-36));
 }
});
