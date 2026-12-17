const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {mkdir}=require('node:fs/promises');
const assert=require('node:assert/strict');
const base=process.env.QA_URL;
const out=process.env.QA_SHOTS;
const api='https://api.designease.org/house3d-api/scene';
(async()=>{
 if(out)await mkdir(out,{recursive:true});
 const sizes=[['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']]];
 if(process.env.QA_KINNEY&&!process.env.QA_LIVE)sizes.push(['ipad',webkit,{...devices['iPad (gen 7) landscape'],viewport:{width:1180,height:820}}],['small-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}}]);
 for(const [name,engine,params] of sizes){
 const b=await engine.launch(name==='desktop'?{channel:'chromium',args:process.platform==='darwin'&&process.arch==='arm64'?[]:['--use-angle=swiftshader','--enable-unsafe-swiftshader']}:{});
 try{
 const page=await b.newPage(params),errors=[];page.on('pageerror',e=>errors.push(e.message));
 const shot=async state=>{if(out)await page.screenshot({path:`${out}/${name}-${state}.png`});};
 if(!process.env.QA_LIVE){
 let count=0;
 const mock=process.env.QA_REAL_FIXTURE?JSON.parse(require('node:fs').readFileSync(process.env.QA_REAL_FIXTURE)): {state:'ready',bundle:{house:null,site:{address:'1504 Princeton Ave, Austin, TX',lot_area_sqft:6400,relief_ft:7.3,year:2017,lot:[[0,0],[0,80],[80,80],[80,0]],terrain:{vertices:[[-15,95,0],[95,95,10],[-15,-15,0],[95,-15,10]],triangles:[[0,2,1],[1,2,3]],grid_size:[2,2],cell_ft:[110,110]}}}};
 await page.route(`${api}**`,async r=>{
 const req=r.request(), headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'GET,POST,OPTIONS'};
 if(req.method()==='OPTIONS')return r.fulfill({status:204,headers});
 if(req.method()==='POST'){count=0;return r.fulfill({status:202,headers,json:{lookup:'a'.repeat(32)}});}
 return r.fulfill({headers,json:[{state:'finding'},{state:'elevation'},mock][Math.min(count++,2)]});
 });
 }
 await page.goto(process.env.QA_KINNEY&&!process.env.QA_LIVE?new URL('?qa-lot',base).href:base);await page.locator('#scene-form button[type=submit]').waitFor();await shot('entry');
 const input=page.locator('#scene-address'), submit=page.locator('#scene-form button[type=submit]');
 const start=Date.now();
 const address=process.env.QA_ADDRESS||(process.env.QA_LIVE&&name==='phone'?'1805 Barbara St':process.env.QA_LIVE||process.env.QA_REAL_FIXTURE?'1208 Kinney Ave':'1504 Princeton Ave');
 await input.fill(address);await submit.click();
 if(!process.env.QA_LIVE){await page.getByText('Finding the lot…',{exact:true}).waitFor();await shot('progress');await page.getByText('Pulling ground elevation…',{exact:true}).waitFor();}
 await page.locator('#lot-preview[data-ready=true]').waitFor({timeout:75000});
 assert.ok((await page.locator('#lot-address').innerText()).startsWith(address));
 assert.match(await page.locator('#lot-facts').innerText(),/[\d,]+ sq ft[\s\S]+[\d.]+ ft/);
 assert.match(await page.locator('#lot-preview').innerText(),/No design yet/);
 const canvas=page.locator('#lot-viewport canvas'), box=await canvas.boundingBox();assert.ok(box.width>270&&box.height>220);
 const before=await canvas.screenshot();
 await page.locator('#lot-outline').click();assert.equal(await page.locator('#lot-outline').getAttribute('aria-pressed'),'false');
 assert.notDeepEqual(await canvas.screenshot(),before);
 await page.locator('#lot-reset').click();await page.locator('#lot-outline').click();
 await shot('lot');
 if(process.env.QA_HOUSES){
  const budget=page.locator('#lot-budget');
  await page.getByRole('button',{name:'Propose houses',exact:true}).click({timeout:6000});
  const names=process.env.QA_KINNEY?['Kinney Split House','Courtyard L','Stack House']:['Stack House','Courtyard L','Porch House'];
  await page.getByRole('button',{name:names[0],exact:true}).waitFor({timeout:6000});
  if(!process.env.QA_OLD){const header=await page.locator('header').boundingBox();assert.ok(header.y>=-1,'Masthead clipped on initial concept view');}
  if(process.env.QA_KINNEY){
   const checks=[];
   const checkFrame=async()=>{
    const geometry=await canvas.evaluate(c=>c.qaStreetFrame?.());
    if(process.env.QA_LIVE)return;
    for(const [part,points] of Object.entries(geometry)){
     assert.ok(points.length,`missing ${part} geometry`);
     const extent=Math.max(...points.flatMap(([x,y])=>[Math.abs(x),Math.abs(y)]));
     if(extent>.92||points.some(([, ,z])=>Math.abs(z)>=1))checks.push(`${part} exceeds 4% framing margin (${extent.toFixed(3)})`);
    }
   };
   await checkFrame();
   const row=page.locator('#lot-preview');
   const lot=row.getByRole('button',{name:'Lot only',exact:true});
   if(name==='desktop')await lot.hover();
   const style=await row.locator('#lot-only,#lot-choices button').evaluateAll(bs=>bs.map(b=>{const s=getComputedStyle(b);return [b.getAttribute('aria-pressed'),s.backgroundColor,s.borderColor];}));
   assert.deepEqual(style.map(s=>s[0]),['false','true','false','false']);
   if(JSON.stringify(style[0])!==JSON.stringify(style[2]))checks.push('Lot only looks selected while inactive');
   if(checks.length)throw Error(checks.join('; '));
   await shot('kinney-hero');
   const section=page.getByRole('button',{name:'Section',exact:true}), street=page.getByRole('button',{name:process.env.QA_OLD?'Street view':'Street perspective',exact:true});
   assert.ok((await section.boundingBox()).height>=44);
   const hero=await canvas.screenshot();
   await page.evaluate(()=>scrollTo(0,0)); // Canvas capture scrolls on short viewports; start the tap from the real top-of-page view.
   await section.click();assert.equal(await section.getAttribute('aria-pressed'),'true');assert.equal(await canvas.isVisible(),false);
   assert.ok((await page.locator('#lot-mode').boundingBox()).y>=0,'Concept heading scrolled off-screen when opening Section');
   assert.match(await page.locator('#lot-section').innerText(),/existing ground.*proposed walk and floors/s);
   assert.match(await page.locator('#lot-section svg').getAttribute('aria-label'),/entry steps.*inside steps/);
   await shot('kinney-section');
   await street.click();assert.equal(await street.getAttribute('aria-pressed'),'true');assert.deepEqual(await canvas.screenshot(),hero);
  }
  assert.equal(await page.locator('#lot-choices button').count(),3);
  const rendered=[],ranges=[];
  for(const [i,concept] of names.entries()){
   const choice=page.getByRole('button',{name:concept,exact:true});await choice.click();
   assert.equal(await choice.getAttribute('aria-pressed'),'true');
   assert.match(await canvas.getAttribute('aria-label'),new RegExp(concept));
   const useBox=await page.locator('#lot-refine-open').boundingBox();assert.ok(useBox.y>=0&&useBox.y+useBox.height<=params.viewport.height);
   const text=await budget.innerText();assert.match(text,/House-only estimate \$[\d,]+–\$[\d,]+/);ranges.push(text);
   const dims=await choice.boundingBox();assert.ok(dims.height>=44);
   rendered.push((await canvas.screenshot()).toString('base64'));await page.evaluate(()=>scrollTo(0,0));await shot(`concept-${i+1}`);
  }
  assert.equal(new Set(rendered).size,3);assert.equal(new Set(ranges).size,3);
  await page.locator('#lot-refine-open').click();assert.ok(!(await budget.innerText()).includes('preview'));
  if(!process.env.QA_OLD)assert.ok(await page.locator('#lot-refine-form').isVisible());
  await shot('kept');await page.locator('#lot-refine-close').click();await page.locator('#lot-compare-link').click();await page.getByRole('button',{name:'Lot only',exact:true}).click();assert.match(await budget.innerText(),/No design yet/);
  assert.equal(await page.getByRole('button',{name:'Lot only',exact:true}).getAttribute('aria-pressed'),'true');
  await shot('undo');
 }
 console.log(name,await page.locator('#lot-address').innerText(),(await page.locator('#lot-facts').innerText()).replace(/\n/g,' / '),Date.now()-start+'ms');
 await page.locator('#lot-back').click();await input.fill('1600 Pennsylvania Ave NW, Washington DC');await submit.click();
 await page.getByText(/Enter an Austin street number/).waitFor({timeout:10000});await shot('error');
 await page.getByRole('link',{name:/900 W Live Oak/}).click();await page.locator('#viewport canvas').waitFor({timeout:45000});
 for(const id of ['running-budget','tool-toggle','reset'])assert.ok(await page.locator('#'+id).isVisible());
 assert.deepEqual(errors,[]);
 }finally{await b.close();}
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
