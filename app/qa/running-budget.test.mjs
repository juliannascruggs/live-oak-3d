import test from 'node:test';
import assert from 'node:assert/strict';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {projectBudget} from '../project-budget.js';
import {bloomIdea} from '../lot-bloom.js';
import {site} from './point-words-fixture.mjs';
const h=proposeHouses(site).houses.find(h=>h.kind==='stack');
const [lower,upper]=h.plan.levels;
const edit=(house,room,text,other)=>{const r=refineHouse(site,house,text,null,{target:{kind:'room',id:room.id,other}});assert.ok(r.house,r.error);return r.house;};
const base=projectBudget(site,h);
const price=house=>projectBudget(site,house,{base:h});
const range=l=>[l.low,l.high];
const sum=lines=>lines.filter(l=>l.priced).reduce(([a,b],l)=>[a+l.low,b+l.high],[0,0]);
test('within-envelope room resize prices a partition change, not a second purchase of conditioned area',()=>{
 const next=edit(h,lower.rooms.find(r=>r.name==='Kitchen'),'make this bigger');
 assert.equal(next.sqft,h.sqft);
 const result=price(next),line=result.lines.find(l=>l.id.startsWith('room:resize:'));
 assert.ok(line?.low>0&&line.high>=line.low,'missing net room allowance');
 assert.match(line.basis,/no added conditioned/i);
 assert.deepEqual(result.houseTotal,{low:h.range[0]+line.low,high:h.range[1]+line.high});
 assert.deepEqual(price(h),base);
});
test('added bedroom is an allowance and a name-only bedroom swap adds no construction',()=>{
 const bedroom=edit(h,lower.rooms.find(r=>r.name==='Living'),'add a bedroom here');
 assert.ok(price(bedroom).lines.find(l=>l.id.startsWith('room:bedroom:'))?.low>0);
 const [a,b]=upper.rooms.filter(r=>/Primary|Bedroom/.test(r.name));
 const swap=price(edit(bedroom,a,'swap these two',b.id));
 assert.deepEqual(range(swap.lines.find(l=>l.id.startsWith('room:swap:'))),[0,0]);
 assert.deepEqual(swap.total,price(bedroom).total);
});
test('Bloom uses its actual recipe; an unknown recipe is not zero',()=>{
 const b=bloomIdea({point:[0,0],z:0},0),priced=price({...h,bloom:b});
 const bloom=priced.lines.filter(l=>l.id.startsWith('bloom:'));
 assert.equal(bloom.length,3);assert.ok(bloom.every(l=>l.priced&&l.low>0&&l.high>=l.low));
 assert.ok(priced.total.low>base.total.low);assert.deepEqual(priced.houseTotal,base.houseTotal);
 const unknown=price({...h,bloom:{point:[0,0]}});
 assert.equal(unknown.lines.find(l=>l.id==='bloom').low,null);assert.deepEqual(unknown.total,base.total);
});
test('full priced ledger sums exactly after mixed edits, Shop and fractional land input',()=>{
 const r=edit(h,lower.rooms.find(r=>r.name==='Kitchen'),'make this bigger');
 const picked={...r,bloom:bloomIdea({point:[0,0],z:0},1),shop:{floor:{id:'HD-LWD7575-003'}}};
 const b=projectBudget(site,picked,{base:h,program:{land:123456.78}});
 assert.deepEqual(sum(b.lines),range(b.total));
 assert.ok(b.lines.filter(l=>l.priced).every(l=>Number.isInteger(l.low)&&Number.isInteger(l.high)),'displayed whole dollars must sum');
 assert.deepEqual(price(h),base);
});

test("separately priced room work is not described as a zero-dollar house adjustment",()=>{const next=edit(h,lower.rooms.find(r=>r.name==="Kitchen"),"make this bigger");const result=projectBudget(site,next,{base:h,changes:["Resize Kitchen"]});assert.doesNotMatch(result.lines.find(l=>l.id==="changes").basis,/Resize Kitchen/);});
