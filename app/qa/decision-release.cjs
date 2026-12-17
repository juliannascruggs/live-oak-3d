// Walk the real UI in a disposable browser. QA_STAGE selects exact packaged bytes;
// omit it for the public visitor journey. Only staged runs stub external services.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const origin='https://designease.org';
const cases={desktop:[chromium,{viewport:{width:1440,height:900}},'1208 Kinney Ave'],phone:[webkit,{...devices['iPhone 13'],viewport:{width:390,height:844}},'4509 Avenue D'],small:[webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}},'1208 Kinney Ave']};
const cors={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'POST,GET,OPTIONS'};
(async()=>{
 let pass=0,fail=0;
 for(const device of (process.env.QA_ONLY||'desktop,phone,small').split(',')){
  const [engine,options,address]=cases[device];
  const browser=await engine.launch(engine===chromium?{channel:'chromium'}:{});
  try{
   const page=await browser.newPage({...options,reducedMotion:'reduce',serviceWorkers:'block'}),errors=[];
   page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(8000);
   const stage=process.env.QA_STAGE;
   if(stage){
    await page.route(url=>url.origin===origin&&url.pathname==='/',r=>r.fulfill({path:stage,contentType:'text/html'}));
    const terrain=JSON.parse(fs.readFileSync(`${__dirname}/budget-fixtures/1208.json`));
    terrain.bundle.site.address=`${address}, Austin, TX`;
    if(device==='phone')delete terrain.bundle.site.context.buildings;
    await page.route('**/house3d-api/scene**',r=>r.fulfill({headers:cors,...(r.request().method()==='OPTIONS'?{status:204}:r.request().method()==='POST'?{status:202,json:{lookup:'a'.repeat(32)}}:{json:terrain})}));
    await page.route('**/house3d-api/photo**',r=>r.fulfill({headers:cors,...(r.request().method()==='OPTIONS'?{status:204}:r.request().method()==='POST'?{status:202,json:{id:'a'.repeat(32)}}:{json:{status:'reference',look:{palette:[],cladding:'stone'}}})}));
   }
   const l=s=>page.locator(s),tap=s=>l(s).click(),text=s=>l(s).innerText(),budget=()=>l('#lot-project-total').textContent();
   const check=async(name,fn)=>{try{await fn();pass++;console.log('PASS',device,name);}catch(e){fail++;console.error('FAIL',device,name,e.message);}};
   const shot=async name=>{if(process.env.QA_SHOTS){await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));await page.screenshot({path:`${process.env.QA_SHOTS}/${device}-${name}.png`});}};
   const visible=async(...selectors)=>{
    const failures=await page.evaluate(ss=>ss.flatMap(s=>{
     const e=document.querySelector(s),r=e?.getBoundingClientRect(),v=visualViewport;
     const hit=(x,y)=>e?.contains(document.elementFromPoint(x,y));
     return r&&r.width&&r.height&&r.top>=v.offsetTop-1&&r.bottom<=v.offsetTop+v.height+1&&r.left>=-1&&r.right<=v.width+1&&hit(r.left+r.width/2,r.top+r.height/2)?[]:[[s,r?.toJSON(),v.height]];
    }),selectors);
    assert.deepEqual(failures,[],'fully visible and tappable before any test scroll');
   };
   const noCut=async()=>{
    const cut=await page.evaluate(()=>[...document.querySelectorAll('#lot-preview :is(button,a,summary)')].filter(e=>{
     const r=e.getBoundingClientRect();return r.height&&r.top<innerHeight-1&&r.bottom>innerHeight+1;
    }).map(e=>[e.id,e.textContent.trim()]));
    assert.deepEqual(cut,[],'control clipped on entry to state');
   };
   const decision=async(name,before)=>{
    await shot(`${name}-decision`);
    await check(`${name} decision`,async()=>{
     await visible('#lot-budget-bar','#lot-budget-decision','#lot-viewport canvas','#lot-refine-apply','#lot-refine-discard');
     assert.match(await text('#lot-budget-decision'),/Preview.*\$/);
     assert.equal(await budget(),before);
     assert.equal(await l('#lot-refine-preview').isVisible(),false);
     assert.equal(await l('#lot-keep').isVisible(),false);
     await noCut();
    });
   };
   await page.goto(origin+'/',{waitUntil:'domcontentloaded'});
   await l('#scene-address').fill(address);await tap('#scene-form button[type=submit]');
   await l('#lot-preview[data-ready=true]').waitFor({timeout:74000});
   await tap('#lot-propose');
   await check('concept entry',async()=>{await visible('#lot-refine-open','#lot-try','#lot-photo-model','#lot-photo-start');await noCut();});
   await shot('concept');
   await tap('#lot-compare-link');await tap('#lot-choices button:text-is("Courtyard L")');await tap('#lot-return');
   await tap('#lot-refine-open');await shot('roof-before-preview');
   const before=await budget();
   await l('#lot-refine-text').fill('make it a flat roof');await tap('#lot-refine-preview');
   await decision('roof',before);
   await tap('#lot-refine-apply');const after=await budget();assert.notEqual(after,before);
   await tap('#lot-keep');assert.match(await text('#lot-keep-status'),/Saved on this browser/);
   await tap('#lot-back');await tap('#scene-list a:has-text("Courtyard L")');
   await page.reload({waitUntil:'domcontentloaded'});await l('#lot-preview[data-ready=true] canvas').waitFor();
   assert.equal(await budget(),after);assert.match(await l('#lot-project-table tbody').textContent(),/Flat roof/);
   await check('reopened controls',async()=>{await visible('#lot-refine-open','#lot-try','#lot-keep');await noCut();});
   await shot('reopened');
   await tap('#lot-refine-undo');assert.equal(await budget(),before);
   await tap('#lot-refine-open');await l('#lot-refine-text').fill('make it a flat roof');await tap('#lot-refine-preview');
   await decision('kept-roof',before);await tap('#lot-refine-discard');
   await check('discard keeps only the earlier applied edit unsaved',async()=>{
    assert.equal(await budget(),before);
    assert.match(await text('#lot-refine-status'),/^Preview discarded\./);
    assert.doesNotMatch(await text('#lot-refine-status'),/Your design is unchanged/);
    assert.equal(await l('#lot-keep-status').isVisible(),false);
    assert.equal(await text('#lot-keep'),'Save changes to kept design');
   });
   await shot('kept-discarded');
   if(stage){
    await tap('#lot-shop-open');await shot('shop-before-preview');
    await tap('#lot-shop-list li:has-text("Lyon Valley") button');await decision('shop',before);
    await tap('#lot-refine-apply');assert.notEqual(await budget(),before);await tap('#lot-refine-undo');assert.equal(await budget(),before);
    await tap('#lot-look-open');await shot('reference-before-preview');
    await tap('#lot-look-inputs summary');await l('#lot-look-url').fill('https://example.com/reference.jpg');await tap('#lot-look-add-link');await tap('#lot-look-read');
    await l('#lot-look-review:not([hidden])').waitFor();
    await l('#lot-look-chips select').first().selectOption({index:1});await tap('#lot-look-preview');await decision('reference',before);
    await tap('#lot-refine-discard');assert.equal(await budget(),before);
   }
   assert.deepEqual(errors,[]);console.log('PASS',device,'apply / save / reload / undo');
  }catch(e){fail++;console.error('ERROR',device,e.stack);}finally{await browser.close();}
 }
 console.log(`TOTAL ${pass} passed ${fail} failed`);process.exitCode=fail||!pass?1:0;
})().catch(e=>{console.error(e);process.exitCode=1;});
