const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const {chromium,webkit}=require(process.env.QA_PLAYWRIGHT||'playwright');
const root='https://designease.org/';
const api='https://api.designease.org/house3d-api/owner-ace';
const key='designease-owner-ace-v1';
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const post=(context,url,body)=>context.request.post(url,{headers:{Origin:root.slice(0,-1)},data:body});
async function run(){
 const phone=process.argv.includes('--phone'), engine=phone?webkit:chromium;
 const b=await engine.launch(phone?{}:{channel:'chromium'});
 try{
  const context=await b.newContext({viewport:phone?{width:390,height:844}:{width:1180,height:820},hasTouch:phone});
  if(process.env.QA_ENTRY)await context.route(/^https:\/\/designease\.org\/(?:\?.*)?$/,r=>r.fulfill({contentType:'text/html',body:fs.readFileSync(process.env.QA_ENTRY)}));
  await context.route('**/house3d-api/requests',r=>r.abort()); // prevent side effects if this runs on older bytes
  const p=await context.newPage();p.setDefaultTimeout(30000);
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  const entry=await p.goto(root,{waitUntil:'domcontentloaded'});
  console.log('entry SHA256',hash(await entry.body()));
  const click=s=>p.locator(s).click();
  const wait=s=>p.locator(s).waitFor();
  await wait('#studio-entry');assert.equal(await p.locator('#ace').count(),0);
  await p.locator('#studio-entry input').fill('synthetic-invalid-test-password');
  await click('#studio-entry button');
  await p.waitForFunction(()=>document.querySelector('#studio-message').textContent.includes('didn’t match'));
  assert.equal(await p.locator('#ace').count(),0);
  assert.equal((await post(context,api,{action:'editor'})).status(),401);
  assert.equal((await post(context,api,{action:'submit'})).status(),401);
  console.log('cold gate; wrong password denied; editor and queue denied');
  const token=fs.readFileSync(0,'utf8').trim();
  const authorized=await post(context,api,{action:'editor',token});
  assert.equal(authorized.status(),200);
  const html=(await authorized.json()).html;console.log('protected editor SHA256',hash(html));
  await p.evaluate(([k,t])=>localStorage.setItem(k,t),[key,token]);
  const start=Date.now();await p.reload({waitUntil:'domcontentloaded'});
  await p.locator('#scene-list a').filter({hasText:'Live Oak'}).click();
  await wait('[data-ready=true]');assert.equal(await p.locator('input[type=password]').count(),0);
  console.log('remembered entry to model ready',Date.now()-start,'ms');
  const tab=async(name)=>{const target=p.locator(`[data-tab="${name}"]`).first(); if(!await target.isVisible()){await click('#tool-toggle');const group=await target.evaluate(e=>e.closest('.tool-items')?.id);if(group&&!await p.locator('#'+group).isVisible())await click(`[aria-controls="${group}"]`);}await target.click();};
  for(const name of ['materials','floor-studio','cabinets','yard','deck','bloom','estimate','shop','files','history-panel','objects','ace']){await tab(name);assert.equal(await p.locator('input[type=password]').count(),0,name);}
  await tab('add');
  for(const label of ['Original Test Cabinet','Untouched Test Cabinet']){await p.locator('#object-type').selectOption('cabinet');await p.locator('#object-label').fill(label);await click('#object-form button');}
  const state=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('live-oak-design-v1')));
  const before=await state();const [item,control]=before.objects;
  await p.locator('#object-list').selectOption(item.id,{force:true});
  await tab('ace');
  assert.match(await p.locator('#ace-selection').textContent(),/Original Test Cabinet/);
  await p.locator('#ace-request').fill('Rename this selected object to Pantry Bench. Only change its label, not its geometry or finish.');
  await p.evaluate(()=>document.querySelector('#ace-submit').addEventListener('click',()=>{window.qaStart=performance.now();const ob=new MutationObserver(()=>{if(document.querySelector('[data-ace-work-area=true]')){window.qaWork=performance.now();ob.disconnect();}});ob.observe(document.body,{attributes:true,subtree:true,attributeFilter:['data-ace-work-area']});},{once:true}));
  const statuses=[];p.on("request",r=>{if(r.url().endsWith("/interpret")&&r.method()==="POST")console.log("interpret selection",r.postDataJSON()?.selection?.map(x=>x.id));});p.on('response',async r=>{if(r.url()===api&&r.request().method()==='POST'){const a=r.request().postDataJSON()?.action;if(['submit','status','ack'].includes(a)){const out=await r.json().catch(()=>({}));statuses.push([a,out.status,out.id]);}}});
  const t=Date.now();await click('#ace-submit');await p.waitForFunction(()=>window.qaWork!=null,{},{timeout:7000}).catch(async e=>{console.log('result',await p.locator('#ace-result').textContent(),'errors',errors,'statuses',statuses);throw e;});
  const ms=await p.evaluate(()=>window.qaWork-window.qaStart);assert.ok(ms<1000);
  await p.waitForFunction(()=>document.querySelector('#ace-result')?.textContent.startsWith('Done:'),{},{timeout:25000}).catch(async e=>{console.log('result',await p.locator('#ace-result').textContent(),'statuses',statuses);throw e;});
  const after=await state();assert.deepEqual(after.objects[0],{...item,label:'Pantry Bench'});assert.deepEqual(after.objects[1],control);assert.equal(after.history.cursor,before.history.cursor+2); // one selection and one edit
  assert.equal(new Set(statuses.map(r=>r[2])).size,1);assert.ok(statuses.some(r=>r[1]==='done'));
  console.log('work area',Math.round(ms),'ms; final',Date.now()-t,'ms; statuses',statuses);
  await click('#ace-undo');assert.equal((await state()).objects[0].label,item.label);
  assert.equal((await post(context,api,{action:'revoke',token})).status(),200);
  assert.deepEqual(errors,[]);
 }finally{await b.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
