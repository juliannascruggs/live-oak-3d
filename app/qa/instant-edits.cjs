const assert=require('node:assert/strict');
const {chromium}=require(process.env.QA_PLAYWRIGHT||'playwright');
const host=process.argv[2];
(async()=>{const b=await chromium.launch({channel:'chromium'});try{
const p=await b.newPage({viewport:{width:1180,height:820}});
p.on('pageerror',e=>console.error('PAGE',e.message));
const local=host.includes('127.0.0.1');
await p.route('**/house3d-api/requests',r=>r.abort());
if(local)await p.route('**/house3d-api/interpret',async r=>{if(r.request().method()==='OPTIONS')return r.fulfill({status:204,headers:{'access-control-allow-origin':'*','access-control-allow-headers':'content-type'}});const res=await r.fetch({headers:{...r.request().headers(),origin:'https://designease.org'}});await r.fulfill({response:res,headers:{...res.headers(),'access-control-allow-origin':'*'}});});
await p.goto(host);await p.locator('[data-ready=true]').waitFor();
await p.locator('#ground').click();
if(local)await p.evaluate(()=>qaEditView([19,6,-4.8],[27,2,-13.2]));
const snap=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('live-oak-design-v1')));
async function send(text){await p.locator('#ace-request').fill(text);const t=Date.now();await p.locator('#ace-submit').click();await p.waitForFunction(()=>!document.querySelector('#ace-submit').disabled);const label=await p.locator('#ace-result').innerText();console.log(Date.now()-t,text,label);assert.match(label,/^Done:/);assert.ok(await p.locator('#ace-undo').isVisible());return Date.now()-t;}
if(local){
 const pt=await p.evaluate(()=>{const m=qaCabinetModules().find(m=>m.id==='0:Kitchen/Counter return/module-4');const [x,,z]=m.front;return [1.8,1.3,2.6].map(y=>qaProject(x,y,z)).find(pt=>qaHit(...pt)?.name?.includes('Module 4'));});
 await p.mouse.click(...pt);await p.locator('#selected-ace').click();const camera=await p.evaluate(()=>qaCamera());await send('Fit the kitchen cabinets to span the whole wall and fit the counter to the cabinets.');const fitted=await snap();assert.equal(fitted.cabinets['0:Kitchen/Counter return'].overhangIn,0);assert.deepEqual(await p.evaluate(()=>qaCamera()),camera);await p.locator('#ace-undo').click();assert.equal((await snap()).cabinets['0:Kitchen/Counter return']?.overhangIn,undefined);
 await p.evaluate(()=>qaEditView([16,6.6,-3],[20,2,-14]));
 const island=await p.evaluate(()=>{let result;qaScene.traverse(m=>{if(m.name==='Island counter'){const pt=m.getWorldPosition(m.position.clone());result=qaProject(pt.x,pt.y+.15,pt.z);}});return result;});
 await p.mouse.click(...island);console.log('island selection',await p.locator('#ace-selection').textContent());
 assert.match(await p.locator('#ace-selection').textContent(),/Kitchen island/);await send('make the island 6 inches longer');assert.ok((await snap()).cabinets['0:island'].w);await p.locator('#ace-undo').click();assert.equal((await snap()).cabinets['0:island']?.w,undefined);
}
}finally{await b.close();}})().catch(e=>{console.error(e);process.exitCode=1;});