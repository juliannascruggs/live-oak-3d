import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
const url=new URL('../project-budget.js',import.meta.url);
const load=n=>JSON.parse(readFileSync(new URL(`./budget-fixtures/${n}.json`,import.meta.url))).bundle.site;
const sources=readFileSync(new URL('../../BUDGET-SOURCES.md',import.meta.url),'utf8');
const ids=['house','changes','grading','retaining','driveway','utilities','permits','tap','design','contingency'];
async function setup(n,pick=0){
 assert.ok(existsSync(url),'Missing whole-project budget module');
 const {projectBudget}=await import(url);const {proposeHouses,refineHouse}=await import('../house-concepts.js');
 const site=load(n),plan=proposeHouses(site);assert.ok(plan.houses.length,'no concepts');
 return {projectBudget,refineHouse,site,h:plan.houses[pick],plan};
}
for(const [n,name] of [['1208','Kinney'],['1805','Barbara']]){
 test(`${name}: every required line is present, ranged, explained and sourced`,async()=>{
  const {projectBudget,site,h}=await setup(n);const b=projectBudget(site,h);
  for(const id of ids){const l=b.lines.find(l=>l.id===id);assert.ok(l,`missing ${id}`);
   assert.ok(l.basis&&l.basis.length>12&&!l.basis.includes('\n'),`${id} basis`);
   if(l.priced){assert.ok(Number.isFinite(l.low)&&Number.isFinite(l.high),id);if(id!=='changes')assert.ok(l.high>=l.low&&l.high>0,`${id} ${l.low}-${l.high}`);
    assert.ok(l.source&&sources.includes(l.source),`${id} source not cited in BUDGET-SOURCES.md: ${l.source}`);}
   else{assert.equal(l.low,null);assert.equal(l.high,null);assert.match(l.basis,/^Not priced/);}
  }
  const sum=b.lines.filter(l=>l.priced).reduce((a,l)=>[a[0]+l.low,a[1]+l.high],[0,0]);
  assert.deepEqual([b.total.low,b.total.high],sum);assert.ok(b.total.high>b.total.low&&b.total.low>h.range[0]);
 });
 test(`${name}: house line is the existing house-only estimate`,async()=>{
  const {projectBudget,site,h}=await setup(n);const l=projectBudget(site,h).lines.find(l=>l.id==='house');
  assert.deepEqual([l.low,l.high],h.range);
 });
 test(`${name}: driveway and utility run are measured from the mapped street to the house`,async()=>{
  const {projectBudget,site,h}=await setup(n);const {arrival,streetReference,RATES}=await import(url);const {nearest}=await import('../lot-context.js');
  const ref=streetReference(site);assert.equal(ref.mode,'edge');
  const d=nearest(arrival(h).point,ref.paths).distance;assert.ok(d>3&&d<200,`run ${d}`);
  const b=projectBudget(site,h),drive=b.lines.find(l=>l.id==='driveway'),util=b.lines.find(l=>l.id==='utilities');
  assert.ok(Math.abs(drive.low-Math.floor(d*RATES.drivewayWidth[0]*RATES.driveway[0]/100)*100)<1);
  assert.ok(Math.abs(util.high-Math.ceil(d*(RATES.water[1]+RATES.sewer[1])/100)*100)<1);
  assert.match(drive.basis,new RegExp(`${Math.round(d)} ft from the mapped street edge`));
  const moved=projectBudget({...site,context:{...site.context,street:{status:'missing'}},streetPoint:null},h);
  for(const id of ['driveway','utilities'])assert.equal(moved.lines.find(l=>l.id===id).priced,false,`${id} must say not priced without a street`);
 });
 test(`${name}: grading and retaining follow the measured ground`,async()=>{
  const {projectBudget,site,h}=await setup(n);const b=projectBudget(site,h);
  const g=b.lines.find(l=>l.id==='grading'),r=b.lines.find(l=>l.id==='retaining');
  assert.match(g.basis,new RegExp(`rises ${site.relief_ft} ft`));
  const flat={...h,grade:h.grade.map(([x,y])=>[x,y,100])};const rf=projectBudget(site,flat).lines.find(l=>l.id==='retaining');
  assert.ok(rf.high<r.high||r.high===0,'a flatter pad must not cost more wall');
  const steep={...h,grade:h.grade.map(([x,y,z],i)=>[x,y,z+(i%2)*6])};assert.ok(projectBudget(site,steep).lines.find(l=>l.id==='retaining').high>r.high);
  assert.equal(projectBudget(site,{...h,grade:[]}).lines.find(l=>l.id==='retaining').priced,false);
 });
}
test('demolition appears only when a recorded structure sits on the lot',async()=>{
 const {projectBudget,site,h}=await setup('1805');const {existingStructures}=await import(url);
 const none=projectBudget({...site,context:{...site.context,buildings:{status:'ok',features:[]}}},h);
 assert.equal(none.lines.find(l=>l.id==='demolition'),undefined);assert.ok(none.excluded.some(e=>/^Demolition \(no building/.test(e)));
 const c=site.lot.reduce((s,p)=>[s[0]+p[0]/site.lot.length,s[1]+p[1]/site.lot.length],[0,0]);
 const shed={rings:[[[c[0]-10,c[1]-10],[c[0]+10,c[1]-10],[c[0]+10,c[1]+10],[c[0]-10,c[1]+10],[c[0]-10,c[1]-10]]],capture_source:'Imagery 2021'};
 const withShed={...site,context:{...site.context,buildings:{status:'ok',features:[shed]}}};
 assert.equal(existingStructures(withShed).length,1);assert.ok(!projectBudget(withShed,h).excluded.some(e=>/^Demolition/.test(e)));
 const d=projectBudget(withShed,h).lines.find(l=>l.id==='demolition');assert.ok(d);assert.deepEqual([d.low,d.high],[2000,4000]);
 assert.ok(projectBudget(withShed,h).lines.find(l=>l.id==='permits').high>none.lines.find(l=>l.id==='permits').high);
});
test('permit fees follow the City schedule tiers',async()=>{
 const {permitFees}=await import(url);
 const [lo]=permitFees(1000);assert.ok(Math.abs(lo-(112.76+986.15+200+200+12.10+318.48+183.69+127.68+220.47+72.38))<.01);
 const [a,b]=permitFees(2500);assert.ok(b>a&&a>2000);
});
test('design fees and contingency are percentages of construction plus site work',async()=>{
 const {projectBudget,site,h}=await setup('1208');const b=projectBudget(site,h);
 const base=b.lines.filter(l=>l.priced&&['Construction','Site work'].includes(l.group));
 const lo=base.reduce((a,l)=>a+l.low,0),hi=base.reduce((a,l)=>a+l.high,0);
 const d=b.lines.find(l=>l.id==='design'),c=b.lines.find(l=>l.id==='contingency');
 assert.equal(d.low,Math.floor(lo*.08/100)*100);assert.equal(d.high,Math.ceil(hi*.15/100)*100);
 assert.equal(c.low,Math.floor(lo*.08/100)*100);assert.equal(c.high,Math.ceil(hi*.12/100)*100);
});
test('applied changes move the total; undo returns it exactly',async()=>{
 const {projectBudget,refineHouse,site,h,plan}=await setup('1805');
 const before=projectBudget(site,h);
 const stack=plan.houses.find(x=>x.kind==='stack')??h;
 for(const say of ['make it a flat roof','add a garage']){
  const r=refineHouse(site,stack,say);if(!r.house)continue;
  const after=projectBudget(site,r.house,{base:stack,changes:[r.label]});
  assert.notDeepEqual(after.total,projectBudget(site,stack).total,say);
  assert.match(after.lines.find(l=>l.id==='changes').basis,new RegExp(r.label));
 }
 const r=refineHouse(site,stack,'make it a flat roof');
 const ch=projectBudget(site,r.house,{base:stack,changes:[r.label]}).lines.find(l=>l.id==='changes');
 assert.deepEqual([ch.low,ch.high],[r.house.range[0]-stack.range[0],r.house.range[1]-stack.range[1]]);
 assert.deepEqual(projectBudget(site,stack,{base:stack,changes:[]}),projectBudget(site,stack));
 assert.deepEqual(projectBudget(site,h),before);
});
test('match a look finish allowance flows into the changes line',async()=>{
 const {projectBudget,site,h}=await setup('1208');const {houseCost}=await import('../house-comparison.js');
 const look={cladding:'limestone',roof:'metal',frames:'bronze',trim:'cedar',palette:[]};
 const next={...h,look};Object.assign(next,houseCost(next));
 const l=projectBudget(site,next,{base:h,changes:['Matched look']}).lines.find(l=>l.id==='changes');
 assert.ok(l.low>0&&l.high>l.low);assert.match(l.basis,/matched-look/);
});
