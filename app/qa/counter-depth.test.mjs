import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
globalThis.document={createElement:()=>({getContext:()=>({fillRect(){}})})};
const {cabinetGeometry}=await import('../design-surfaces.js');
const part=(role,z,depth)=>({m:new T.Mesh(),axis:'z',vertical:'y',role,pos:new T.Vector3(0,1,z),size:new T.Vector3(3,2,depth),scale:new T.Vector3(1,1,1)});
const edges=p=>[p.m.position.z-p.size.z*p.m.scale.z/2,p.m.position.z+p.size.z*p.m.scale.z/2];
test('four inches shallower preserves rear wall and the original countertop overhang',()=>{
 const body=part('body',-20,2), top=part('top',-19.9375,2.125), run={parts:[body,top],d:24,h:24,backAnchored:true};
 cabinetGeometry(run,{d:20});
 assert.ok(Math.abs(edges(body)[0]+21)<1e-8,'cabinet back left the wall');
 assert.ok(Math.abs(edges(top)[0]+21)<1e-8,'counter back left the wall');
 assert.ok(Math.abs(edges(top)[1]-edges(body)[1]-.125)<1e-8,'overhang changed');
 cabinetGeometry(run,{d:20});
 assert.ok(Math.abs(edges(top)[1]-(-21+20/12+.125))<1e-8,'saved depth is not idempotent');
});
