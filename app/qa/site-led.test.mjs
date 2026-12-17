import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Box3} from 'three';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {houseMassing} from '../house-massing.js';
import {projectBudget} from '../project-budget.js';
const site=JSON.parse(readFileSync(new URL('./budget-fixtures/1208.json',import.meta.url))).bundle.site;
const roles=(h,role)=>houseMassing(h,site.terrain).children.filter(x=>x.userData.role===role);
for(const kind of ['hill','court','stack'])test(`${kind} uses measured grade, shade and a framed arrival`,()=>{
 const h=proposeHouses(site).houses.find(h=>h.kind===kind);
 assert.ok(roles(h,'plinth').some(x=>new Box3().setFromObject(x).getSize(x.position.clone()).z>.4),'visible terrain-contact stone plinth');
 assert.ok(roles(h,kind==='hill'?'arrival-court':'arrival-edge').length);
 assert.ok(h.shadeCanopy?.depth>=2.5,'sun-facing roof projection');
 assert.ok(roles(h,'overhang').length);
 assert.ok(h.terrace?.length,'grade-led occupied terrace');
 assert.ok(roles(h,'terrace').length);
 const b=projectBudget(site,h);
 for(const [cmd,id] of [['deeper overhang','overhang'],['remove the terrace','terrace']]){
  const r=refineHouse(site,h,cmd);assert.ok(r.house,r.error);
  const next=projectBudget(site,r.house,{base:h,changes:[r.label]});
  assert.ok(b.lines.find(x=>x.id===id)?.priced);
  assert.notDeepEqual(next.total,b.total);
  assert.equal(r.house.sqft,h.sqft);
  assert.deepEqual(projectBudget(site,h),b);
 }
});
