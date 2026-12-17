import test from 'node:test';
import assert from 'node:assert/strict';
import {loadCatalog, frontPrice} from '../cabinet-catalog.js';

const cat = await loadCatalog();

test('ideas default to the sourced trends; descriptions rank walnut and steel; classics are opt-in', async () => {
  const {rankIdeas} = await import('../kitchen-ideas.js');
  const ideas = rankIdeas('');
  assert.ok(ideas.length >= 12);
  for (const idea of ideas) {
    assert.ok(idea.source_urls.length >= 2);
    assert.ok(idea.reference_images.filter(i => i.width_px > 0 && i.height_px > 0).length >= 2);
  }
  const best = rankIdeas('warm moody walnut and steel')[0];
  assert.match(best.materials.fronts, /walnut/i);
  assert.match(best.materials.counter, /stainless/i);
  assert.equal(rankIdeas('white shaker')[0].id, 'white-shaker');
  assert.equal(rankIdeas('farmhouse')[0].id, 'farmhouse');
});

test('every catalog price includes exact order size, supplier, source, and observed date', async () => {
  const {materialCatalog} = await import('../kitchen-ideas.js');
  const products = materialCatalog(cat);
  assert.ok(products.filter(x => x.trend).length >= 25);
  for (const product of products) for (const row of product.rows.filter(r => r.usd != null)) {
    for (const key of ['size', 'seen', 'url']) assert.ok(row[key], `${product.label}: missing ${key}`);
    assert.ok(product.supplier);
  }
  assert.equal(cat.lines['trend-nogsta-stainless-steel'].system, 'ikea');
  assert.equal(frontPrice(cat.lines['trend-nogsta-stainless-steel'], {kind:'door',w:36,h:30}), null);
});

test('shopping specs exact SEKTION kits, packs and a front-mounted valet insert without stray hinges', async () => {
  const {specHardware} = await import('../kitchen-hardware.js');
  const s = {system:'ikea', rows_:{base:{fr:{h:30,d:24},mods:[{w:24,cfg:'d3'},{w:15,cfg:'doors'},{w:18,cfg:'doors',acc:'trash'}]}}};
  const {rows, warnings} = specHardware(s);
  assert.deepEqual(rows.map(r => [r.sku,r.qty,r.each]), [['802.656.66',3,50],['805.248.82',1,16],['4WCSC-1835DM-2',1,449.99]]);
  assert.deepEqual(warnings, []);
  const shallow = specHardware({...s,rows_:{base:{...s.rows_.base,fr:{h:30,d:14.75}}}});
  assert.ok(!shallow.rows.some(r => /^4WCSC/.test(r.sku) && r.qty != null));
  assert.ok(shallow.warnings.some(x => /trash/i.test(x)));
});

test('pantry leaves size hinges by each door and combine packs across the run', async () => {
  const {specHardware} = await import('../kitchen-hardware.js');
  const mods = [{w:30,cfg:'doors'}];
  assert.deepEqual(specHardware({system:'ikea',rows_:{tall:{fr:{h:80,d:24},mods}}}).rows.map(r => [r.sku,r.qty]), [['805.248.82',6]]);
  const result = specHardware({system:'27estore',rows_:{base:{fr:{h:30.5,d:23.75},mods:[{w:24,cfg:'d1',opening:{w:22,h:28,d:23}}]}}});
  for (const sku of ['71B3550','173L6100','563H5330B','T51.1901 L','T51.1901 R']) assert.ok(result.rows.some(r=>r.sku===sku), sku);
});

test('parametric fronts preserve the catalog envelope for every profile', async () => {
  const {makeFront} = await import('../kitchen-front.js');
  const T = await import('../../build/node_modules/three/build/three.module.js');
  for (const style of ['slab','shaker','skinny_shaker','fluted','framed_glass','integrated_pull']) {
    const g = makeFront(T, {w:24,h:30}, {actualWidthIn:23.875,actualHeightIn:29.875,thicknessIn:.75}, style, {});
    const size = new T.Box3().setFromObject(g).getSize(new T.Vector3()).toArray().map(x=>x*12);
    size.forEach((v,i)=>assert.ok(Math.abs(v-[23.875,29.875,.75][i])<.125, `${style}: ${size}`));
  }
});

test('trade links describe the seller’s program without deducting conditional discounts', async () => {
  const {tradeFor} = await import('../kitchen-hardware.js');
  assert.match(tradeFor('Woodworker Express').application_url, /woodworkerexpress\.com/);
  assert.match(tradeFor('CabinetParts.com').discount, /5%/);
  assert.equal(tradeFor('unlisted seller'), null);
});
