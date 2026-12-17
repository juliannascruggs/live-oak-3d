const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT);
const {createServer}=require('node:http');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {PNG}=require('pngjs');
const bytes=fs.readFileSync(process.argv[2]);
const host=process.env.BLOOM_LIVE;
const out=process.env.QA_SHOTS;
const q='?scene=900-w-live-oak-st';
const prompt='blush pink fading to ivory';
const thresholds={pink:[232,167,182],ivory:[255,255,240]};
function pixelCounts(buf){const {data}=PNG.sync.read(buf); const totals={pink:0,ivory:0,transition:0};for(let k=0;k<data.length;k+=4){const [r,g,b]=data.subarray(k,k+3);for(const [n,v] of Object.entries(thresholds))if(Math.max(Math.abs(r-v[0]),Math.abs(g-v[1]),Math.abs(b-v[2]))<=8)totals[n]++;if(r>=235&&r<=253&&g>=184&&g<=235&&b>=194&&b<=230)totals.transition++;}return totals;}
const cases=[['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,{...devices['iPhone 13'],deviceScaleFactor:1,viewport:{width:390,height:844}}],['short',webkit,{...devices['iPhone 13'],deviceScaleFactor:1,viewport:{width:375,height:667}}]];
(async()=>{
 const server=createServer((_,res)=>{res.setHeader('Content-Type','text/html');res.end(bytes)});await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const local=`http://127.0.0.1:${server.address().port}`;
 try{for(const [device,driver,options] of cases){
  if(process.env.ONLY && device!==process.env.ONLY)continue;
  const b=await driver.launch(device==='desktop'?{channel:'chromium'}:{});
  try{
   const ctx=await b.newContext({...options,serviceWorkers:'block'});const errors=[], writes=[];
   await ctx.route('**/*',r=>{if(!['GET','HEAD'].includes(r.request().method())){writes.push(r.request().url());return r.abort();}return r.continue();});
   const setup=async url=>{const p=await ctx.newPage();p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(25000);await p.goto(url,{waitUntil:'commit'});await p.locator('[data-ready=true]').waitFor();if(!await p.locator('#ground').isVisible())await p.locator('#shop-view-controls').click();await p.locator('#ground').click();await p.locator('#tool-toggle').click();await p.locator('[data-tools=bloom]').click();await p.locator('[data-tab=bloom]').click();await p.locator('#viewport canvas').evaluate(e=>e.parentElement.parentElement.scrollIntoView({block:'start'}));await p.waitForTimeout(250);return p;};
   const ref=await setup(local+q+'&qa');
   const pt=await ref.evaluate(()=>{const r=document.querySelector('canvas').getBoundingClientRect();for(let y=.48;y<.94;y+=.028)for(let x=.22;x<.81;x+=.025){const p=[r.x+r.width*x,r.y+r.height*y];if(document.elementFromPoint(...p)?.matches('canvas')&&qaHit(...p)?.normal[1]>.9)return p;}});
   assert(pt);await ref.close();
   const p=await setup((host||local)+(host?'/':'')+q);
   if(device==='desktop')await p.mouse.click(...pt);else await p.touchscreen.tap(...pt);
   await p.locator('#bl-go').click();await p.waitForFunction(()=>document.querySelector('#bl-strip-count').textContent==='3 of 3 ready');
   await p.locator('#bl-strip button').nth(1).click();await p.locator('#bl-tell-ace').click();
   const saved=()=>p.evaluate(()=>JSON.parse(localStorage.getItem('bloom-v1')));const before=await saved();
   const shot=async name=>{await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r)))));if(out)await p.screenshot({path:`${out}/${device}-${name}.png`,animations:'disabled'});};
   await shot('helper');
   await p.locator('#pt-input').fill(prompt);await p.locator('#pt-preview').click();
   const expected='petals: blush pink fading to ivory (base to tip)';
   await p.getByText(expected,{exact:true}).waitFor();
   assert.deepEqual(await saved(),before);
   const view=p.locator('#viewport canvas');
   await shot('fade-preview');const afterPng=await view.screenshot({path:out?`${out}/${device}-petals-after.png`:undefined});
   await p.locator('#pt-before').click();const beforePng=await view.screenshot({path:out?`${out}/${device}-petals-before.png`:undefined});
   const pixels={before:pixelCounts(beforePng),after:pixelCounts(afterPng)};
   assert(pixels.after.pink>12&&pixels.after.ivory>pixels.before.ivory+25&&pixels.after.transition>100,JSON.stringify(pixels));
   await p.locator('#pt-compare').click();await p.locator('#pt-apply').click();
   await p.getByText('Bloom change applied.',{exact:true}).waitFor();await shot('fade-applied');
   const painted=await saved();assert.deepEqual(painted.ideas[0],before.ideas[0]);assert.deepEqual(painted.ideas[2],before.ideas[2]);assert(painted.ideas[1].s.flowers[0]);for(const f of Object.values(painted.ideas[1].s.flowers))assert.deepEqual(f.colorFade,['#e8a7b6','#fffff0']);
   await p.locator('#pt-undo').click();assert.deepEqual((await saved()).ideas.map(i=>i.s),before.ideas.map(i=>i.s));
   for(const s of ['#lot-propose','#lot-photo-start','#shop-this-open','#point-talk-open','#bl-planter-h'])assert.equal(await p.locator(s).count(),1,s);
   assert.match(await p.locator('body').textContent(),/Match a look/i);assert.equal(await p.locator('input[type=password],#password').count(),0);
   assert.deepEqual(errors,[]);assert.deepEqual(writes,[]);
   console.log(device,host||'staged','preview → compare → apply → undo; no outside writes',JSON.stringify(pixels));
  }finally{await b.close();}
 }}finally{server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
