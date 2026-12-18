import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {proposeHouses,refineHouse} from '../house-concepts.js';
import {houseMassing} from '../house-architecture.js';
import {projectBudget,arrival} from '../project-budget.js';
for(const id of ['1208','1805'])test(`Hill Country Modern is an editable, priced court house on ${id}`,()=>{
 const {bundle:{site}}=JSON.parse(readFileSync(new URL(`./budget-fixtures/${id}.json`,import.meta.url)));
 const {houses}=proposeHouses(site);
 const h=houses.find(h=>h.name==='Hill Country Modern');
 assert.ok(h,'new court concept is missing');
 assert.deepEqual(houses.map(h=>h.kind),['hill','court','stack']);
 assert.ok(h.courtWidth>=9&&h.courtDepth>=9);
 assert.equal(h.sqft,Math.round(h.w*h.sx*h.d*h.sy-h.courtWidth*h.courtDepth-(h.w*h.sx-h.courtX-h.courtWidth)*h.courtDepth*.33));
 assert.ok(h.range[0]>0&&h.range[1]>h.range[0]);
 const g=houseMassing(h,site.terrain),roles=new Set(g.children.map(m=>m.userData.role));
 for(const role of ['roof','window','wall','street-entry','plinth','arrival-court','court-planting'])assert.ok(roles.has(role),role);
 const r=refineHouse(site,h,'flat roof');assert.ok(r.house?.flatRoof,r.error);
 assert.equal(r.house.sqft,h.sqft);
 const b=projectBudget(site,h);
 // No mapped footprints is not evidence of a vacant lot (Dec 17 first-visit audit).
 const demolition=b.lines.find(l=>l.id==='demolition');
 assert.ok(demolition);assert.equal(demolition.priced,false);
 assert.match(demolition.label,/unverified.*demolition not priced/);
 assert.deepEqual(b.unpriced,[demolition.label]);
 assert.deepEqual(arrival(h).point,h.origin.map((v,i)=>v+h.u[i]*(h.courtX+h.courtWidth*.47)+h.n[i]*h.courtDepth));
 for(const [command,id,role] of [['deeper overhang','overhang','overhang'],['remove the court planting','court-planting','court-planting']]){
  const edit=refineHouse(site,h,command);assert.ok(edit.house,edit.error);
  const after=projectBudget(site,edit.house,{base:h,changes:[edit.label]});
  const line=x=>x.lines.find(l=>l.id===id);
  assert.ok(line(b)?.priced);assert.notDeepEqual(after.total,b.total);
  const parts=g=>g.children.filter(m=>m.userData.role===role);
  assert.ok(parts(g).length);const editedParts=parts(houseMassing(edit.house,site.terrain));
  if(id==='court-planting'){assert.equal(line(after),undefined);assert.equal(editedParts.length,0);}
  else assert.notDeepEqual(editedParts.map(m=>m.geometry.parameters),parts(g).map(m=>m.geometry.parameters));
  assert.equal(edit.house.sqft,h.sqft);assert.deepEqual(projectBudget(site,h),b);
 }
 for(const command of ['move the entry left','make it 1 ft narrower'])assert.ok(refineHouse(site,h,command).house,command);
 assert.match(refineHouse(site,h,'make it 60 ft wider').error,/width|feet/);
});
