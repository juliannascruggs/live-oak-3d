// Live protected studio, real terrain, disposable browser-local Keep.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {studioLogin,studioRequest}=require('./outcome/studio-login.cjs');
const sha=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const stage=process.env.QA_STAGE_EDITOR, out=process.argv[2];
(async()=>{fs.mkdirSync(out,{recursive:true});for(const device of ['desktop','phone']){
 const phone=device==='phone',browser=phone?await webkit.launch():await chromium.launch({channel:'chromium'});
 try{const ctx=await browser.newContext({...phone?devices['iPhone 13']:{},viewport:phone?{width:390,height:844}:{width:1440,height:900},serviceWorkers:'block'});
 await ctx.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','off'));
 const denied=[];await ctx.routeWebSocket('**/*',w=>w.close());
 await ctx.route('**/*',async r=>{const q=r.request(),u=new URL(q.url());if(stage&&studioRequest(q)&&q.method()==='POST'&&q.postDataJSON().action==='editor'){const response=await r.fetch();return r.fulfill({response,json:{...await response.json(),html:fs.readFileSync(stage,'utf8')}});}if(studioRequest(q)||['GET','HEAD'].includes(q.method())||(u.origin==='https://api.designease.org'&&u.pathname==='/house3d-api/scene'&&['POST','OPTIONS'].includes(q.method())))return r.continue();denied.push(q.method()+' '+u.pathname);return r.abort();});
 const page=await ctx.newPage();page.setDefaultTimeout(15000);const g=id=>page.locator('#lot-'+id),press=s=>page.locator(s)[phone?'tap':'click'](),shot=name=>page.screenshot({path:path.join(out,device+'-'+name+'.png'),animations:'disabled'});
 const shell=await page.goto('https://designease.org/',{waitUntil:'domcontentloaded'}),entry=sha(await shell.body()),editor=await studioLogin(page,{fresh:true});assert.equal(editor,process.env.QA_SHA||sha(fs.readFileSync(stage)));
 const reopen=async()=>{const payload=page.waitForResponse(r=>studioRequest(r.request())&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor');payload.catch(()=>{});const s=await page.reload({waitUntil:'domcontentloaded'});assert.equal(sha(await s.body()),entry);assert.equal(sha((await (await payload).json()).html),editor);};
 await page.locator('#scene-address').fill('1208 Kinney Ave Austin TX');await press('#scene-form button[type=submit]');await page.locator('#lot-preview[data-ready=true]').waitFor({timeout:120000});console.log(device,await g('address').innerText(),await g('area').innerText(),await g('relief').innerText());await press('#lot-propose');await g('choices').getByRole('button',{name:'Stack House',exact:true})[phone?'tap':'click']();await press('#lot-return');
  await press('#lot-plan-open');const svg=g('plan-svg');await svg.waitFor();
  const kitchen=()=>svg.locator('[data-room]').filter({has:page.locator('title',{hasText:/^Bedroom 1$/})});
  const rect=()=>kitchen().locator('rect').first().getAttribute('height');
  const hit=async id=>assert.ok(await g(id).evaluate(e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=Math.min(innerHeight,visualViewport.height)&&r.height>=44&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}),id+' is not fully tappable');
  const headline=async(phase=false)=>{
   if(device!=='phone')return;
   for(const [width,height] of phase?[[390,844]]:[[375,667],[390,844]]){
    if(page.viewportSize().width!==width||page.viewportSize().height!==height)await page.setViewportSize({width,height});
    const b=g('budget-toggle');await b.scrollIntoViewIfNeeded();
    const fit=await b.evaluate(e=>{const r=document.createRange();r.selectNodeContents(e);const b=e.getBoundingClientRect();return [...r.getClientRects()].every(x=>x.left>=b.left&&x.right<=Math.min(b.right,innerWidth)-14);});
    assert.ok(fit,`Estimate headline clips at ${width}x${height}`);
    assert.match(await b.innerText(),/^House: .*\nProject estimate: /);
   }
  };
  const original=await rect(),budget=await g('project-total').textContent();
  const reconcile=async()=>{const v=await page.evaluate(()=>{const numbers=s=>[...s.matchAll(/-?\$[\d,]+/g)].map(m=>Number(m[0].replace(/[$,]/g,'')));const total=numbers(document.querySelector('#lot-project-total').textContent),sum=[0,0];for(const td of document.querySelectorAll('#lot-project-table tbody tr[data-line] td')){const a=numbers(td.textContent);if(a.length){sum[0]+=a[0];sum[1]+=a.at(-1)}}return {total,sum}});assert.deepEqual(v.sum,v.total);};await reconcile();await headline();await shot('plan');
  await kitchen()[device==='phone'?'tap':'click']();assert.match(await g('refine-target').innerText(),/Bedroom 1/);await g('refine-text').fill('make this bigger');await press('#lot-refine-preview');assert.match(await g('refine-status').innerText(),/Preview: Resize Bedroom 1/);assert.notEqual(await rect(),original);assert.equal(await g('project-total').textContent(),budget);await headline(true);await hit('refine-apply');await hit('refine-discard');await shot('plan-preview');
  await press('#lot-refine-discard');assert.equal(await rect(),original);await g('refine-text').fill('make this incredible');await press('#lot-refine-preview');assert.match(await g('refine-status').innerText(),/Try/);assert.equal(await g('refine-text').inputValue(),'make this incredible');
  await g('refine-text').fill('make this bigger');await press('#lot-refine-preview');await press('#lot-refine-apply');assert.notEqual(await rect(),original);const applied=await g('project-total').textContent();assert.notEqual(applied,budget);await reconcile();await headline(true);await shot('plan-applied');
  await press(device==='phone'?'#lot-budget-toggle':'#lot-budget-see');assert.ok(await g('project').evaluate(e=>e.open));await shot('budget-breakdown');await press('#lot-project summary');await press('#lot-keep');await reopen();await page.locator('#lot-preview[data-ready=true]').waitFor();await press('#lot-plan-open');assert.notEqual(await rect(),original);assert.equal(await g('project-total').textContent(),applied);await reconcile();await press('#lot-refine-undo');assert.equal(await rect(),original);assert.equal(await g('project-total').textContent(),budget);await svg.locator('[data-room]').filter({has:page.locator('title',{hasText:/^Living$/})})[device==='phone'?'tap':'click']();await g('refine-text').fill('add a bedroom here');await press('#lot-refine-preview');assert.match(await g('refine-status').innerText(),/Preview: Add a bedroom/);assert.ok(await svg.locator('[data-room$=added-bedroom]').count());await shot('add-bedroom-preview');await press('#lot-refine-discard');assert.equal(await svg.locator('[data-room$=added-bedroom]').count(),0);await press('#lot-refine-close');await press('#lot-plan-level-next');assert.match(await svg.textContent(),/Family room/);await press('#lot-photo-model');assert.ok(await g('viewport').locator('canvas').isVisible());

 assert.deepEqual(denied,[]);const receipt={device,entry,editor,stage:!!stage,original,estimate:budget,applied,denied};fs.writeFileSync(path.join(out,device+'.json'),JSON.stringify(receipt,null,2));console.log('PASS',receipt);
 }finally{await browser.close();}}})().catch(e=>{console.error(e);process.exitCode=1;});
