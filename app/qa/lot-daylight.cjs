const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {PNG}=require(process.env.QA_PNG||'pngjs')
const {studioLogin}=require('./outcome/studio-login.cjs');
const url='https://designease.org/', out=process.env.QA_OUT;
const address='301 W 2nd St', api='https://api.designease.org/house3d-api/scene';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
(async()=>{
 assert.ok(out&&process.env.QA_SHA256,'QA_OUT and QA_SHA256 are required');
 if(process.env.QA_FIXTURE)console.log('Recorded real DEM; backend replay');else console.log('Real address service, no replay');
 await fs.mkdir(out,{recursive:true});let failures=0;
 for(const [kind,engine,profile] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['ipad',webkit,devices['iPad (gen 7) landscape']],['phone',webkit,devices['iPhone 13']]]){
  if(process.env.QA_ONLY&&!process.env.QA_ONLY.split(',').includes(kind))continue;
  const browser=await engine.launch(kind==='desktop'?{channel:'chromium'}:{});
  try{
   const page=await browser.newPage(profile),errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   if(process.env.QA_STAGE)await page.route(url,r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
   if(process.env.QA_FIXTURE){const fixture=JSON.parse(await fs.readFile(process.env.QA_FIXTURE));assert.equal(fixture.state,'ready');
    await page.route(api+'**',r=>r.request().method()==='POST'?r.fulfill({status:202,json:{lookup:'a'.repeat(32)}}):r.fulfill({json:fixture}));}
   const root=await page.goto(url,{waitUntil:'domcontentloaded'});assert.equal(sha(await root.body()),process.env.QA_SHA256);
   const editorHash=await studioLogin(page);if(editorHash)console.log('Protected editor SHA-256:',editorHash);
   await page.locator('#scene-address').fill(address);await page.locator('#scene-form button[type=submit]').click();
   try{await page.locator('#lot-preview[data-ready=true]').waitFor({timeout:95000});}catch(e){throw Error((await page.locator('#scene-status').innerText())+' '+(await page.locator('#scene-address-error').textContent()),{cause:e});}
   assert.match(await page.locator('#lot-address').innerText(),/^301 W 2nd St/i);
   const canvas=page.locator('#lot-viewport canvas'), label=page.locator('#lot-map-label'), toggle=page.locator('#lot-outline');
   const settle=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   const capture=async()=>{await settle();return PNG.sync.read(await canvas.screenshot({scale:'css'}));};
   await fs.writeFile(`${out}/${kind}-canvas.png`,PNG.sync.write(await capture()));
   await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:`${out}/${kind}-on.png`,scale:'css'});
   const labelOn=await label.isVisible();const labelText=labelOn?await label.innerText():'';const labelBox=labelOn?await label.boundingBox():null;
   const on=await capture();assert.equal(await toggle.getAttribute('aria-pressed'),'true');
   await toggle.click();assert.equal(await toggle.getAttribute('aria-pressed'),'false');const off=await capture();assert.ok(!(await label.isVisible()),'label must not float over an unlabeled parcel');
   await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:`${out}/${kind}-off.png`,scale:'css'});
   await toggle.click();assert.equal(await toggle.getAttribute('aria-pressed'),'true');const restored=await capture();assert.deepEqual(restored.data,on.data,'restoring the outline must restore the exact pixels');
   let soft=0,line=0,sum=0,lo=0,hi=0,ground=0;
   for(let i=0;i<on.data.length;i+=4){const delta=Math.max(...[0,1,2].map(k=>Math.abs(on.data[i+k]-off.data[i+k])));if(delta>=8&&delta<45)soft++;if(delta>=50)line++;
    const [r,g,b]=off.data.subarray(i,i+3);if(g>=r&&g>b+8){const y=.2126*r+.7152*g+.0722*b;sum+=y;ground++;lo+=y<125;hi+=y>155;}}
   console.log({kind,meanGround:sum/ground,ground,lo,hi,line,soft,labelText});
   assert.ok(ground>on.width*on.height*.18&&sum/ground>=105&&sum/ground<=195,'a substantial part of the scene must be terrain in the normal daylight range');
   assert.ok(line>120&&soft>on.width*on.height*.012,'strong line and separate interior tint must both change');
   assert.match(labelText,/^Lot · 1\.74 ac$/);assert.ok(labelBox.y>=0&&labelBox.y+labelBox.height<=profile.viewport.height&&labelBox.x>=0&&labelBox.x+labelBox.width<=profile.viewport.width,'label fully in viewport');
   await page.locator('#lot-reset').click();await page.locator('#lot-propose').click();
   await page.locator('#lot-choices table thead button').first().waitFor({timeout:12000});assert.ok(await page.locator('#lot-choices table thead button').count()>=2);
   assert.match(await canvas.getAttribute('aria-label'),/concept on the mapped terrain/);
   await page.evaluate(()=>scrollTo(0,0));await settle();await page.screenshot({path:`${out}/${kind}-concept.png`,scale:'css'});
   await page.locator('#lot-only').click();await label.waitFor({timeout:5000});
   await page.locator('#lot-back').click();assert.ok(await page.locator('#scene-address').isVisible());
   assert.deepEqual(errors,[]);if(kind==='desktop'&&process.env.QA_SCREENSHOT)await fs.copyFile(`${out}/${kind}-on.png`,process.env.QA_SCREENSHOT);console.log(`PASS ${kind}: daylight, line/tint/label, exact restore, proposals, Lot only and Back`);
  }catch(e){failures++;console.error(`FAIL ${kind}`,e.message);}
  finally{await browser.close();}
 }
 if(failures)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;});
