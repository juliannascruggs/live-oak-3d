import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

const hank = () => JSON.parse(readFileSync(new URL('../app/data/scenes/4513-hank-ave/house.json', import.meta.url)));
function canopyChecks(house) {
  const model = buildHouse(T,{house}); model.updateMatrixWorld(true);
  const roof = model.getObjectByName('roof');
  const walls = model.getObjectByName('floor0').children.filter(o=>o.userData.kind==='wall');
  return house.roof_facets.filter(f=>f.name.includes('lower canopy')).map(f=>{
    const mesh=roof.getObjectByName(f.name);
    const v=f.vertices.map(([x,y,z])=>roof.localToWorld(new T.Vector3(x,y,z)));
    const [a,b]=v.sort((a,b)=>b.y-a.y);
    const p=a.clone().lerp(b,.5), low=v[2].clone().lerp(v[3],.5);
    const d=p.clone().sub(low).setY(0).normalize();
    // From the underside of the high edge, shoot a short ray across the
    // ledger-to-wall joint; a canopy hanging above the plate cannot pass.
    const thickness=f.thickness??0;
    const contacts=[.15,.325,.5,.675,.85].map(fraction=>{
      const station=a.clone().lerp(b,fraction).addScaledVector(d,-.05).add(new T.Vector3(0,-thickness+.015,0));
      const ray=new T.Raycaster(station,d,0,.17);
      return ray.intersectObjects(walls).length>0;
    });
    const attached=contacts.filter(Boolean).length;
    const sampleMask=contacts.map(Number).join('');
    const closed=mesh && mesh.geometry.attributes.position.count===2*f.vertices.length
      && mesh.geometry.index.count===12*f.vertices.length-12;
    return {name:f.name,closed:!!closed,attached,sampleMask};
  });
}
test('each sourced Hank canopy is closed and attached at multiple stations',t=>{
  const h=hank(); const rows=canopyChecks(h);
  assert.equal(rows.length,3);
  // Non-contact at a cantilevered end is reported, not treated as full
  // contact. The middle and at least three of five stations must be seated.
  assert.ok(rows.every(r=>r.closed&&r.attached>=3&&r.sampleMask[2]==='1'),JSON.stringify(rows));
  t.diagnostic(JSON.stringify(rows));
  for(const f of h.roof_facets.filter(f=>f.name.includes('lower canopy')))for(const v of f.vertices)v[2]+=.25;
  assert.ok(canopyChecks(h).every(r=>r.attached===0),'a three-inch lift must separate each ledger from the wall');
});
