import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

const three = new URL('../build/node_modules/three/build/three.module.js', import.meta.url);
const src = readFileSync(new URL('../app/qa/overlap_check.js', import.meta.url), 'utf8')
  .replace("from 'three'", `from ${JSON.stringify(three.href)}`);
const {check} = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);
const scenes = new URL('../app/data/scenes/', import.meta.url);
const wallKinds = new Set(['wall','exterior-shell','upper-shell','story-band','roof-wall']);
const filter = m => wallKinds.has(m.userData.kind);
const identify = m => `${m.parent.name}/${m.name || m.userData.kind}:${m.userData.wallId ?? m.userData.src}`;
for (const dir of readdirSync(scenes, {withFileTypes:true}).filter(d=>d.isDirectory())) {
  const read = name => JSON.parse(readFileSync(new URL(`${dir.name}/${name}.json`,scenes),'utf8'));
  test(`${dir.name}: one owner per same-facing wall patch`, () => {
    const root = buildHouse(T,{house:read('house'),facades:read('facades'),site:read('site')},{site:false});
    const report = check(root,{planeIn:.1,filter,identify,limit:12});
    assert.equal(report.conflicts,0,JSON.stringify(report));
    const wall = root.getObjectByName('floor0').children.find(m=>m.userData.kind==='wall');
    wall.parent.add(wall.clone());
    assert.ok(check(root,{planeIn:.1,filter}).conflicts>0,'must detect a reintroduced duplicate');
  });
}
