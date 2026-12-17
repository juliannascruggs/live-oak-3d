const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const fixtures=process.env.QA_FIXTURE&&JSON.parse(fs.readFileSync(process.env.QA_FIXTURE));
const url='https://designease.org/';
(async()=>{
for(const [name,engine,device] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']],['short-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}}]]){
 if(process.env.QA_ONLY&&process.env.QA_ONLY!==name)continue;
 const browser=await engine.launch(engine===chromium?{channel:'chromium'}:{});
 try{
 const page=await browser.newPage(device),get=id=>page.locator(`#lot-${id}`),errors=[];
 const click=(x,y)=>name==='desktop'?page.mouse.click(x,y):page.touchscreen.tap(x,y);
 page.on('pageerror',e=>errors.push(e.message));
 if(process.env.QA_STAGE)await page.route(url,r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
 if(fixtures){
  const headers={'Access-Control-Allow-Origin':url.slice(0,-1),'Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'POST,GET,OPTIONS'};
  await page.route('https://api.designease.org/house3d-api/scene**',r=>r.fulfill(r.request().method()==='OPTIONS'?{status:204,headers}:{headers,status:r.request().method()==='POST'?202:200,json:r.request().method()==='POST'?{lookup:'a'.repeat(32)}:fixtures}));
 }
 await page.goto(url,{waitUntil:'domcontentloaded'});
 assert.equal(await page.locator('#password').count(),0);
 await page.locator('#scene-address').fill('1208 Kinney Ave');await page.locator('#scene-form button[type=submit]').click();
 await page.waitForFunction(()=>document.querySelector('#lot-preview').dataset.ready==='true'||document.querySelector('#scene-status')?.innerText.includes('temporarily unavailable'),null,{timeout:90000});
 assert.ok(await get('preview').isVisible(),await page.locator('#scene-status').innerText());
 await get('propose').click();
 const pick=async name=>{await get('compare-link').click();await get('choices').getByRole('button',{name,exact:true}).click();await get('return').click();await page.evaluate(()=>window.scrollTo(0,0));};
 await pick('Stack House');
 assert.ok(await get('refine-open').isVisible(),'Point and edit is missing');
 const canvas=get('viewport').locator('canvas');
 // Geometry only: hide the on-model gesture hint (an overlay) while capturing the canvas pixels.
 const snap=async()=>{await page.evaluate(()=>{window.scrollTo(0,0);document.getElementById('lot-gesture-hint')?.style.setProperty('visibility','hidden');});await page.waitForTimeout(600);await page.evaluate(()=>window.scrollTo(0,0));await page.waitForTimeout(100);const h=crypto.createHash('sha256').update(await canvas.screenshot()).digest('hex');await page.evaluate(()=>document.getElementById('lot-gesture-hint')?.style.removeProperty('visibility'));return h;};
 const find=async(re,points)=>{
  await canvas.scrollIntoViewIfNeeded();const box=await canvas.boundingBox();
  for(const [u,v] of points){const x=box.x+box.width*u,y=box.y+box.height*v;
   if(await page.evaluate(([x,y])=>document.elementFromPoint(x,y)?.matches('#lot-viewport canvas'),[x,y]))await click(x,y);
   if(re.test(await get('refine-target').textContent()))return;
  }
  assert.fail(`No visible ${re} picked via real click/tap (last: ${await get('refine-target').textContent()})`);
 };
 const amt=()=>get('budget').textContent(), compare=()=>get('choices').getByRole('row',{name:/House-only estimate/}).textContent();
 const before=await amt(),row=await compare(),geom=await snap();
 const roof=[.31,.27,.23,.19,.15,.11,.35,.39,.44,.48,.52,.56,.60,.64,.68].flatMap(y=>[.50,.55,.45,.60,.40,.65,.35].map(x=>[x,y]));
 await find(/Stack House · (Roof|House)/,roof);
 const field=get('refine-text');await field.fill('make it a flat roof');await get('refine-preview').click();
 assert.match(await get('refine-status').textContent(),/Preview: Flat roof.*\$.*Not applied/);assert.equal(await amt(),before);assert.equal(await compare(),row);
 const fits=await page.evaluate(()=>{const r=id=>document.getElementById(id).getBoundingClientRect();return r('lot-viewport').top>=-1&&r('lot-refine-apply').bottom<=innerHeight&&r('lot-refine-discard').bottom<=innerHeight;});assert.ok(fits,'Preview and both decisions must be visible together');
 if(process.env.QA_SHOTS){await page.screenshot({path:`${process.env.QA_SHOTS}/refine-${name}-preview.png`});}
 assert.notEqual(await snap(),geom);assert.ok(await get('refine-apply').isEnabled());
 await get('refine-discard').click();await field.fill('add a moat');assert.ok(await get('refine-apply').isHidden());await get('refine-preview').click();
 assert.match(await get('refine-status').textContent(),/I can change/);assert.equal(await field.inputValue(),'add a moat');assert.equal(await snap(),geom);
 await field.fill('make it a flat roof');await get('refine-preview').click();await get('refine-discard').click();assert.equal(await snap(),geom);
 await get('refine-preview').click();await get('refine-apply').click();assert.match(await get('refine-status').textContent(),/Applied: Flat roof/);
 assert.notEqual(await amt(),before);assert.notEqual(await compare(),row);assert.equal(await field.inputValue(),'');
 if(process.env.QA_REAL_PHOTO){
  await get('photo-start').click();await get('photo-image').waitFor({timeout:135000});
  const data=await get('photo-image').evaluate(e=>({src:e.src,bottom:e.getBoundingClientRect().bottom,viewport:innerHeight,w:e.naturalWidth}));assert.ok(data.w>=600);
  if(name==='short-phone')assert.ok(data.bottom<=data.viewport+1);
  if(process.env.QA_SHOTS){fs.writeFileSync(`${process.env.QA_SHOTS}/render-${name}.jpg`,Buffer.from(data.src.split(',')[1],'base64'));await page.screenshot({path:`${process.env.QA_SHOTS}/photo-${name}.png`});}
  await get('photo-model').click();
 }
 await get('refine-undo').click();assert.equal(await amt(),before);assert.equal(await compare(),row);assert.equal(await snap(),geom);
 if(await get('context-view').isVisible())await get('context-view').click();
 const lot=[.48,.54,.58,.65,.70,.40,.35,.76].flatMap(y=>[.36,.44,.56,.62,.26,.66,.50,.72].map(x=>[x,y]));
 await find(/Lot spot/,lot);await field.fill('move the house here');await get('refine-preview').click();
 assert.match(await get('refine-status').textContent(),/Move to selected spot|estimated setback/);
 await pick('Courtyard L');await get('refine-open').click();await field.fill('make it two stories');await get('refine-preview').click();
 assert.match(await get('refine-status').textContent(),/Preview: Two stories.*(?:\+\$|more)/);await get('refine-apply').click();assert.match(await get('house-size').textContent(),/2 stories/);await get('refine-undo').click();assert.match(await get('house-size').textContent(),/1 story/);
 assert.deepEqual(errors,[]);console.log(`PASS ${name}: real canvas roof + lot taps, preview/price, stale refusal, discard, apply, geometry + estimate + Compare exact undo, two stories${fixtures?' (recorded lot)':' (public lookup)'}`);
 }finally{await browser.close();}
}
})().catch(e=>{console.error(e);process.exitCode=1;});