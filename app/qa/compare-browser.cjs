const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const fs=require('node:fs');
const {PNG}=require('pngjs');
(async()=>{
 const cases=[['desktop',chromium,{viewport:{width:1440,height:900}},1208],['phone',webkit,devices['iPhone 13'],1208],['small-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}},1805]];
 for(const [name,engine,opts,id] of cases){
 const b=await engine.launch(engine===chromium?{channel:'chromium'}:{});
 try{
 const p=await b.newPage(opts), errors=[]; p.on('pageerror',e=>errors.push(e.message));
 const address=id===1208?'301 W 2nd St':'1805 Barbara St';
 const click=s=>p.locator(s).click({timeout:6000});
 if(process.env.QA_FIXTURES){
 const ready=JSON.parse(fs.readFileSync(`${process.env.QA_FIXTURES}/${id}.json`));
 await p.route('https://api.designease.org/house3d-api/scene**',r=>{
 const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'GET,POST,OPTIONS'};
 switch(r.request().method()){
 case 'OPTIONS':return r.fulfill({status:204,headers});
 case 'POST':return r.fulfill({status:202,headers,json:{lookup:'a'.repeat(32)}});
 default:return r.fulfill({headers,json:ready});}
 });
 }
 await p.goto(process.env.QA_URL);
 assert.equal(await p.locator('#password').count(),0);
 await p.locator('#scene-address').fill(address);await click('#scene-form button[type=submit]');
 await p.locator('#lot-preview[data-ready=true]').waitFor({timeout:75000});
 await click('#lot-propose');
 const compare=p.getByRole('table',{name:'House concepts'});
 assert.ok(await compare.isVisible(),'Concepts must appear in a side-by-side comparison table');
 const labels=await compare.getByRole('rowheader').allTextContents();
 for(const label of ['House-only estimate','Privacy','Outdoor space','Slope fit'])assert.ok(labels.includes(label),label);
 const cards=await compare.getByRole('columnheader').all();assert.ok(cards.length>=3);
 const prices=await compare.getByRole('row',{name:/House-only estimate/}).getByRole('cell').allTextContents();
 assert.equal(prices.length,cards.length-1);
 for(const price of prices){const [lo,hi]=price.match(/\$[\d,]+/g).map(v=>Number(v.replace(/\D/g,'')));assert.ok(lo>0&&hi>lo&&(hi-lo)/((hi+lo)/2)<=.30,price);}
 assert.match(await p.locator('#lot-cost-scope').innerText(),/Excludes site work, utilities, permits, design fees/);
 if(process.env.QA_FIXTURES&&id===1208){
 const canvas=p.locator('#lot-viewport canvas');
 const shot=await canvas.screenshot();const img=PNG.sync.read(shot);let street=0;
 for(let y=Math.floor(img.height*.70);y<img.height;y++)for(let x=0;x<img.width;x++){
 const i=(y*img.width+x)*4,[r,g,b]=img.data.subarray(i,i+3);if(r>=25&&r<125&&b>=r+8&&g>=r&&b<165)street++;
 }
 if(process.env.QA_SHOTS)fs.writeFileSync(`${process.env.QA_SHOTS}/${name}-street.png`,shot);
 const share=street/(img.width*Math.ceil(img.height*.30));assert.ok(share>.10,`Mapped pavement covers only ${Math.round(100*share)}% of lower frame`);
 await click('#lot-section-view');assert.equal(await canvas.isVisible(),false);await click('#lot-street-eye');assert.ok(await canvas.isVisible());
 }
 const buttons=compare.getByRole('button');for(const button of await buttons.all()){
 await button.click();assert.equal(await button.getAttribute('aria-pressed'),'true');assert.ok((await button.boundingBox()).height>=44);
 assert.match(await p.locator('#lot-viewport canvas').getAttribute('aria-label'),new RegExp(await button.innerText()));
 }
 if(process.env.QA_SHOTS){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${process.env.QA_SHOTS}/${name}-concept.png`});}
 await click('#lot-compare-link');assert.ok(await p.locator('#lot-compare-title').evaluate(e=>e===document.activeElement));
 const left=await compare.getByRole('button').first().boundingBox();const rowHeader=await compare.getByRole('rowheader').first().boundingBox();assert.ok(left.x>=rowHeader.x+rowHeader.width,'Opening compare must show the first concept unobscured');
 assert.match(await p.locator('#lot-budget').innerText(),new RegExp(await buttons.last().innerText()));
 if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/${name}-compare.png`,fullPage:name==='desktop'});
 await click('#lot-refine-open');assert.ok(await p.locator('#lot-refine-form').isVisible());await click('#lot-refine-close');await click('#lot-compare-link');await click('#lot-only');
 assert.match(await p.locator('#lot-budget').innerText(),/No design yet/);
 assert.equal(await p.locator('#lot-only').getAttribute('aria-pressed'),'true');
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
 assert.deepEqual(errors,[]);console.log(`PASS ${name} ${address}: ${prices.join(' | ')}`);
 }finally{await b.close();}
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
