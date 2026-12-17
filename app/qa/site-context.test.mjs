import test from 'node:test';
import assert from 'node:assert/strict';
import {proposeHouses} from '../house-concepts.js';
import {siteContext, seasonalSun} from '../lot-context.js';
const layer=features=>({status:'ok',features});
const sun={status:'ok',latitude:30.26,longitude:-97.77,timezone:'America/Chicago',true_north_grid_bearing_deg:1.15};
const lot=[[0,0],[80,0],[80,100],[0,100]];
const terrain={grid_size:[2,2],cell_ft:[190,190],vertices:[[-50,150,0],[140,150,0],[-50,-40,0],[140,-40,0]]};
const street={status:'ok',edge_paths:[[[0,-6],[80,-6]]],centerline_paths:[[[0,-20],[80,-20]]]};
const site={lot,terrain,streetPoint:[-20,50],context:{schema_version:1,frame:{epsg:2277,units:'us_survey_foot'},street,sun,buildings:layer([{rings:[[[-14,25],[-2,25],[-2,68],[-14,68],[-14,25]]],height_ft:19}]),trees:layer([{xy:[40,50]}])}};
test('local survey feet preserve asymmetric real-world axes; missing context does not invent a layer',()=>{
 const c=siteContext(site);
 assert.deepEqual(c.buildings[0].ring[1],[-2,25]);
 assert.deepEqual(c.street.point,[40,-6]);
 assert.deepEqual(c.trees,[[40,50]]);
 assert.equal(siteContext({...site,context:null}).street.mode,'point');
 assert.equal(siteContext({...site,context:{...site.context,frame:{epsg:4326}}}).buildings.length,0);
});
test('summer and winter Austin 4pm solar position; grid convergence stays separate',()=>{
 const summer=seasonalSun(sun,'summer'),winter=seasonalSun(sun,'winter');
 for(const [a,az,el] of [[summer,267.4,56.6],[winter,229.5,16.2]]){
  assert.ok(Math.abs(a.azimuth-az)<1,JSON.stringify(a));assert.ok(Math.abs(a.altitude-el)<1,JSON.stringify(a));
  assert.ok(Math.abs(a.gridAzimuth-a.azimuth-1.15)<1e-8);
 }
});
test('mapped frontage overrides conflicting legacy point; every concept avoids mapped tree and responds to actual sun or neighbors',()=>{
 const {houses}=proposeHouses(site);
 assert.ok(houses.length);
 for(const h of houses){assert.deepEqual(h.n.map(x=>x+0),[0,1]);assert.ok(h.response.street==='edge');assert.ok(h.response.privacy||h.response.shade);assert.ok(h.response.treeClear);}
 const altered=proposeHouses({...site,context:{...site.context,street:{...street,edge_paths:[[[85,0],[85,100]]]}}});
 assert.ok(altered.houses.length);assert.deepEqual(altered.houses[0].n.map(x=>x+0),[-1,0]);
});
