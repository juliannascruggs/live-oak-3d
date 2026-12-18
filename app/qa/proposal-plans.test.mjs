import test from 'node:test';
import assert from 'node:assert/strict';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {houseMassing} from '../house-massing.js';
import {site} from './point-words-fixture.mjs';
const proposals=proposeHouses(site).houses;
const area=r=>r.rect[2]*r.rect[3];
const overlap=(a,b)=>Math.min(a[0]+a[2],b[0]+b[2])-Math.max(a[0],b[0])>1e-6&&Math.min(a[1]+a[3],b[1]+b[3])-Math.max(a[1],b[1])>1e-6;
test('every proposal has a dimensioned model-backed plan with nonoverlapping rooms and actual access',()=>{
 for(const h of proposals){
  assert.ok(h.plan?.levels.length, h.name+' missing plan');
  const model=houseMassing(h,site.terrain);
  assert.equal(h.plan.levels.length,h.stories);
  assert.ok(Math.abs(h.plan.levels.reduce((s,l)=>s+l.gross,0)-h.sqft)<1);
  for(const l of h.plan.levels){
   assert.ok(l.rooms.some(r=>r.name==='Living'||r.name==='Family room'));
   for(const [i,r] of l.rooms.entries()){
    assert.ok(area(r)>0);assert.ok(l.footprint.some(b=>r.rect[0]>=b[0]-1e-6&&r.rect[1]>=b[1]-1e-6&&r.rect[0]+r.rect[2]<=b[0]+b[2]+1e-6&&r.rect[1]+r.rect[3]<=b[1]+b[3]+1e-6));
    assert.ok(!l.rooms.slice(i+1).some(s=>overlap(r.rect,s.rect)),r.id);
    if(r.enclosed){assert.ok(l.partitions.some(w=>w.room===r.id&&w.door));assert.ok(model.children.some(m=>m.userData.planRoom===r.id&&m.userData.role==='interior-partition'));}
   }
  }
  if(h.stories===2)assert.deepEqual(h.plan.levels[0].stairs,h.plan.levels[1].stairs);
 }
});
test('point and words enlarges the selected room without changing the envelope or committed house',()=>{
 const h=proposals.find(h=>h.kind==='stack'); const before=JSON.stringify(h);
 const kitchen=h.plan.levels[0].rooms.find(r=>r.name==='Kitchen');assert.ok(kitchen);
 const result=refineHouse(site,h,'make this bigger',null,{target:{kind:'room',id:kitchen.id}});
 assert.ok(result.house,result.error);const next=result.house;
 assert.ok(area(next.plan.levels[0].rooms.find(r=>r.id===kitchen.id))>area(kitchen));
 assert.deepEqual(next.outline,h.outline);assert.equal(next.sqft,h.sqft);assert.deepEqual(next.range,h.range);assert.equal(JSON.stringify(h),before);
 assert.match(refineHouse(site,h,'make this 200 feet bigger',null,{target:{kind:'room',id:kitchen.id}}).error,/room|fit/i);
 assert.match(refineHouse(site,h,'make it a flat roof',null,{target:{kind:'room',id:kitchen.id}}).error,/room/i);
 assert.match(refineHouse(site,next,'make it 2 feet wider',null,{}).error,/room|plan/i);
});

test('split creates a separately accessible bedroom, and swapping stays scoped to named bedrooms',()=>{
 const h=proposals.find(h=>h.kind==='stack'),[lower,upper]=h.plan.levels;
 const living=lower.rooms.find(r=>r.name==='Living');
 const bedroom=refineHouse(site,h,'add a bedroom here',null,{target:{kind:'room',id:living.id}});
 assert.ok(bedroom.house,bedroom.error);
 assert.equal(bedroom.house.plan.beds,h.plan.beds+1);
 assert.ok(bedroom.house.plan.levels[0].partitions.some(w=>w.room==='0:added-bedroom'&&w.door));
 const [first,second]=upper.rooms.filter(r=>/Primary|Bedroom/.test(r.name));
 const swap=refineHouse(site,h,'swap these two',null,{target:{kind:'room',id:first.id,other:second.id}});
 assert.ok(swap.house,swap.error);
 assert.equal(swap.house.plan.levels[1].rooms.find(r=>r.id===second.id).name,first.name);
 assert.deepEqual(swap.house.plan.levels[1].partitions,upper.partitions);
 assert.deepEqual(swap.house.plan.levels[0],lower);
});

test('bath fixture blocks stay out of inward door swing',()=>{
 for(const h of proposals)for(const l of h.plan.levels)for(const w of l.partitions.filter(w=>w.door)){
  const r=l.rooms.find(r=>r.id===w.room);if(!r.fixtures.length)continue;
  const dx=w.b[0]-w.a[0],dy=w.b[1]-w.a[1],len=Math.hypot(dx,dy),u=[dx/len,dy/len];
  const a=w.a.map((x,i)=>x+u[i]*w.door.start),b=a.map((x,i)=>x+u[i]*w.door.width),c=[a[0]-u[1]*w.door.width,a[1]+u[0]*w.door.width];
  const swing=[Math.min(a[0],b[0],c[0]),Math.min(a[1],b[1],c[1]),Math.max(a[0],b[0],c[0])-Math.min(a[0],b[0],c[0]),Math.max(a[1],b[1],c[1])-Math.min(a[1],b[1],c[1])];
  for(const f of r.fixtures)assert.ok(!overlap(f.rect,swing),`${h.name} ${r.name} ${f.kind} obstructs swing`);
 }
});
