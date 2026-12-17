const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const fs=require('node:fs');
const {PNG}=require('pngjs');
(async()=>{
 const fixture=process.env.QA_FIXTURE&&fs.readFileSync(process.env.QA_FIXTURE);
 for(const [name,engine,opts] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']]]){
  if(process.env.QA_DESKTOP_ONLY&&name!=='desktop')continue;
  const b=await engine.launch(engine===chromium?{channel:'chromium',args:fixture?['--disable-frame-rate-limit','--disable-gpu-vsync']:[]}:{});
  try{
   const p=await b.newPage(opts),errors=[];p.on('pageerror',e=>errors.push(e.message));p.on('console',e=>{if(e.type()==='error'&&/WEBGL|THREE|shader/i.test(e.text()))errors.push(e.text());});
   if(fixture)await p.route('https://api.designease.org/house3d-api/scene**',r=>{const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'POST,GET,OPTIONS'};const method=r.request().method();return r.fulfill(method==='OPTIONS'?{status:204,headers}:{status:method==='POST'?202:200,headers,contentType:'application/json',body:method==='POST'?'{"lookup":"00000000000000000000000000000000"}':fixture.toString()});});
   const url=process.env.QA_URL;
   await p.goto(url+(fixture?'?qa-lot':''),{waitUntil:'domcontentloaded'});
   assert.equal(await p.locator('#password').count(),0);
   await p.locator('#scene-address').fill('301 W 2nd St');await p.locator('#scene-form button[type=submit]').click();
   await p.locator('#lot-preview[data-ready=true]').waitFor({timeout:90000});
   await p.locator('#lot-propose').click();
   const cv=p.locator('#lot-viewport canvas'),table=p.getByRole('table',{name:'House concepts'});
   const buttons=await table.getByRole('button').all();assert.ok(buttons.length>=3);
   const files=[];
   for(const [i,button] of buttons.entries()){
    await button.click();await p.evaluate(()=>scrollTo(0,0));await p.waitForTimeout(150);
    const shot=await cv.screenshot(), image=PNG.sync.read(shot), colors=new Set();let black=0;
    for(let j=0;j<image.data.length;j+=4){const [r,g,b]=image.data.subarray(j,j+3);if(r+g+b<30)black++;colors.add((r>>3)*1024+(g>>3)*32+(b>>3));}
    assert.ok(colors.size>96&&black/(image.width*image.height)<.10,`blank frame ${i} ${colors.size}`);
    const file=`${process.env.QA_SHOTS}/${name}-hero-${i+1}.png`;fs.writeFileSync(file,shot);files.push(file);
    await p.evaluate(()=>scrollTo({top:0,behavior:"instant"}));
    await p.screenshot({path:`${process.env.QA_SHOTS}/${name}-ui-${i+1}.png`});
   }
   await buttons[0].click();await p.waitForTimeout(200);
   if(fixture&&!process.env.QA_BASE){
    const read=()=>cv.evaluate(c=>c.qaStreetFrame());const a=await read();await p.waitForTimeout(230);const z=await read();
    assert.equal(a.frames,z.frames,'idle rendered a new frame');assert.ok(z.roof.length&&z.approach.length);assert.ok([...z.roof,...z.approach].flat().every(Number.isFinite));
    const perf=await cv.evaluate(c=>c.qaOrbitRate());console.log(name,JSON.stringify({camera:z.camera,...perf}));
    assert.ok(perf.fps>=(name==='desktop'?30:20),`${name} ${perf.fps} fps`);
   }
   if(fixture&&await p.locator('#lot-section-view').isVisible()){await p.locator('#lot-section-view').click();assert.equal(await cv.isVisible(),false);await p.locator('#lot-street-eye').click();}
   await p.locator('#lot-context-view').click();await p.locator('#lot-sun').click();assert.match(await p.locator('#lot-sun').textContent(),/winter/);await p.locator('#lot-sun').click();
   await p.locator('#lot-compare-link').click();assert.ok(await table.isVisible());await p.screenshot({path:`${process.env.QA_SHOTS}/${name}-ui-compare.png`,fullPage:name==='desktop'});
   await p.locator('#lot-return').click();assert.ok(await p.locator('#lot-compare-link').evaluate(e=>e===document.activeElement));
   await p.locator('#lot-refine-open').click();assert.ok(await p.locator('#lot-refine-form').isVisible());await p.locator('#lot-refine-close').click();await p.locator('#lot-compare-link').click();await p.locator('#lot-only').click();assert.match(await p.locator('#lot-budget').textContent(),/No design yet/);
   assert.deepEqual(errors,[]);console.log(`PASS ${name} ${fixture?'real-lot fixture':'public lookup'} concept panels`,files.join(' '));
  }finally{await b.close();}
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
