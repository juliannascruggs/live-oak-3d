const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{
 const mobile=process.env.QA_MOBILE, b=await (mobile?webkit:chromium).launch(mobile?{}:{channel:'chromium'});
 try{
  const p=await b.newPage(mobile?devices['iPad Pro 11']:{viewport:{width:1440,height:900}}), errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  if(process.env.QA_STAGE)await p.route(u=>u.origin==='https://designease.org'&&u.pathname==='/',r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
  const r=await p.goto(process.env.QA_URL||'https://designease.org/',{waitUntil:'domcontentloaded'});
  const sha=crypto.createHash('sha256').update(await r.body()).digest('hex');
  if(process.env.QA_SHA)assert.equal(sha,process.env.QA_SHA);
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
  const rows=await cells(/^Whole project/).allTextContents();assert.ok(rows.length>=3,rows.join('\n'));
  assert.ok(new Set(rows).size>=3);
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
  assert.deepEqual(await cells(/^Whole project/).allTextContents(),rows);
  assert.deepEqual(errors,[]);
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
  if(process.env.QA_SHOT){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:process.env.QA_SHOT});await click('lot-compare-link');await p.screenshot({path:process.env.QA_SHOT.replace('.png','-compare.png')});}
  console.log(JSON.stringify({sha,engine:mobile?'WebKit iPad-size':'Chromium desktop',address:await p.locator('#lot-address').innerText(),zoning:await p.locator('#lot-zoning').innerText(),costs:rows}));
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
