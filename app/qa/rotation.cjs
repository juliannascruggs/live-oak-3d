const assert = require('node:assert/strict');
const {chromium,webkit} = require(process.env.QA_PLAYWRIGHT || 'playwright');
(async()=>{
const ipad=process.argv.includes('ipad');
const b=await (ipad?webkit:chromium).launch(ipad?{}:{args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
try {
const p=await b.newPage({viewport:{width:ipad?1180:1440,height:ipad?820:900},hasTouch:ipad});
p.setDefaultTimeout(30000);
await p.route('**/house3d-api/requests',r=>r.fulfill({json:{receipt:1},headers:{'Access-Control-Allow-Origin':'*'}}));
await p.goto(process.argv[2],{waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>typeof window.qaEditView==='function',null,{timeout:90000});
await p.click('#ground');
await p.evaluate(()=>qaEditView([19.2,8,-7],[19.2,2.5,-14]));
const xy=await p.evaluate(()=>qaProject(18.7,3.045,-13.4));
await (ipad?p.touchscreen.tap(...xy):p.mouse.click(...xy));
await p.waitForFunction(()=>document.querySelector('#selection-label')?.textContent==='Kitchen island');
await p.waitForFunction(()=>{const x=document.querySelector('#selection-label');return x?.getBoundingClientRect().width>0&&getComputedStyle(x).visibility!=='hidden';});
const overlays=await p.evaluate(()=>{
const c=document.querySelector('canvas').getBoundingClientRect();
return [...document.querySelectorAll('main button,main strong,main span,main p,main output')].filter(e=>{
  if(e.closest('.viewtop,.viewbottom,#joystick,#walk-look,.sr-only')||(!e.matches('button')&&!e.textContent.trim())||getComputedStyle(e).visibility==='hidden')return false;
  const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.left<c.right-1&&r.right>c.left+1&&r.top<c.bottom-1&&r.bottom>c.top+1;
}).map(e=>e.textContent.trim());});
assert.deepEqual(overlays,[],'Selection controls overlap the canvas');
assert.equal(await p.locator('aside #selected-panel').isVisible(),true);
console.log('PASS no selection UI over canvas');
const pose=await p.evaluate(()=>qaCamera());
const vector=()=>p.evaluate(()=>{
 const a=qaScene.getObjectByName('Island counter'),b=qaScene.getObjectByName('Island sink');
 const v=a.position.clone(),w=b.position.clone();
 a.getWorldPosition(v);b.getWorldPosition(w);return [v.toArray(),w.sub(v).toArray()];
});
const [center,offset]=await vector();
if(process.env.QA_SHOT)await p.screenshot({path:process.env.QA_SHOT});
await p.click('#rotate');
assert.match(await p.locator('#status').innerText(),/Rotated Kitchen island 90°/);
const [center2,turned]=await vector();
assert.ok(center2.every((v,i)=>Math.abs(v-center[i])<1e-5));
assert.ok(Math.abs(turned[0]+offset[2])<1e-5 && Math.abs(turned[2]-offset[0])<1e-5,'sink rotates around the countertop with the assembly');
assert.deepEqual(await p.evaluate(()=>qaCamera()),pose);
if(process.env.QA_ROTATED)await p.screenshot({path:process.env.QA_ROTATED});
await p.click('#selected-ace');
assert.equal(await p.locator('#ace-selection').innerText(),'Selected: Kitchen island');
await p.fill('#ace-request','rotate this 45 degrees');await p.click('#ace-submit');
await p.waitForFunction(()=>/Rotated Kitchen island 45°/.test(document.querySelector('#ace-result').textContent));
assert.notDeepEqual((await vector())[1],turned);
await p.click('#ace-undo');
assert.ok((await vector())[1].every((v,i)=>Math.abs(v-turned[i])<1e-5));
if(!ipad){
 const start=await p.evaluate(()=>qaProject(...qaScene.getObjectByName('Rotate selection handle').position.toArray()));
 const [cx,cy]=await p.evaluate(()=>qaProject(19.2,1.5425,-14));
 await p.mouse.move(...start);await p.mouse.down();await p.mouse.move(cx-(start[1]-cy),cy+(start[0]-cx),{steps:8});await p.mouse.up();
 assert.notDeepEqual((await vector())[1],turned,'handle drag rotates');
}
assert.deepEqual(await p.evaluate(()=>qaCamera()),pose);
await p.click('#tool-toggle');await p.click('[data-tools=project]');await p.click('[data-tab=history-panel]');
assert.match(await p.locator('#history-list').innerText(),/Rotated Kitchen island 90°/);
await p.evaluate(()=>document.querySelector('canvas').focus());await p.keyboard.press('Delete');
assert.equal(await p.locator('#selected-panel').isVisible(),false);
console.log('PASS island assembly, button, Tell Ace, Undo, camera, Delete'+(ipad?'':' and drag handle'));
}finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
