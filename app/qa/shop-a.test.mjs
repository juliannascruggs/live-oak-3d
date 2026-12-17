import test from 'node:test';
import assert from 'node:assert/strict';
import {calculate, money} from '../estimate.js';
import {floorScenario} from '../shop-this.js';

test('Floor proposal replaces displaced known costs: +$663.32, not raw order cost',()=>{
 const floor=calculate({qty:200,waste:10,coverage:24,price:60,laborQty:200,rate:1});
 assert.equal(floor.buyQty,10);assert.equal(floor.material,600);assert.equal(floor.salesTax,49.50);
 const previous={total:206.18}, other={total:money(12400-previous.total)};
 const next={...floor,total:money(floor.total+20)};
 assert.deepEqual(floorScenario([previous,other],[next,other]),{before:12400,after:13063.32,delta:663.32,unknown:0,beforeUnknown:0});
});
