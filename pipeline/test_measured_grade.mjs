import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {addMeasuredSite, terrainHeight} from '../app/site-terrain.js';

const dem={grid_size:[15,15],cell_ft:[1,1],src:'survey fixture',vertices:[],triangles:[]};
for(let i=0;i<15;i++)for(let j=0;j<15;j++){
  dem.vertices.push([j,14-i,j*.49-2]);
  const k=i*15+j;
  if(i<14&&j<14)dem.triangles.push([k,k+15,k+1],[k+1,k+15,k+16]);
}
const ring=[[2.1,4],[7.9,5.3],[7.1,8],[2.1,8]];
const site={terrain:dem,lot:[[0,0],[14,0],[14,14],[0,14]],foundation:{perimeter:ring.map(p=>[...p,terrainHeight(dem,...p)]),top_ft:0,src:'permit slab'}};

test('upslope terrain is cut below the slab; downhill grade and distant DEM remain unchanged',()=>{
  const before=JSON.stringify(site), group=new T.Group();
  addMeasuredSite(T,group,site);
  const terrain=group.getObjectByName('LiDAR terrain');
  const ray=new T.Raycaster(), down=new T.Vector3(0,0,-1);
  const z=([x,y])=>{ray.set(new T.Vector3(x,y,10),down);return ray.intersectObject(terrain)[0].point.z;};
  for(const [i,a] of ring.entries()){
    const b=ring[(i+1)%ring.length];
    for(let j=0;j<=100;j++)assert.ok(z(a.map((v,k)=>v+(b[k]-v)*j/100))<=-.5+1e-6,'terrain must clear the wall');
  }
  assert.ok(Math.abs(z(ring[0])-terrainHeight(dem,...ring[0]))<1e-6);
  assert.ok(Math.abs(z([13,8])-terrainHeight(dem,13,8))<1e-6);
  assert.equal(JSON.stringify(site),before,'do not overwrite the source DEM');
});

test('foundation extends from the unchanged slab to the exact rendered grade along a slanted face',()=>{
  const group=new T.Group(); addMeasuredSite(T,group,site);
  const ground=group.getObjectByName('LiDAR terrain'), stem=group.getObjectByName('Terrain-contact foundation preview');
  const p=stem.geometry.attributes.position, ray=new T.Raycaster(), down=new T.Vector3(0,0,-1);
  for(let i=0;i<p.count;i+=2){
    const a=new T.Vector3().fromBufferAttribute(p,i),b=new T.Vector3().fromBufferAttribute(p,(i+2)%p.count);
    assert.equal(p.getZ(i+1),0);
    for(const t of [0,.31,.68]){
      const v=a.clone().lerp(b,t); ray.set(new T.Vector3(v.x,v.y,10),down);
      assert.ok(Math.abs(v.z-ray.intersectObject(ground)[0].point.z)<1e-5,'foundation must touch grade between mesh vertices');
    }
  }
});
