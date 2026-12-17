const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const url='https://designease.org/';
(async()=>{
for(const [name,engine,device] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']],['short-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}}]]){
 if(process.env.QA_ONLY&&name!==process.env.QA_ONLY)continue;
 const browser=await engine.launch(engine===chromium?{channel:'chromium'}:{});
 try{
 const page=await browser.newPage(device),get=id=>page.locator(`#lot-${id}`),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 if(process.env.QA_STAGE)await page.route(url,r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
 const read={cladding:'brick',roof:'metal',frames:'black',trim:'cedar',roofCharacter:'flat',landscape:'native grasses',mood:'dark-dramatic',palette:[{name:'Brick red',hex:'#ad5948'},{name:'Dark oak',hex:'#68412a'},{name:'Ink',hex:'#232625'}]};
 if(!process.env.QA_REAL) await page.route('https://api.designease.org/house3d-api/photo**',r=>{const headers={'Access-Control-Allow-Origin':url.slice(0,-1),'Access-Control-Allow-Headers':'Content-Type, X-Concept-Style','Access-Control-Allow-Methods':'POST,GET,OPTIONS'};const req=r.request();if(req.method()==='OPTIONS')return r.fulfill({status:204,headers});if(req.method()==='POST'){assert.equal(req.postDataJSON().length,1);return r.fulfill({status:202,headers,json:{id:'b'.repeat(32)}});}return r.fulfill({headers,json:{status:'reference',look:read}});});
 await page.goto(url,{waitUntil:'domcontentloaded'});
 await page.locator('#scene-address').fill('1208 Kinney Ave');await page.locator('#scene-form button[type=submit]').click();
 await page.waitForFunction(()=>document.querySelector('#lot-preview').dataset.ready==='true',{},{timeout:90000});
 await get('propose').click();await get('compare-link').click();await get('choices').getByRole('button',{name:'Stack House',exact:true}).click();await get('return').click();
 assert.ok(await get('look-open').isVisible(),'Match a look is missing');
 const budget=()=>get('budget').textContent();const comparison=()=>get('choices').getByRole('row',{name:/House-only estimate/}).textContent();
 const canvas=get('viewport').locator('canvas'),snap=async()=>{await page.evaluate(()=>window.scrollTo(0,0));await page.waitForTimeout(200);return createHash('sha256').update(await canvas.screenshot()).digest('hex');};
 const before=await budget(),row=await comparison(),pixels=await snap();
 await get('look-open').click();
 if(process.env.QA_URL) {await get('look-panel').locator('summary').click();await get('look-url').fill(process.env.QA_URL);await get('look-add-link').click();}
 else await get('look-file').setInputFiles(process.env.QA_REF);
 await get('look-read').click();await get('look-chips').waitFor({timeout:65000});
 const color=get('look-chips').getByRole('button',{name:/Remove trim color/i});await color.click();
 if(!process.env.QA_REAL)assert.equal(await color.count(),0);
 if(process.env.QA_SHOTS)await page.screenshot({path:`${process.env.QA_SHOTS}/match-${name}-chips.png`});
 await get('look-preview').click();assert.match(await get('refine-status').textContent(),/Preview: Matched look.*\$.*Not applied/);
 assert.equal(await budget(),before);assert.equal(await comparison(),row);
 const fits=await page.evaluate(()=>[...document.querySelectorAll('#lot-refine-decision button')].every(b=>b.getBoundingClientRect().bottom<=innerHeight&&b.getBoundingClientRect().height>=44));assert.ok(fits);
 if(process.env.QA_SHOTS)await page.screenshot({path:`${process.env.QA_SHOTS}/match-${name}-preview.png`});
 assert.notDeepEqual(await snap(),pixels);
 await get('refine-apply').click();assert.match(await get('refine-status').textContent(),/Applied: Matched look/);assert.notEqual(await comparison(),row);
 if(process.env.QA_REAL){await get('photo-start').click();await get('photo-image').waitFor({timeout:135000});const img=get('photo-image');assert.ok(await img.evaluate(e=>e.naturalWidth>600));if(process.env.QA_SHOTS)await page.screenshot({path:`${process.env.QA_SHOTS}/match-${name}-photo.png`});await get('photo-model').click();}
 await get('refine-undo').click();assert.equal(await budget(),before);assert.equal(await comparison(),row);assert.deepEqual(await snap(),pixels);
 assert.deepEqual(errors,[]);console.log(`PASS ${name}: reference, editable chips, priced preview, apply, ${process.env.QA_REAL?'decoded AI render, ':''}exact model and estimate Undo`);
 }finally{await browser.close();}
}
})().catch(e=>{console.error(e);process.exitCode=1;});
