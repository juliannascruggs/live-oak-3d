import test from 'node:test';
import assert from 'node:assert/strict';
import {cleanStroke, preset, bounds, containsRect, islandDefaults, cleanIsland, parseIsland, compileIsland, clearance} from '../island-sculpt.js';
import {loadCatalog} from '../cabinet-catalog.js';
const IN=25.4;
const loop=(f,n=100)=>Array.from({length:n+1},(_,i)=>f(i/n*2*Math.PI));
const oval=loop(a=>[(1500+8*Math.cos(a*19))*Math.cos(a),600*Math.sin(a)]);
const rectangle=[[-1500,-650],[0,-647],[1500,-650],[1496,0],[1500,650],[0,654],[-1500,650],[-1496,0],[-1500,-650]];
test('a noisy oval offers a round-ended stadium without moving the sketch',()=>{
 const r=cleanStroke(oval,60); const s=r.options.find(o=>o.family==='stadium'); assert.ok(s); assert.ok(s.ring.length>20); assert.ok(Math.abs(bounds(s.ring).w-3000)<30);
});
test('a rectangle offers a rounded rectangle within two inches of the trace',()=>{
 const r=cleanStroke(rectangle,60); const b=bounds(r.options.find(o=>o.family==='rounded').ring);
 assert.ok(Math.abs(b.w-3000)<2*IN && Math.abs(b.d-1304)<2*IN);
});
test('open and self-crossing strokes cannot be quietly committed',()=>{
 assert.equal(cleanStroke(rectangle.slice(0,6),60).code,'open');
 assert.equal(cleanStroke([[0,0],[1000,1000],[0,1000],[1000,0],[0,0]],60).code,'crossing');
});
test('typed changes preserve stock assumptions and parse compound imperial requests',()=>{
 const base=islandDefaults();const r=parseIsland('kidney shaped island 10 feet long with seating for 4 on the curved side, waterfall ends, 3 inch thick marble',base);
 assert.equal(r.spec.w,3048); assert.equal(r.spec.family,'kidney'); assert.equal(r.spec.seats,4); assert.equal(r.spec.waterfall,'both'); assert.equal(r.spec.thickness,76.2); assert.equal(r.spec.material,'marble');
 assert.equal(parseIsland('longer by a foot',r.spec).spec.w,3352.8);
 assert.equal(parseIsland('make it rounder',base).spec.radius,base.radius+2*IN);
 assert.equal(parseIsland('seats on the back, no waterfall',r.spec).spec.waterfall,'none');
 assert.equal(parseIsland('make it 10\' 6" long',base).spec.w,3200.4);
 assert.equal(parseIsland('make it 10 feet long and add a sink',base).spec,undefined);
 assert.equal(parseIsland('do something unpredictable',base).spec,undefined);
});
test('containsRect rejects a concave bite even with four inside corners',()=>{
 const shape=[[0,0],[1000,0],[1000,1000],[600,1000],[600,400],[400,400],[400,1000],[0,1000]];
 assert.equal(containsRect(shape,[100,100,900,900]),false);
});
test('a straight stock run fits inside the reveal with separate waterfalls and seating checks',async()=>{
 const spec=cleanIsland({...islandDefaults(),family:'rectangle',w:120*IN,d:44*IN,overhang:15*IN,seats:4,waterfall:'both'});
 const catalog=await loadCatalog(), c=compileIsland(spec,catalog);
 assert.equal(c.panels.length,2); assert.ok(c.cabinets.length>1);
 for(const box of c.cabinets){assert.ok(catalog.boxes.ikea.base.some(b=>b.sku===box.sku));assert.ok(containsRect(c.ring,box.rect,IN));}
 assert.equal(c.seatCapacity,Math.floor(c.seatingWidth/(24*IN)));assert.ok(c.seatCapacity>=4);
 assert.ok(c.knee>=15*IN && c.knee<=16*IN);
 const flipped=compileIsland({...spec,side:'negZ'},catalog);
 assert.ok(Math.abs(flipped.knee-c.knee)<1e-7);assert.equal(flipped.seatCapacity,c.seatCapacity);
 assert.ok(c.issues.some(i=>i.code==='support'));
});
test('curved ends are not silently flattened into waterfalls',async()=>{
 const c=compileIsland({...islandDefaults(),family:'stadium',waterfall:'both'},await loadCatalog());
 assert.equal(c.panels.length,0);assert.ok(c.issues.some(i=>i.code==='curved-waterfall'));
});
test('invalid persisted geometry and dimensions are rejected',()=>{
 assert.throws(()=>cleanIsland({...islandDefaults(),w:Infinity}));
 assert.throws(()=>cleanIsland({...islandDefaults(),family:'sketch',ring:[[0,0],[1,1],[0,1],[1,0]]}));
});
test('clearance distinguishes overlaps, unknowns and planning thresholds',()=>{
 const r=preset('rectangle',1000,1000,0);
 assert.equal(clearance(r,[]).work.status,'unknown');
 const against=x=>[[x,-300],[x+100,-300],[x+100,300],[x,300]];
 assert.equal(clearance(r,[against(400)]).work.status,'collision');
 assert.equal(clearance(r,[against(500+41.9*IN)]).work.status,'review');
 assert.equal(clearance(r,[against(500+42*IN)]).work.status,'pass');
});
