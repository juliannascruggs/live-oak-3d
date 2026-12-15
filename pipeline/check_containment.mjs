// Mesh QA for one or more generated scene directories, including address builds.
import {readFileSync, existsSync} from 'node:fs';
import {join} from 'node:path';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

const dirs=process.argv.slice(2);
if(!dirs.length){
  console.error('Usage: node pipeline/check_containment.mjs <scene directory> [...]');
  process.exit(2);
}
const reports=dirs.map(dir=>{
  const read=(name,required=false)=>{
    const file=join(dir,`${name}.json`);
    return (required||existsSync(file)) ? JSON.parse(readFileSync(file,'utf8')) : undefined;
  };
  try {
    const root=buildHouse(T,{house:read('house',true),facades:read('facades'),site:read('site')},{site:false});
    return {dir,...root.userData.containment};
  } catch(error) {
    return {dir,pass:false,issues:[{reason:error.message}]};
  }
});
console.log(JSON.stringify(reports,null,2));
process.exitCode=reports.every(r=>r.pass)?0:1;
