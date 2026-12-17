const a=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{const b=await chromium.launch({channel:'chromium'});try{
for(const seed of [null,process.env.QA_DESIGN&&fs.readFileSync(process.env.QA_DESIGN,'utf8')].filter((s,i)=>i===0||s)){
const p=await b.newPage({viewport:{width:1180,height:820}});if(seed)await p.addInitScript(s=>{if(!localStorage.getItem('live-oak-design-v1'))localStorage.setItem('live-oak-design-v1',s)},seed);
await p.goto(process.argv[2]);await p.locator('[data-ready=true]').waitFor();
const measure=()=>p.evaluate(()=>{qaScene.updateMatrixWorld(true);const out={};qaScene.traverse(m=>{const c=m.userData.cabinet;if(m.visible&&c?.module&&c.id==='Kitchen/Counter return'){
m.geometry.computeBoundingBox();const q=m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld);(out[c.module]??={})[c.role||'body']=[q.min.x,q.max.x,q.min.z,q.max.z];}});return Object.values(out);});
const dims=await measure();console.log(seed?'Saved':'Clean',JSON.stringify(dims));const near=(x,y,t=.125)=>a.ok(Math.abs(x-y)*12<=t,`${x} vs ${y} (±${t} in)`);
a.equal(dims.length,4);near(dims[0].body[2],-21.75,.5);near(dims.at(-1).body[3],-5.66666667,.5);
for(const [i,{body,top}] of dims.entries()){body.forEach((n,j)=>near(n,top[j]));if(i)near(body[2],dims[i-1].body[3]);if(seed)near(body[0],i<2?27.5166667:27.6);}
if(seed){const source=JSON.parse(seed),actual=await p.evaluate(()=>qaDesign().directEdits);a.deepEqual(actual,source.directEdits);await p.reload();await p.locator('[data-ready=true]').waitFor();a.deepEqual(await measure(),dims);}
if(seed&&process.env.QA_SHOT){await p.locator('#ground').click();await p.evaluate(()=>qaEditView([22.5,8,-7.2],[28,2,-13.7]));await p.locator('#viewport canvas').screenshot({path:process.env.QA_SHOT});}
await p.close();
}
console.log('PASS wall-to-wall, zero overhang, saved depth and all previous edits preserved');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
