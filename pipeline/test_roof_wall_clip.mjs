import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

function pokes(house){
  const root=buildHouse(T,{house}); root.updateMatrixWorld(true);
  const skins=root.getObjectByName('roof').children.filter(o=>o.userData.kind==='roof');
  const wall=root.getObjectByName('floor1').children.filter(o=>o.userData.kind==='wall');
  const ray=new T.Raycaster(); let n=0; const ids=new Set();
  for(const o of wall){
    const p=o.geometry.attributes.position;
    const index=o.geometry.index, count=index?.count??p.count;
    for(let i=0;i<count;i+=3){
      const tri=[0,1,2].map(j=>o.localToWorld(new T.Vector3().fromBufferAttribute(p,index?index.getX(i+j):i+j)));
      const center=tri[0].clone().add(tri[1]).add(tri[2]).divideScalar(3);
      // Probe on the triangle side of a shared tier edge, not numerically on it.
      for(const a of [center,...tri.map(v=>v.clone().lerp(center,.001))]){
        ray.set(new T.Vector3(a.x,100,a.z),new T.Vector3(0,-1,0));
        const hits=ray.intersectObjects(skins).filter(h=>h.point.y>=house.floors[1].z-1e-4);
        if(hits.length&&a.y>hits[0].point.y-.002){n++;ids.add(o.userData.renderWallId);}
      }
    }
  }
  if(n&&process.env.DEBUG_ROOF)console.log(n,[...ids]);
  return n;
}
const scene=new URL('../app/data/scenes/4513-hank-ave/house.json',import.meta.url);
test('Hank wall mesh ends beneath installed upper roof; restoring box walls reintroduces pokes',()=>{
  const h=JSON.parse(readFileSync(scene,'utf8'));
  assert.equal(pokes(h),0);
  for(const w of h.floors[1].walls)delete w.roof_clip;
  assert.ok(pokes(h)>0);
});
