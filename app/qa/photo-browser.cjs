const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{
for(const [name, engine, viewport] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']],['short-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}}]]){
 if(process.env.QA_ONLY&&name!==process.env.QA_ONLY||!process.env.QA_FIXTURE&&name==='short-phone')continue;
 const b=await engine.launch(engine===chromium?{channel:'chromium'}:{});
 try{
  const p=await b.newPage(viewport), get=id=>p.locator('#lot-'+id),errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  let behavior='success',sent=0,score=null,source=null;
  if(process.env.QA_FIXTURE){
   const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type, X-Concept-Style','Access-Control-Allow-Methods':'POST,GET,OPTIONS'};
   const fixture=JSON.parse(fs.readFileSync(process.env.QA_FIXTURE));
   await p.route('https://api.designease.org/house3d-api/scene**',r=>r.fulfill(r.request().method()==='OPTIONS'?{status:204,headers}:{headers,status:r.request().method()==='POST'?202:200,json:r.request().method()==='POST'?{lookup:'a'.repeat(32)}:fixture}));
   await p.route('https://api.designease.org/house3d-api/photo**',r=>{
    const m=r.request().method();if(m==='OPTIONS')return r.fulfill({status:204,headers});
    if(m==='POST'){sent++;source=r.request().postDataBuffer();if(source)assert.equal(source.subarray(1,4).toString(),'PNG');return r.fulfill({status:202,headers,json:{id:'b'.repeat(32)}});}
    return r.fulfill({headers,json:behavior==='wait'?{status:'rendering'}:behavior==='fail'?{status:'failed'}:{status:'ready',score:.65,warning:true,image:fs.readFileSync(process.env.QA_JPEG).toString('base64')}});
   });
  }
  p.on('response',async r=>{if(/\/photo\/[a-f0-9]{32}$/.test(r.url())){const data=await r.json().catch(()=>({}));if(data.status==='ready')score=data.score;}});
  if(process.env.QA_STAGE)await p.route('https://designease.org/',r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
  await p.goto(process.env.QA_URL,{waitUntil:'domcontentloaded'});assert.equal(await p.locator('#password').count(),0);
  await p.locator('#scene-address').fill('1208 Kinney Ave');await p.locator('#scene-form button[type=submit]').click();
  await p.locator('#lot-preview[data-ready=true]').waitFor({timeout:90000});
  assert.equal(await get('photo-start').isVisible(),false);
  await get('propose').click();await get('photo-start').waitFor({timeout:5000});
  assert.match(await get('photo-start').innerText(),/AI preview/);
  if(process.env.QA_FIXTURE){
   behavior='wait';await get('photo-start').click();assert.match(await get('photo-message').innerText(),/about 40 seconds/);
   await get('photo-cancel').click();assert.match(await get('photo-message').innerText(),/canceled/);
   behavior='fail';await get('photo-start').click();await p.getByText('Couldn’t make an AI rendering', {exact:false}).waitFor();
   assert.equal(await get('photo-image').isVisible(),false);
   behavior='success';
  }
  await get('compare-link').click();const table=p.getByRole('table',{name:'House concepts'});assert.ok(await table.isVisible());
  const t=Date.now();await get('photo-compare').click();await get('photo-image').waitFor({timeout:135000});
  assert.match(await get('photo-message').innerText(),/^(Shape may differ from the 3D model)?$/);
  assert.match(await get('photo-disclosure').innerText(),/AI concept rendering · Not a photo of the property/);
  const photo=await get('photo-image').evaluate(e=>({w:e.naturalWidth,h:e.naturalHeight,rect:e.getBoundingClientRect().toJSON()}));
  assert.ok(photo.w>=600&&photo.h>=400);assert.ok(photo.rect.width<=await p.evaluate(()=>innerWidth));
  if(name==='short-phone'){
   const fold=await get('photo-image').evaluate(e=>({bottom:e.getBoundingClientRect().bottom,viewport:innerHeight,scrollY}));
   assert.ok(fold.bottom<=fold.viewport+1&&fold.scrollY===0,`Photo below short-phone fold: ${JSON.stringify(fold)}`);
  }
  if(process.env.QA_FIXTURE){assert.ok(sent>=2);assert.match(await get('photo-message').innerText(),/Shape may differ/);}
  await get('photo-model').click();assert.ok(await p.locator('#lot-viewport canvas').isVisible());
  await get('photo-start').click();assert.ok(await get('photo-image').isVisible());
  if(process.env.QA_SHOTS){await p.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));await p.screenshot({path:`${process.env.QA_SHOTS}/designease-photo-view-${name}.png`});}
  const dl=p.waitForEvent('download');await get('photo-download').click();assert.equal((await dl).suggestedFilename(),'designease-concept.jpg');
  await get('reset').click();assert.match(await get('photo-message').innerText(),/out of date/i);
  assert.ok(await p.locator('#lot-viewport canvas').isVisible());
  if(process.env.QA_FIXTURE){await get('section-view').click();assert.equal(await get('photo-start').isVisible(),false);await get('street-eye').click();}
  await get('refine-open').click();assert.ok(await get('refine-form').isVisible());await get('refine-close').click();await get('compare-link').click();await get('only').click();assert.match(await get('budget').innerText(),/No design yet/);
  assert.equal(await get('photo-start').isVisible(),false);
  assert.deepEqual(errors,[]);console.log(`PASS ${name} ${photo.w}x${photo.h}, score ${score}, ${Math.round((Date.now()-t)/1000)}s, ${process.env.QA_FIXTURE?'fixture':'live'}`);
 }finally{await b.close();}
}
})().catch(e=>{console.error(e);process.exitCode=1;});
