// Set QA_STAGE to a packaged HTML file. Omit it for live; QA_FIXTURES=1 enables recorded terrain.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const origin='https://designease.org';
const cases={desktop:[chromium,{viewport:{width:1440,height:900}},'1208 Kinney Ave'],phone:[webkit,{...devices['iPhone 13'],viewport:{width:390,height:844}},'4509 Avenue D'],small:[webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}},'1208 Kinney Ave']};
(async()=>{let failed=0;
for(const d of (process.env.QA_ONLY||'desktop,phone,small').split(',')){
 const [engine,opts,address]=cases[d],browser=await engine.launch(engine===chromium?{channel:'chromium'}:{});
 try{
 const p=await browser.newPage(opts), errors=[];p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(8000);
 const tap=s=>p.locator(s).click(), txt=s=>p.locator(s).innerText();
 const sheet=process.env.QA_SHOTS;
 const shot=async n=>{if(sheet)await p.screenshot({path:`${sheet}/${d}-${n}.png`});};
 if(process.env.QA_STAGE)await p.route(u=>u.origin===origin&&u.pathname==='/',r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
 if(process.env.QA_FIXTURES){const data=JSON.parse(fs.readFileSync(`${__dirname}/budget-fixtures/1208.json`));if(d==='phone'){data.bundle.site.address='4509 Avenue D, Austin, TX';delete data.bundle.site.context.buildings;}await p.route('**/house3d-api/scene**',r=>{const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type'};return r.request().method()==='POST'?r.fulfill({status:202,headers,json:{lookup:'a'.repeat(32)}}):r.fulfill({headers,json:data});});}
 await p.goto(origin+'/',{waitUntil:'domcontentloaded'});await p.locator('#scene-address').fill(address);await tap('#scene-form button[type=submit]');
 await p.waitForFunction(()=>document.querySelector('#lot-preview').dataset.ready==='true'||/unavailable|couldn|too long|not find|outside|too many/i.test(document.querySelector('#scene-status').innerText),null,{timeout:74000});
 assert.ok(await p.locator('#lot-preview canvas').isVisible(),await txt('#scene-status'));await tap('#lot-propose');
 const geom=async selectors=>p.evaluate(ss=>ss.map(s=>{const r=document.querySelector(s)?.getBoundingClientRect();return r?[r.top,r.bottom,innerHeight]:null;}),selectors);
 const inFrame=async (...ss)=>{const rs=await geom(ss);rs.forEach((r,i)=>assert.ok(r&&r[0]>=-1&&r[1]<=r[2]+1&&r[1]-r[0]>=20,`${ss[i]} out of frame: ${JSON.stringify(rs)}`));for(let i=1;i<rs.length;i++)assert.ok(rs[i-1][1]<=rs[i][0]+2,`overlap: ${ss}: ${JSON.stringify(rs)}`);};
 const check=async(name,fn)=>{try{await fn();console.log('PASS',d,name);}catch(e){failed++;console.error('FAIL',d,name,e.message);}};
 await check('demolition disclosed',async()=>{const demo=p.locator('#lot-project-table tr[data-line=demolition]');assert.equal(await demo.count(),1);if(d==='phone'){assert.match(await demo.textContent(),/Existing structures.*unverified.*demolition not priced/i);assert.doesNotMatch(await demo.locator('td').textContent(),/\$/);assert.match(await txt('#lot-budget-scope'),/Demolition not priced/i);}else assert.match(await demo.textContent(),/Demolition/i);assert.match(await txt('#lot-budget-scope'),/not a zoning check/i);});
 await tap('#lot-compare-link');await tap('#lot-choices button:text-is("Courtyard L")');await tap('#lot-return');await tap('#lot-refine-open');
 await check('edit dock',async()=>{await inFrame('#lot-budget-bar','#lot-viewport','#lot-refine-text','#lot-refine-preview');const roof=await p.locator('#lot-part-cues [data-part=Roof]').boundingBox();assert.ok(roof,'roof cue');if(d==='desktop')await p.mouse.click(roof.x+roof.width/2,roof.y+roof.height/2);else await p.touchscreen.tap(roof.x+roof.width/2,roof.y+roof.height/2);await inFrame('#lot-budget-bar','#lot-viewport','#lot-refine-text','#lot-refine-preview');assert.match(await txt('#lot-refine-target'),/Roof/);await shot('edit');});
 const budget=()=>p.locator('#lot-project-total').textContent(),before=await budget();
 await p.locator('#lot-refine-text').fill('make it a flat roof');await tap('#lot-refine-preview');
 const pinned=async()=>{await inFrame('#lot-budget-bar','#lot-viewport','#lot-refine-decision');assert.match(await txt('#lot-budget-decision'),/Preview.*\$/);assert.equal(await budget(),before);};
 await check('roof decision pinned',async()=>{await pinned();await shot('roof');});await tap('#lot-refine-apply');const after=await budget();assert.notEqual(after,before);
 await check('keep and reopen',async()=>{assert.match(await txt('#lot-keep-status'),/Not saved yet/);await tap('#lot-keep');assert.match(await txt('#lot-keep-status'),/Saved on this browser/);await tap('#lot-back');await tap('#scene-list a:has-text("Courtyard L")');await p.reload({waitUntil:'domcontentloaded'});await p.locator('#lot-preview canvas').waitFor();assert.match(await txt('#lot-mode'),/COURTYARD L/);assert.equal(await budget(),after);assert.match(await p.locator('#lot-project-table tr[data-line=changes]').textContent(),/Flat roof/);await shot('reopen');await tap('#lot-refine-undo');assert.equal(await budget(),before);assert.match(await txt('#lot-keep-status'),/Unsaved changes/);});
 if(await budget()===before){await tap('#lot-shop-open');await p.locator('#lot-shop-list li',{hasText:'Lyon Valley'}).getByRole('button',{name:/^Preview/}).click();await check('shop decision pinned',async()=>{await pinned();await shot('shop');});await tap('#lot-refine-discard');}
 await tap('#lot-look-open');await check('reference editing pinned',async()=>{await inFrame('#lot-budget-bar');assert.match(await txt('#lot-budget-scope'),/not a zoning check/i);await shot('reference');});
 assert.deepEqual(errors,[]);
 }catch(e){failed++;console.error('ERROR',d,e.stack);}finally{await browser.close();}
}console.log(`TOTAL failures ${failed}`);process.exitCode=failed?1:0;})().catch(e=>{console.error(e);process.exitCode=1;});
