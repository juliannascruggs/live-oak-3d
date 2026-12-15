import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse, PALETTE} from '../app/data/build.js';
import {addMeasuredSite} from '../app/site-terrain.js';

const saved = name => JSON.parse(readFileSync(new URL(`../app/data/scenes/4513-hank-ave/${name}.json`, import.meta.url)));

test('survey guides retain their geometry but are opt-in', () => {
  const scene = new T.Group(), site = saved('site');
  addMeasuredSite(T,scene,site);
  const line = scene.getObjectByName('Mapped property line');
  assert.ok(line.geometry.attributes.position.count > 500);
  assert.equal(line.visible, false);
  assert.equal(line.material.depthTest, true);
});

test('permit awning pans and eave fascia are visually distinct, not one solid gray material', () => {
  const house = saved('house'), root = buildHouse(T,{house});
  const facets = house.roof_facets.filter(f=>f.material==='awning_metal');
  assert.equal(facets.length,5);
  for (const f of facets) {
    const mesh=root.getObjectByName(f.name);
    const groups=mesh.geometry.groups;
    assert.equal(new Set(groups.map(g=>mesh.material[g.materialIndex].color.getHex())).size,2,f.name);
    assert.ok(mesh.material[0].roughness>.65,'non-reflective metal');
    const seams=root.getObjectsByProperty('name',f.name+' panel seam');
    assert.ok(seams.length>=3,f.name+' missing standing seams');
    assert.ok(seams.every(m=>m.userData.src.includes('A3')));
    assert.ok(f.thickness<=.25||f.src.includes('fascia'),f.name+' unsupported thickness');
  }
});

test('registered rim floor finish is confined to the top, not exposed slab edges', () => {
  const house=saved('house'), roof=buildHouse(T,{house});
  const floor=roof.getObjectByName('floor1');
  for(const mesh of floor.children.filter(m=>m.userData.kind==='floor')){
    const materials=Array.isArray(mesh.material)?mesh.material:[mesh.material];
    for(const g of mesh.geometry.groups.filter(g=>g.materialIndex===1)) {
      assert.notEqual(materials[g.materialIndex]?.color.getHexString(),PALETTE.floor.slice(1),mesh.userData.roomId);
      assert.ok(materials[g.materialIndex],mesh.userData.roomId);
    }
  }
});
