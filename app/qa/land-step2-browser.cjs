const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs');
const digest=b=>crypto.createHash('sha256').update(b).digest('hex');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{
 const mobile=process.env.QA_MOBILE, b=await (mobile?webkit:chromium).launch(mobile?{}:{channel:'chromium'});
 try{
  const p=await b.newPage(mobile?devices['iPad Pro 11']:{viewport:{width:1440,height:900}}), errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  const stage=process.env.QA_STAGE&&fs.readFileSync(process.env.QA_STAGE,'utf8');
  if(stage)await p.route('https://api.designease.org/house3d-api/owner-ace',async route=>{
   if(route.request().method()!=='POST'||route.request().postDataJSON().action!=='editor')return route.continue();
   const response=await route.fetch();if(!response.ok())return route.fulfill({response});
   return route.fulfill({response,json:{html:stage}});
  });
  const r=await p.goto(process.env.QA_URL||'https://designease.org/',{waitUntil:'domcontentloaded'});
  const entrySha=digest(await r.body());
  const form=p.locator('#studio-entry');assert.ok(await form.isVisible(),'Cold session must show one studio lock');
  const response=p.waitForResponse(r=>r.url().endsWith('/house3d-api/owner-ace')&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor');
  const ref=process.env.QA_STUDIO_REF;if(!ref)throw Error('Set QA_STUDIO_REF to the authorized vault reference');
  let password=execFileSync(`${process.env.HOME}/.hermes/bin/op-cli`,['read',ref],{encoding:'utf8',timeout:15000}).trimEnd();
  try{await form.locator('input[type=password]').fill(password);}catch{throw Error('Studio credential could not be filled');}finally{password='';}
  await form.getByRole('button',{name:'Open studio'}).click();
  const payload=await (await response).json();assert.ok(payload.html?.startsWith('<!doctype html>'));
  const sha=digest(payload.html);if(process.env.QA_SHA)assert.equal(sha,process.env.QA_SHA);
  await p.locator('#scene-address').waitFor();
  await p.locator('#scene-address').fill(process.env.QA_ADDRESS||'1805 Barbara St');
  await p.locator('#scene-form button[type=submit]').click();
  await p.locator('#lot-preview[data-ready=true]').waitFor({timeout:75000});
  if(process.env.QA_RED){assert.equal(await p.locator('#lot-program').count(),1,'Missing buyer program on the looked-up lot');return;}
  const click=id=>p.locator('#'+id).click();
  await click('lot-program-open');
  await p.locator('#lot-brief').fill('3 bed 2 bath, $900K all in');
  await click('lot-brief-read');
  assert.equal(await p.locator('#lot-beds').inputValue(),'3');
  assert.equal(await p.locator('#lot-baths').inputValue(),'2');
  assert.equal(await p.locator('#lot-cap').inputValue(),'900000');
  await p.locator('#lot-land').fill('200000');
  const started=Date.now();await click('lot-program-submit');
  const compare=p.locator('#lot-choices');
  await compare.waitFor({timeout:20000});
  assert.ok(Date.now()-started<20000);
  assert.match(await p.locator('#lot-zoning').innerText(),/City of Austin zoning: SF-[123]/);
  const cells=row=>p.getByRole('row',{name:row}).getByRole('cell');
  const rows=await cells(/^Priced project estimate/).allTextContents();assert.ok(rows.length>=3,rows.join('\n'));
  assert.ok(new Set(rows).size>=3);
  assert.match(await p.locator('#lot-cost-scope').innerText(),/entered land price is included/);
  const initialNext=await p.locator('#lot-refine-open').boundingBox();
  assert.ok(initialNext&&initialNext.y+initialNext.height<=await p.evaluate(()=>innerHeight),`Edit action must fit the first view: ${JSON.stringify(initialNext)}`);
  for(const row of rows){assert.match(row,/Likely \$[\d,]+/);assert.match(row,/\$900,000/);}
  const choices=compare.locator('thead button');
  for(let i=0;i<rows.length;i++){
   await choices.nth(i).click();
   await p.locator('#lot-project').evaluate(e=>e.open=true);
   const text=await p.locator('#lot-project-total').innerText();
   assert.ok(rows[i].includes(text),`${rows[i]} vs ${text}`);
   assert.match(await p.locator('#lot-project-likely').innerText(),/\$[\d,]+/);
  }
  await p.locator('#lot-project').evaluate(e=>e.open=false);
  await click('lot-only');
  assert.match(await p.locator('#lot-setbacks').innerText(),/setback envelope/i);
  await choices.first().click();
  await click('lot-keep');
  const design=await p.evaluate(()=>JSON.parse(localStorage.getItem('designease-kept-v1:'+new URL(location.href).searchParams.get('design'))));
  for(const h of design.houses){assert.ok(h.height<=design.rules.height);assert.ok(h.metrics.roof<=design.rules.coverage*design.bundle.site.lot_area_sqft);assert.ok(h.metrics.impervious<=design.rules.impervious*design.bundle.site.lot_area_sqft);if(design.rules.gross)assert.ok(h.metrics.gross<=design.rules.gross);}
  await p.reload({waitUntil:'domcontentloaded'});
  await p.locator('#lot-preview[data-ready=true]').waitFor({timeout:25000});
  assert.deepEqual(await cells(/^Priced project estimate/).allTextContents(),rows);
  assert.deepEqual(errors,[]);
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  if(process.env.QA_SHOT){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:process.env.QA_SHOT});await click('lot-compare-link');await p.screenshot({path:process.env.QA_SHOT.replace('.png','-compare.png')});}
  console.log(JSON.stringify({entrySha,sha,engine:mobile?'WebKit iPad-size':'Chromium desktop',address:await p.locator('#lot-address').innerText(),zoning:await p.locator('#lot-zoning').innerText(),costs:rows}));
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
