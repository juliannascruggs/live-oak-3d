const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const fs=require('node:fs');
const {studioLogin,studioRequest}=require('./studio-login.cjs');
const {chromium}=require(process.env.QA_PLAYWRIGHT||'playwright');
const base='https://designease.org/';
const scene='?scene=900-w-live-oak-st';
const api='https://api.designease.org/house3d-api/owner-ace';
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const proof=process.env.QA_SEED_FILE;
const key='live-oak-design-v1';
const expected=proof?JSON.parse(fs.readFileSync(proof,'utf8')):null;
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 let expectedHash;
 async function open(context,fresh=true){
  const p=await context.newPage();
  async function check(r){
   assert(r.ok());const shell=sha(await r.body()),editor=await studioLogin(p,{fresh});
   assert(editor);if(process.env.QA_SHA)assert.equal(editor,process.env.QA_SHA);
   if(expectedHash)assert.equal(editor,expectedHash);else expectedHash=editor;
   console.log(`entry=${shell} editor=${editor}`);
  }
  await check(await p.goto(base,{waitUntil:'domcontentloaded'}));
  const [r]=await Promise.all([p.waitForNavigation({waitUntil:'domcontentloaded'}),p.locator(`#scene-list a[href$="${scene}"]`).click()]);
  await check(r);await p.locator('body[data-ready=true] #viewport canvas').waitFor({timeout:60000});
  return p;
 }
 async function context(){
  const ctx=await browser.newContext({viewport:{width:1440,height:960},acceptDownloads:true,serviceWorkers:'block'});
  assert.deepEqual(await ctx.storageState(),{cookies:[],origins:[]});
  if(!proof)await ctx.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','1'));
  await ctx.route('**/*',route=>{
   const r=route.request();
   if(studioRequest(r)||['GET','HEAD','OPTIONS'].includes(r.method()))return route.continue();
   if(r.url()===api&&r.method()==='POST'){
    const {action,slot}=r.postDataJSON();
    if((proof&&action==='design_load'&&slot==='owner')||(!proof&&['design_load','design_save'].includes(action)&&slot==='scratch'))return route.continue();
   }
   return route.abort();
  });
  return ctx;
 }
 const files=async p=>{
  const tab=p.locator('[data-tab=files]');
  if(!await tab.isVisible()){if(!await p.locator('#tool-directory').isVisible())await p.locator('#tool-toggle').click();if(!await tab.isVisible())await p.locator('[aria-controls="group-project"]').click();}
  await tab.click();
 };
 const state=async p=>{
  await files(p);
  const [file]=await Promise.all([p.waitForEvent('download'),p.locator('#json').click()]);
  const data=JSON.parse(fs.readFileSync(await file.path(),'utf8'));await p.locator('#tool-close').click();return data;
 };
 try{
  const first=await context(),p=await open(first);
  if(proof){
   const opened=await state(p);
   assert.equal(opened.directEdits.length,expected.directEdits.length,'The previously saved design must open in the editor');
   assert.deepEqual(opened.directEdits,expected.directEdits);
   assert.equal(opened.history.entries.length,expected.history.entries.length);
   assert.equal(opened.history.cursor,expected.history.cursor);
   console.log(`PASS clean owner browser: ${opened.directEdits.length} exact design edits, ${opened.history.entries.length} History steps and cursor ${opened.history.cursor}`);return;
  }
  const label='Autosave proof '+Date.now();
  const save=p.waitForResponse(r=>r.url()===api&&r.request().method()==='POST'&&r.request().postDataJSON().action==='design_save',{timeout:15000});save.catch(()=>{});
  await p.locator('#tool-toggle').click();await p.locator('[aria-controls="group-design"]').click();await p.locator('[data-tab=add]').click();
  await p.locator('#object-label').fill(label);
  await p.locator('#object-form button[type=submit], #object-form button:not([type])').last().click();
  assert.match(await p.locator('#selection-label').innerText(),new RegExp(label));
  assert((await save).ok(),'An editor change must autosave without clicking Save');
  await p.getByText('Saved to studio',{exact:true}).waitFor();
  const second=await context(),q=await open(second);
  assert.equal((await state(q)).objects.find(o=>o.label===label)?.label,label);
  const cdp=await first.newCDPSession(p);
  await p.goto('about:blank');
  await cdp.send('Storage.clearDataForOrigin',{origin:new URL(base).origin,storageTypes:'all'});
  await p.close();const reset=await open(first);
  assert.equal((await state(reset)).objects.find(o=>o.label===label)?.label,label);
  async function jump(name) {
   const tab=q.locator('[data-tab=history-panel]');
   if(!await tab.isVisible()){if(!await q.locator('#tool-directory').isVisible())await q.locator('#tool-toggle').click();if(!await tab.isVisible())await q.locator('[aria-controls="group-project"]').click();}
   await tab.click();await q.locator('#history-list').getByRole('button',{name,exact:true}).click();
   await q.getByText('Saved to studio',{exact:true}).waitFor();await q.locator('#tool-close').click();
  }
  const reopened=await state(q);
  const added=reopened.history.entries.findIndex(e=>e.label===`Added ${label}`);assert(added>0,'Reopened History contains the specific edit');
  await jump(reopened.history.entries[added-1].label);
  assert(!(await state(q)).objects.some(o=>o.label===label));
  await jump(`Added ${label}`);
  assert((await state(q)).objects.some(o=>o.label===label));
 console.log('PASS automatic edit save, separate empty browser, reset/re-unlock, and restored History Undo/Redo.');
 }finally{await browser.close();}
})().catch(err=>{console.error(err.message);process.exitCode=1;});
