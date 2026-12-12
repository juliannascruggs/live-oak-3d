import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import plan from '../plan-data.js';

test('every opening carries explicit vertical provenance and respects its wall height',()=>{
 for(const [i,f] of plan.floors.entries())for(const rows of Object.values(f.openings))for(const o of rows){
  assert.ok(['elevation','datum'].includes(o.heightSource?.method),o.id);
  assert.ok(o.heightSource.evidence,o.id);
  assert.ok(o.sillIn>=0 && o.headIn>o.sillIn && o.headIn<=[120,112][i],o.id);
 }
});
test('east permit sashes use sheet picks in facade order, not styling dimensions',()=>{
 const rows=plan.floors[1].openings[2];
 assert.equal(rows.length,3);
 for(const o of rows){assert.equal(o.heightSource?.method,'elevation'); assert.ok(o.headIn>=95&&o.headIn<=98);assert.ok(o.sillIn<=5);}
 assert.doesNotMatch(fs.readFileSync(new URL('../model.js',import.meta.url),'utf8'),/treatment\.heights/);
});
