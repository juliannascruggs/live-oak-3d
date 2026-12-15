// Run against a generated editor scene directory (house.json, optional site/facades).
// Uses the same meshes as the editor; JSON output is suitable for a build gate.
import {readFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';
import {scanShell} from '../app/qa/shell-sightlines.js';
import {addMeasuredSite} from '../app/site-terrain.js';

const [dir]=process.argv.slice(2);
if(!dir){console.error('Usage: node pipeline/check_shell.mjs <scene directory>');process.exit(2);}
const load=(name,required=false)=>{
  const file=join(dir,`${name}.json`);
  return required||existsSync(file)?JSON.parse(readFileSync(file,'utf8')):undefined;
};
const house=load('house',true),facades=load('facades'),site=load('site');
const root=buildHouse(T,{house,facades,site},{site:!site?.terrain});
if(site?.terrain)addMeasuredSite(T,root,site);
const report=scanShell(T,root);
console.log(JSON.stringify(report,null,2));
process.exitCode=report.status==='pass'?0:1;
