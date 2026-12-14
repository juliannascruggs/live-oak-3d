import assert from 'node:assert/strict';
import * as T from 'three';
import {addRenderDetail} from '../render-detail.js';
const model=new T.Group(), room=new T.Group(), releases=[];model.add(room);
room.rotation.y=.6;
function mesh(name,size,at,recipe){
 const n=new T.Mesh(new T.BoxGeometry(...size),new T.MeshStandardMaterial());
 n.name=name;n.position.set(...at);n.userData={src:'Test measured plan',renderFixture:recipe};room.add(n);return n;
}
const tub=mesh('Tub sample',[5,1.8,2.6],[0,.9,0],{kind:'tub'});
const sink=mesh('Sink sample',[2,.1,1.4],[0,3.05,4],{kind:'sink'});
const can=mesh('Light sample',[.4,.04,.4],[0,8.9,4],{kind:'downlight'});
addRenderDetail(model,releases);model.updateMatrixWorld(true);
assert(tub.getObjectByName('Ceramic bath shell'),'Missing hollow tub');
assert(sink.getObjectByName('Gooseneck spout'),'Missing sink faucet');
assert(can.getObjectByName('Warm diffuser')?.userData.renderLamp,'Missing light emitter');
for(const [where,down] of [[tub,2.5],[sink,2.5]]){
 const origin=where.localToWorld(new T.Vector3(.18,down,0));
 const hit=new T.Raycaster(origin,new T.Vector3(0,-1,0)).intersectObject(where,true)[0];
 assert(hit && hit.point.y<where.position.y+.12,`${where.name} still has a solid top`);
}
const count=model.getObjectsByProperty('name','Gooseneck spout').length;
assert.equal(count,1,'Do not instantiate anonymous proxies');
for(const r of releases)r.dispose();
console.log('PASS fixture profiles in a rotated model, hollow center rays and sourced emitter');
