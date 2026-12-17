const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {readFileSync,mkdirSync}=require('node:fs');
const assert=require('node:assert/strict');
const url=process.env.QA_URL,out=process.env.QA_SHOTS,fixtures=process.env.QA_FIXTURES;
(async()=>{
 if(out)mkdirSync(out,{recursive:true});
 for(const [name,engine,profile,address,id] of [['desktop',chromium,{viewport:{width:1440,height:900}},'1208 Kinney Ave',1208],['phone',webkit,devices['iPhone 13'],'1805 Barbara St',1805]]){
 const browser=await engine.launch(name==='desktop'?{channel:'chromium'}:{});
 try{
 const page=await browser.newPage(profile),errors=[];page.on('pageerror',e=>errors.push(e.message));
 if(fixtures){
  const ready=JSON.parse(readFileSync(`${fixtures}/${id}.json`));
  if(process.env.QA_TREE){ready.bundle.site.context.trees={status:'ok',features:[{xy:[0,0]}]};}
  if(process.env.QA_MISSING)delete ready.bundle.site.context;
  await page.route('https://api.designease.org/house3d-api/scene**',r=>{
   const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'GET,POST,OPTIONS'};
   if(r.request().method()==='OPTIONS')return r.fulfill({status:204,headers});
   if(r.request().method()==='POST')return r.fulfill({status:202,headers,json:{lookup:'a'.repeat(32)}});
   return r.fulfill({headers,json:ready});
  });
 }
 await page.goto(url);await page.locator('#scene-address').fill(address);await page.locator('#scene-form button[type=submit]').click();
 await page.locator('#lot-preview[data-ready=true]').waitFor({timeout:75000});
 const click=id=>page.locator(id).click({timeout:8000});await click('#lot-site-context summary');
 const sources=await page.locator('#lot-site-context').innerText();
 assert.match(sources,/private trees unverified/i);
 if(process.env.QA_MISSING){assert.match(sources,/lighting is illustrative/);assert.equal(await page.locator('#lot-sun').count(),0);}
 else{assert.match(sources,/mapped street edge/);assert.match(sources,/historic footprints/);assert.match(sources,process.env.QA_TREE?/Green symbols/:/No nearby City public tree records/);}
 await click('#lot-site-context summary');await click('#lot-propose');
 const options=page.locator('#lot-choices button');assert.ok(await options.count()>=2);
 for(const option of await options.all()){
  await option.click();const text=await page.locator('#lot-context-response').innerText();
  assert.match(text,process.env.QA_MISSING?/approximate frontage/:new RegExp(`mapped street edge.*${address.split(' ')[1]}`,'i'));
  if(!process.env.QA_MISSING)assert.match(text,/Higher windows|Timber screens/);
 }
 await options.first().click();
 if(out){await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:`${out}/${name}-${id}.png`});}
 if(!process.env.QA_MISSING){
  const canvas=page.locator('#lot-viewport canvas'),hero=await canvas.screenshot();
  await click('#lot-context-view');const a=await canvas.screenshot();assert.notDeepEqual(a,hero);
  if(out){await page.evaluate(()=>scrollTo(0,0));await page.screenshot({fullPage:true,path:`${out}/${name}-${id}-surroundings.png`});}
  await click('#lot-sun');assert.match(await page.locator('#lot-sun').innerText(),/winter/);assert.notDeepEqual(await canvas.screenshot(),a);
  await click('#lot-sun');assert.match(await page.locator('#lot-sun').innerText(),/summer/);
 }
 await click('#lot-refine-open');assert.ok(!/preview/.test(await page.locator('#lot-budget').innerText()));await click('#lot-refine-close');await click('#lot-compare-link');await click('#lot-only');assert.match(await page.locator('#lot-budget').innerText(),/No design yet/);
 assert.deepEqual(errors,[]);console.log(`PASS ${name}: ${address}; sources, captions, seasonal light, keep/undo`);
 }finally{await browser.close();}
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
