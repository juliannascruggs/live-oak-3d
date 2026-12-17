import test from 'node:test';
import assert from 'node:assert/strict';
import {applyLivePrices} from '../live-prices.js';
import fronts from '../data/kitchen-fronts.data.js';

test('verified live price replaces snapshot price and date; others untouched', () => {
  const data = {fronts: [{examples: [{url: 'https://a/x', usd: 100, seen: '2026-12-14'}, {url: 'https://a/y', usd: 50, seen: '2026-12-14'}]}],
                skus: [{offer: {url: 'https://b/z', priceUsd: 9.5, observedOn: '2026-12-14'}}]};
  applyLivePrices(data, {prices: {'https://a/x': {usd: 112.5, seen: '2026-12-21'}, 'https://b/z': {usd: 8.75, seen: '2026-12-21'}}, gone: ['https://a/y']});
  assert.deepEqual(data.fronts[0].examples[0], {url: 'https://a/x', usd: 112.5, seen: '2026-12-21', liveChecked: true});
  assert.equal(data.fronts[0].examples[1].usd, 50);
  assert.equal(data.fronts[0].examples[1].pageGone, true);
  assert.equal(data.skus[0].offer.priceUsd, 8.75);
  assert.equal(data.skus[0].offer.observedOn, '2026-12-21');
});

test('empty overlay leaves bundled catalog prices as-is', () => {
  const copy = structuredClone(fronts);
  applyLivePrices(copy, {prices: {}, gone: []});
  assert.deepEqual(copy, fronts);
});
