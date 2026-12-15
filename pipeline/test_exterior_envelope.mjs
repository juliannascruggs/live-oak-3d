import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';
import {scanShell} from '../app/qa/shell-sightlines.js';
import {shellLocations} from '../app/qa/shell-locations.js';

const src='pdf:p4:conditioned perimeter';
const outline=[[0,0],[12,0],[12,10],[0,10]];
const wall=(id,a,b,exterior=true)=>({id,a,b,t:.5,exterior,src});
function fixture() {
  const f={level:0,z:0,ceiling:8,outline,outline_src:src,walls:[
    wall('front',[0,.25],[7,.25]),wall('entry',[7,0],[10,0]),wall('partition',[1,5],[11,5],false)],openings:[
    {id:'win',wall:'front',kind:'window',at:1,width:3,sill:2,head:6,src},
    {id:'entry',wall:'entry',kind:'door',at:0,width:3,sill:0,head:7,src}]};
  return {source:'test.pdf',floors:[f,{...f,level:1,z:9,datum_src:src,registration_src:src,
    walls:[wall('front',[0,.25],[12,.25]),wall('partition',[1,5],[11,5],false)],openings:[]}]};
}
function shoot(root,origin,direction){
  root.updateMatrixWorld(true);
  return new T.Raycaster(new T.Vector3(...origin),new T.Vector3(...direction)).intersectObject(root,true)[0]?.object.userData;
}

test('ring bridges a dropped side but does not mask a source-backed window or door',()=>{
  const h=fixture(),root=buildHouse(T,{house:h});
  assert.equal(shoot(root,[6,4,5],[0,0,-1])?.kind,'exterior-shell');
  assert.equal(shoot(root,[2.5,4,5],[0,0,-1])?.openingId,'win');
  assert.equal(shoot(root,[8.5,4,5],[0,0,-1])?.kind,'exterior-door');
  assert.equal(shoot(root,[6,8.5,5],[0,0,-1])?.kind,'story-band');
  assert.equal(root.userData.envelope.roof,'unverified-flat-cap');
  const scan=r=>scanShell(T,r,{locate:shellLocations(h)});
  const report=scan(root);
  assert.equal(report.leaks,0,JSON.stringify(report.byMesh));
  const baseline=scan(buildHouse(T,{house:h},{shellBaseline:true}));
  assert.ok(baseline.leaks>0);
  assert.equal(baseline.byLocation.reduce((sum,row)=>sum+row.count,0),baseline.leaks);
  const rim=root.getObjectByName('floor1').children.filter(m=>m.userData.kind==='story-band');
  assert.ok(rim.length);
  for(const m of rim)m.position.z+=.5/12;
  assert.notEqual(shoot(root,[6,8+.25/12,5],[0,0,-1])?.kind,'story-band');
});

test('verified roof underside closes the upper gable without a guessed roof',()=>{
  const h=fixture();
  h.roof_facets=[{vertices:[[0,0,17],[6,0,21],[6,10,21],[0,10,17]],src,thickness:.15},
    {vertices:[[6,0,21],[12,0,17],[12,10,17],[6,10,21]],src,thickness:.15}];
  const root=buildHouse(T,{house:h});
  assert.equal(shoot(root,[6,19,5],[0,0,-1])?.kind,'upper-shell');
  assert.equal(shoot(root,[6,21.2,5],[0,0,-1]),undefined);
});
