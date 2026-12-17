// Proposed-house phone flow: "Edit this house" primary, "Try another design" secondary,
// one "3D model / AI preview" switch defaulting to 3D with a gesture hint, preview gets >=55% of a phone.
// QA_STAGE = serve this HTML at https://designease.org/ (staged bytes on the real origin).
// QA_FIXTURES = dir with 1208.json (omit for a REAL live address lookup).
// QA_JPEG = mock AI preview image (omit for the REAL AI preview service). QA_SHOTS = screenshot dir.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const url='https://designease.org/';
(async()=>{
 const cases=[['phone',webkit,devices['iPhone 13']],['ipad',webkit,{...devices['iPad (gen 7) landscape'],viewport:{width:1180,height:820}}],['small-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}}],['desktop',chromium,{viewport:{width:1440,height:900}}]];
 let ran=0;
 for(const [name,engine,opts] of cases){
  if(process.env.QA_ONLY&&!process.env.QA_ONLY.split(',').includes(name))continue;
  const b=await engine.launch(engine===chromium?{channel:'chromium'}:{});
  try{
   const p=await b.newPage(opts),errors=[];p.on('pageerror',e=>errors.push(e.message));
   const $=s=>p.locator(s),tap=s=>$(s).click({timeout:8000});
   const headers={'Access-Control-Allow-Origin':'https://designease.org','Access-Control-Allow-Headers':'Content-Type, X-Concept-Style','Access-Control-Allow-Methods':'GET,POST,OPTIONS'};
   if(process.env.QA_STAGE)await p.route(url,r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
   if(process.env.QA_FIXTURES){const ready=JSON.parse(fs.readFileSync(`${process.env.QA_FIXTURES}/${process.env.QA_ADDRESS_ID||1208}.json`));
    await p.route('https://api.designease.org/house3d-api/scene**',r=>{const m=r.request().method();return r.fulfill(m==='OPTIONS'?{status:204,headers}:{headers,status:m==='POST'?202:200,json:m==='POST'?{lookup:'a'.repeat(32)}:ready});});}
   if(process.env.QA_JPEG){const image=fs.readFileSync(process.env.QA_JPEG).toString('base64');
    await p.route('https://api.designease.org/house3d-api/photo**',r=>{const m=r.request().method();return r.fulfill(m==='OPTIONS'?{status:204,headers}:m==='POST'?{headers,status:202,json:{id:'b'.repeat(32)}}:{headers,json:{status:'ready',score:.9,image}});});}
   const t0=Date.now();
   const root=await p.goto(url,{waitUntil:'domcontentloaded',timeout:120000});
   const sha=crypto.createHash('sha256').update(await root.body()).digest('hex');
   assert.equal(await $('#password').count(),0,'password screen');
   await $('#scene-address').fill((process.env.QA_ADDRESS_ID==='1805'?'1805 Barbara St':'1208 Kinney Ave'));await tap('#scene-form button[type=submit]');
   await p.waitForFunction(()=>document.querySelector('#lot-preview')?.dataset.ready==='true'||/unavailable|couldn|not find|outside/i.test(document.querySelector('#scene-status')?.innerText||''),null,{timeout:120000});
   assert.ok(await $('#lot-preview').isVisible(),'lookup failed: '+await $('#scene-status').innerText());
   const lookupMs=Date.now()-t0;
   await tap('#lot-propose');
   await p.evaluate(()=>scrollTo(0,0));await p.waitForTimeout(400);
   // (2) One switch, 3D model selected by default, gesture hint on first view.
   const sw=p.getByRole('group',{name:'How to view this house'});
   assert.ok(await sw.isVisible(),'one "3D model / AI preview" switch');
   const modelBtn=sw.getByRole('button',{name:'3D model',exact:true}),aiBtn=sw.getByRole('button',{name:'AI preview',exact:true});
   assert.equal(await modelBtn.getAttribute('aria-pressed'),'true','3D model is the default');
   assert.equal(await aiBtn.getAttribute('aria-pressed'),'false');
   assert.ok(await $('#lot-viewport canvas').isVisible(),'live 3D canvas shown by default');
   assert.match(await $('#lot-gesture-hint').innerText(),/Edit this house or (tap|click) a highlighted part/);
   const roofCue=$('#lot-part-cues [data-part="Roof"]');
   await roofCue.waitFor();assert.ok(await $('#lot-part-cues [data-part]').count()>=3,'several visible surfaces are labeled');
   if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/phoneflow-${name}-parts.png`});
   await roofCue.waitFor({state:'hidden'});
   assert.match(await $('#lot-gesture-hint').innerText(),/Drag to rotate.*Edit this house/);
   assert.match(await aiBtn.getAttribute('aria-description'),/photo-style picture of this design \(illustration\)/);
   assert.equal(await p.getByRole('button',{name:/^AI rendering$/}).count(),0,'no leftover "AI rendering" buttons');
   assert.equal(await p.getByRole('button',{name:/Keep .*for this visit/}).count(),0,'no vague "Keep for this visit"');
   // (1) Explicit next steps.
   const edit=p.getByRole('button',{name:'Edit this house',exact:true}),again=p.getByRole('button',{name:'Try another design',exact:true});
   assert.ok(await edit.isVisible()&&await again.isVisible(),'Edit this house + Try another design visible');
   assert.ok(await edit.evaluate(e=>e.classList.contains('primary')),'Edit this house is the primary action');
   // (3) Preview space on phones.
   const vp=await p.evaluate(()=>{const r=document.getElementById('lot-viewport').getBoundingClientRect(),e=document.getElementById('lot-budget-toggle');
    return {top:r.top,bottom:r.bottom,h:r.height,vh:innerHeight,vw:innerWidth,w:r.width,edit:document.getElementById('lot-refine-open').getBoundingClientRect().bottom,
     est:e&&getComputedStyle(e).display!=='none'?{h:e.getBoundingClientRect().height,lines:Math.round(e.getBoundingClientRect().height/parseFloat(getComputedStyle(e).lineHeight||'20')),text:e.innerText,sw:e.scrollWidth,cw:e.clientWidth}:null};});
   if(name==='desktop'||name==='ipad')assert.ok(vp.edit<=vp.vh+1,`desktop: Edit this house above the fold (${vp.edit} vs ${vp.vh})`);
   if(name==='phone'||name==='small-phone'){
    assert.ok(vp.h/vp.vh>=0.55,`preview gets ${(100*vp.h/vp.vh).toFixed(1)}% of the phone viewport (need >=55%)`);
    assert.ok(vp.top>=0&&vp.bottom<=vp.vh,'preview fully on screen at first view');
    assert.ok(vp.edit<=vp.vh+1,`Edit this house visible without scrolling (${vp.edit} vs ${vp.vh})`);
    assert.ok(vp.est&&vp.est.h<=46&&vp.est.sw<=vp.est.cw+1,`estimate on one line: ${JSON.stringify(vp.est)}`);
   }
   if(name==='phone'||name==='small-phone'){// Worst case: a million-dollar house still fits on one line.
    const fit=await p.evaluate(()=>{const e=document.getElementById('lot-budget-toggle'),o=e.textContent;e.textContent='House $1.15M–$1.58M · Project $1.35M–$1.85M';const r=[e.scrollWidth,e.clientWidth,document.documentElement.scrollWidth,innerWidth];e.textContent=o;return r;});
    assert.ok(fit[0]<=fit[1]+1&&fit[2]<=fit[3],`million-dollar estimate fits one line: ${fit}`);}
   if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/phoneflow-${name}-3d.png`});
   // Edit this house -> tap a part -> say a change -> Apply -> Undo.
   const priceBefore=await $('#lot-budget').textContent();
   await edit.click();
   assert.ok(await $('#lot-refine-form').isVisible(),'Edit opens the change form');
   assert.match(await $('#lot-refine-hint').innerText(),/Tap a part of the house or a spot on the lot/);
   assert.equal(await modelBtn.getAttribute('aria-pressed'),'true');
   const canvas=$('#lot-viewport canvas'),box=await canvas.boundingBox();
   const pageY=await p.evaluate(()=>scrollY);assert.ok(Math.abs(box.y+pageY-vp.top)<2,`Edit this house must not move the model on the page (${vp.top} -> ${box.y+pageY})`);if(name!=='desktop')assert.equal(pageY,0,'phone: tapping Edit this house must not scroll the model away');
   if(name!=='desktop')assert.match(await $('#lot-gesture-hint').innerText(),/Tap the part you want to change/);
   const click=(x,y)=>name==='desktop'?p.mouse.click(x,y):p.touchscreen.tap(x,y);
   await roofCue.waitFor();
   const roof=await roofCue.boundingBox(),x=roof.x+roof.width/2,y=roof.y+roof.height/2;
   assert.ok(await p.evaluate(([x,y])=>document.elementFromPoint(x,y)?.matches('#lot-viewport canvas'),[x,y]),'guide lets the pointer through to the model');
   if(name==='desktop'){await p.mouse.move(x,y);assert.equal(await canvas.evaluate(e=>e.style.cursor),'pointer','hover confirms the surface is tappable');}
   await click(x,y);
   assert.match(await $('#lot-refine-target').innerText(),/ · Roof$/);
   const st=await p.evaluate(()=>({form:document.getElementById('lot-refine-form').hidden,refine:document.getElementById('lot-refine').hidden,next:document.getElementById('lot-next').hidden,target:document.getElementById('lot-refine-target').textContent,canvas:document.querySelector('#lot-viewport canvas')?.hidden,img:document.getElementById('lot-photo-image').hidden,y:scrollY}));
   assert.equal(st.form,false,'change form open after picking a part: '+JSON.stringify(st));
   assert.equal(await $('#lot-gesture-hint').isVisible(),false,'hint goes away after the first touch');
   await $('#lot-refine-text').fill('flat roof');await tap('#lot-refine-preview');
   assert.match(await $('#lot-refine-status').innerText(),/Preview: Flat roof[\s\S]*Not applied/);
   await tap('#lot-refine-apply');
   assert.match(await $('#lot-refine-status').innerText(),/Applied: Flat roof/);
   assert.notEqual(await $('#lot-budget').textContent(),priceBefore,'applied change moves the estimate');
   if(name==='phone'||name==='small-phone')assert.equal(await $('#lot-budget-toggle').getAttribute('aria-expanded'),'false','price details stay closed unless tapped');
   if(process.env.QA_SHOTS){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${process.env.QA_SHOTS}/phoneflow-${name}-applied.png`});}
   await tap('#lot-refine-undo');
   assert.match(await $('#lot-refine-status').innerText(),/Undid: Flat roof/);
   assert.equal(await $('#lot-budget').textContent(),priceBefore,'Undo restores the estimate exactly');
   // Try another design -> the three concepts side by side.
   await p.evaluate(()=>scrollTo(0,0));
   await again.click();
   const table=p.getByRole('table',{name:'House concepts'});
   assert.ok(await table.isVisible(),'Try another design shows Compare');
   assert.ok(await p.evaluate(()=>{const t=document.querySelector('#lot-compare-title').getBoundingClientRect(),b=document.querySelector('#lot-budget-bar').getBoundingClientRect();return t.top>=Math.max(0,b.bottom)-1;}),'budget must not cover Compare title');
   assert.deepEqual(await table.getByRole('button').allTextContents(),['Hill Country Modern','Courtyard L','Stack House']);
   if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/phoneflow-${name}-compare.png`});
   await table.getByRole('button',{name:'Hill Country Modern',exact:true}).click();
   assert.match(await $('#lot-budget').innerText(),/Hill Country Modern/);
   // AI preview renders through the same switch, and back to 3D.
   await p.evaluate(()=>scrollTo(0,0));
   await aiBtn.click();assert.equal(await aiBtn.getAttribute('aria-pressed'),'true');
   await $('#lot-photo-image').waitFor({timeout:140000});
   const img=await $('#lot-photo-image').evaluate(e=>({w:e.naturalWidth,h:e.naturalHeight,fit:getComputedStyle(e).objectFit,r:e.getBoundingClientRect().toJSON(),v:document.getElementById('lot-viewport').getBoundingClientRect().toJSON()}));
   assert.ok(img.w>=600&&img.h>=400,'AI preview decoded');
   assert.equal(img.fit,'cover','no black side bars');
   assert.ok(Math.abs(img.r.width-img.v.width)<3&&Math.abs(img.r.height-img.v.height)<3,'image fills the preview frame');
   assert.match(await $('#lot-photo-disclosure').innerText(),/Not a photo of the property · Lot, slope and neighbors are approximate/);
   {await p.evaluate(()=>scrollTo(0,0));const n=await p.evaluate(()=>[document.getElementById('lot-refine-open').getBoundingClientRect().bottom,innerHeight,document.getElementById('lot-photo-bar').getBoundingClientRect().height,document.getElementById('lot-viewport').getBoundingClientRect().top]);assert.ok(n[0]<=n[1]+1,'Edit this house still visible with the AI preview showing '+n);}
   if(process.env.QA_SHOTS){await p.evaluate(()=>scrollTo(0,0));await p.waitForTimeout(300);await p.screenshot({path:`${process.env.QA_SHOTS}/phoneflow-${name}-ai.png`});}
   await edit.click();assert.ok(await canvas.isVisible());assert.equal(await modelBtn.getAttribute('aria-pressed'),'true');
   assert.ok(await $('#lot-refine-form').isVisible(),'Edit returns from AI illustration to the same edit flow');
   await tap('#lot-refine-close');
   for(const cmd of ['deeper overhang','remove the court planting']){
    const before=await $('#lot-project-total').textContent();await edit.click();await $('#lot-refine-text').fill(cmd);await tap('#lot-refine-preview');
    assert.match(await $('#lot-refine-status').innerText(),/Preview:[\s\S]*Not applied/);
    if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/phoneflow-${name}-${cmd.replaceAll(' ','-')}.png`});
    await tap('#lot-refine-apply');assert.match(await $('#lot-refine-status').innerText(),/Applied:/);assert.notEqual(await $('#lot-project-total').textContent(),before);
    await tap('#lot-refine-undo');assert.equal(await $('#lot-project-total').textContent(),before);if(await $('#lot-refine-close').isVisible())await tap('#lot-refine-close');
   }
   console.log(await $('#lot-house-size').textContent(),await $('#lot-budget').textContent());
   if (process.env.QA_EXPECT_SHA)assert.equal(sha,process.env.QA_EXPECT_SHA,'verified bytes are the released build');
   // Existing features still reachable.
   for(const s of ['#lot-look-open','#lot-photo-compare','#lot-compare-link','#lot-only','#lot-back'])assert.equal(await $(s).count(),1,s);
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'sideways scroll');
   assert.deepEqual(errors,[]);ran++;
   console.log(`PASS ${name}: sha ${sha.slice(0,12)} · lookup ${lookupMs} ms · preview ${(100*vp.h/vp.vh).toFixed(1)}% of screen · estimate "${vp.est?.text??'desktop card'}" · edit→flat roof→apply→undo · try another → Compare (3) · AI preview ${img.w}x${img.h} fills frame`);
  }finally{await b.close();}
 }
 if(!ran)throw Error('no cases ran');
})().catch(e=>{console.error(e);process.exitCode=1;});
