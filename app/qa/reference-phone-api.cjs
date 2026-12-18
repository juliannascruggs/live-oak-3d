// Focused real API regression: actual match-look module and phone WebKit file inputs.
// The local harness supplies the module's DOM, not a fake API or live editor.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const root=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const panel=html.match(/<section id="lot-look-panel"[\s\S]*?<\/section>/)[0];
(async()=>{
 const browser=await webkit.launch();
 try{
  for(const filename of process.argv.slice(2)){
   const page=await browser.newPage(devices['iPhone 13']);
   const origin='https://designease.org';
   await page.route(origin+'/reference-test',r=>r.fulfill({contentType:'text/html',body:`<button id="lot-look-open">Match a look</button>${panel}<script type="module">import {matchLook} from '/reference-module.js';matchLook(()=>{},look=>window.applied=look);</script>`}));
   await page.route(origin+'/reference-module.js',r=>r.fulfill({contentType:'text/javascript',path:path.join(root,'match-look.js')}));
   await page.goto(origin+'/reference-test');
   await page.locator('#lot-look-open').click();
   await page.locator('#lot-look-file').setInputFiles(filename);
   const status=page.locator('#lot-look-status');
   assert.equal(await page.locator('#lot-look-list li').count(),1,await status.textContent());
   assert(await page.locator('#lot-look-read').isEnabled(),await status.textContent());
   const post=page.waitForResponse(r=>r.url()==='https://api.designease.org/house3d-api/photo'&&r.request().method()==='POST',{timeout:65000});
   await page.locator('#lot-look-read').click();
   const response=await post;
   assert.equal(response.status(),202);
   const {id}=await response.json();
   await page.waitForFunction(()=>!document.querySelector('#lot-look-review').hidden||/couldn’t|busy|Use |too large/i.test(document.querySelector('#lot-look-status').textContent),{},{timeout:65000});
   assert(await page.locator('#lot-look-review').isVisible(),await status.textContent());
   assert.equal(await page.locator('#lot-look-chips select').count(),7);
   assert((await page.locator('#lot-look-chips input[type=color]').count())>=3);
   await page.locator('#lot-look-preview').click();
   const look=await page.evaluate(()=>window.applied);
   assert(look.palette.length>=3);
   console.log(JSON.stringify({filename:path.basename(filename),job:id,bytes:response.request().postDataBuffer().length,look}));
   await page.close();
  }
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
