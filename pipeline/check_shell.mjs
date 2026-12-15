// Run against a generated editor scene directory (house.json, optional site/facades).
// Uses the same meshes as the editor; JSON output is suitable for a build gate.
import {readFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';
import {scanShell} from '../app/qa/shell-sightlines.js';
import {shellLocations} from '../app/qa/shell-locations.js';
import {addMeasuredSite} from '../app/site-terrain.js';

const [dir, ...flags]=process.argv.slice(2);
const baseline=flags[0]==='--before';
if(baseline)flags.shift();
const [option,value,...extra]=flags;
const budget=value === undefined ? 0 : Number(value);
if(!dir || extra.length || (option !== undefined &&
  (option !== '--max-leaks' || !/^\d+$/.test(value ?? '') || !Number.isSafeInteger(budget)))){
  console.error('Usage: node pipeline/check_shell.mjs <scene directory> [--before] [--max-leaks N]');
  process.exit(2);
}
const load=(name,required=false)=>{
  const file=join(dir,`${name}.json`);
  return required||existsSync(file)?JSON.parse(readFileSync(file,'utf8')):undefined;
};
const house=load('house',true),facades=load('facades'),site=load('site');
const root=buildHouse(T,{house,facades,site},{site:!site?.terrain,shellBaseline:baseline});
if(site?.terrain)addMeasuredSite(T,root,site);
const report=scanShell(T,root,{locate:shellLocations(house)});
const withinBaseline=report.status!=='unscored' && report.leaks<=budget;
console.log(JSON.stringify({...report, envelope:root.userData.envelope, maxLeaks:budget, withinBaseline},null,2));
process.exitCode=withinBaseline?0:1;
