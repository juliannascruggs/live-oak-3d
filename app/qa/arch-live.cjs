const assert=require('node:assert/strict'), fs=require('node:fs/promises'), crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT || 'playwright');
(async()=>{
 for(const [name,engine,opts] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']]]){
  if(process.env.QA_ONLY && name!==process.env.QA_ONLY)continue;
  const b=await engine.launch(engine===chromium?{channel:'chromium'}:{});
  try{
   const p=await b.newPage(opts), $=s=>p.locator(s), lot=s=>$('#lot-'+s), errors=[];
   p.on('pageerror',e=>errors.push(e.message));
   await p.route('https://api.designease.org/**',r=>{const q=r.request();return /\/house3d-api\/(scene|photo)(\/|$)/.test(new URL(q.url()).pathname)||['GET','HEAD'].includes(q.method())?r.continue():r.abort();});
   const root=await p.goto('https://designease.org/',{waitUntil:'domcontentloaded',timeout:120000});
   assert.equal(crypto.createHash('sha256').update(await root.body()).digest('hex'),process.env.QA_SHA256);
   assert.equal(await $('input[type=password],#password').count(),0);
   await $('#scene-address').fill('1208 Kinney Ave');await $('#scene-form button[type=submit]').click();
   await $('#lot-preview[data-ready=true]').waitFor({timeout:90000});await lot('propose').click();await lot('compare-link').click();
   const table=p.getByRole('table',{name:'House concepts'});await table.waitFor();
   const columns=await table.getByRole('button').all();assert.equal(columns.length,3); const observed={};
   for(const label of ['Hill Country Modern','Courtyard L','Stack House']){
    await table.getByRole('button',{name:new RegExp(label)}).click();await $('#lot-viewport canvas').waitFor();
    observed[label]=[await lot('house-size').innerText(), await lot('budget').innerText()];
    console.log(name,label,...observed[label]);assert.match(observed[label][1],/House-only estimate[\s\S]*\$[\d,]+\s*[–-]\s*\$[\d,]+/);
    const expected={'Hill Country Modern':'978','Courtyard L':'617','Stack House':'2,874'};
    assert.ok(observed[label][0].startsWith(expected[label]+' conditioned'),`${label} architecture footprint changed`);
   }
   for(const [index,label] of ['Hill Country Modern','Courtyard L','Stack House'].entries()){
    if(index && name==='phone')break;
    await table.getByRole('button',{name:new RegExp(label)}).click();
    await lot('photo-compare').click();await lot('photo-image').waitFor({timeout:135000});
    assert.match(await lot('photo-disclosure').innerText(),/Not a photo of the property/);
    const {w,h,src}=await lot('photo-image').evaluate(e=>({w:e.naturalWidth,h:e.naturalHeight,src:e.src}));
    assert.ok(w>=600&&h>=400);console.log(name,label,'real AI rendering',w,h);
    const jpeg=Buffer.from(src.split(',')[1],'base64');assert.equal(jpeg.readUInt16BE(0),0xffd8);
    if(name==='desktop') await fs.writeFile(`${process.env.QA_OUT}/arch-${index}.jpg`,jpeg);
    await lot('photo-model').click();assert.ok(await $('#lot-viewport canvas').isVisible());
    await lot('photo-start').click();assert.ok(await lot('photo-image').isVisible());
    if(index===0){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${process.env.QA_OUT}/designease-arch-live-${name}.png`});}
    const dl=p.waitForEvent('download');await lot('photo-download').click();assert.deepEqual(await fs.readFile(await(await dl).path()),jpeg);
   }
   await lot('refine-open').click();assert.ok(await lot('refine-form').isVisible());await lot('refine-close').click();await lot('compare-link').click();await lot('only').click();assert.match(await lot('budget').innerText(),/No design yet/);
   await lot('back').click();let link=$('#scene-list a').first();await link.click();await $('body[data-ready=true] #viewport canvas').waitFor({timeout:90000});
   await $('#tool-toggle').click();if(!await $('[data-tab=bloom]').isVisible())await $('[data-tools=bloom]').click();if(await $('[data-tab=bloom]').isVisible())await $('[data-tab=bloom]').click();
   await $('#bloom').waitFor();assert.match(await $('#bl-style').textContent(),/Orchid plume/);assert.match(await $('#bl-planter-h').locator('..').textContent(),/Base height \(inches\)/);
   await $('#tool-close').click();
   await p.evaluate(()=>localStorage.setItem('live-oak-design-v1:views',JSON.stringify([{name:'QA overhead',view:{eye:[28,88,-10.9],target:[28,0,-11],floor:'ground'}}])));
   await p.reload({waitUntil:'domcontentloaded',timeout:120000});await $('body[data-ready=true] #viewport canvas').waitFor({timeout:90000});
   if(!await $('[data-tab=files]').isVisible()){await $('#tool-toggle').click();if(!await $('[data-tab=files]').isVisible())await $('[data-tools=project]').click();}
   await $('[data-tab=files]').click();await $('#files summary').click();await p.getByRole('button',{name:'QA overhead',exact:true}).click();await $('#tool-close').click();
   const canvas=$('#viewport canvas');await canvas.scrollIntoViewIfNeeded();
   outer:for(const y of [.51,.57,.44,.64,.36,.71])for(const x of [.37,.45,.53,.61,.29,.69]){
    const r=await canvas.boundingBox();const px=r.x+r.width*x,py=r.y+r.height*y;
    if(!await p.evaluate(([x,y])=>document.elementFromPoint(x,y)?.matches('#viewport canvas'),[px,py]))continue;
    await p.mouse.click(px,py);if(await $('#shop-this-open').isVisible())break outer;
   }
   await $('#shop-this-open').click();const total=await $('#budget-total').textContent();
   await $('#shop-this-results button').first().click();await p.waitForFunction(()=>document.querySelector('#budget-shop-preview').textContent.includes('New total of priced changes'));
   await $('#shop-this-apply').click();await p.waitForFunction(()=>document.querySelector('#shop-this-status').textContent.includes('Applied'));assert.notEqual(await $('#budget-total').textContent(),total);
   await $('#shop-this-undo').click();await p.waitForFunction(()=>document.querySelector('#shop-this-status').textContent.includes('Undid'));assert.equal(await $('#budget-total').textContent(),total);
   assert.equal(await $('input[type=password],#password').count(),0);assert.deepEqual(errors,[]);console.log(`PASS ${name}: real address, three concepts, rendering, toggle, download, keep/undo and Bloom`);
  }finally{await b.close();}
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
