const assert=require('node:assert/strict'), fs=require('node:fs/promises'), path=require('node:path'), crypto=require('node:crypto');
const {chromium,webkit,devices}=require('playwright'), {PNG}=require('pngjs');
const URL=process.env.QA_URL||'https://designease.org/', OUT=process.env.QA_OUT;
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const phone=process.env.QA_PHONE==='1';
(async()=>{
 const b=phone?await webkit.launch():await chromium.launch({channel:'chromium'});
 let failures=0;
 try{
  const p=await b.newPage(phone?{...devices['iPhone 13'],acceptDownloads:true}:{viewport:{width:1180,height:820},acceptDownloads:true});
  const $=s=>p.locator(s), lot=s=>$('#lot-'+s), errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  // Optional pre-release check: replace only the document, not the live APIs.
  if(process.env.QA_STAGE) await p.route(URL,r=>r.request().isNavigationRequest()?r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}):r.continue());
  const root=await p.goto(URL,{waitUntil:'domcontentloaded',timeout:120000});
  const digest=sha(await root.body()); console.log('HTML:',digest);assert.equal(digest,process.env.QA_SHA256);
  assert.equal(await $('input[type=password]').count(),0);
  await $('#scene-address').fill('1208 Kinney Ave');await $('#scene-form button[type=submit]').click();
  await $('#lot-preview[data-ready=true]').waitFor({timeout:90000});
  assert.match(await lot('address').innerText(),/1208 Kinney/i);
  const canvas=$('#lot-viewport canvas');
  const render=async()=>{await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));return canvas.screenshot({timeout:15000});};
  if(!process.env.QA_SKIP_OUTLINE){
   const on=await render();await lot('outline').click();assert.equal(await lot('outline').getAttribute('aria-pressed'),'false');
   const off=await render();await lot('outline').click();assert.equal(await lot('outline').getAttribute('aria-pressed'),'true');const restored=await render();
   const a=PNG.sync.read(on), z=PNG.sync.read(off);assert.equal(a.width,z.width);assert.equal(a.height,z.height);
   let changed=0;for(let i=0;i<a.data.length;i+=4)if(Math.max(...[0,1,2].map(k=>Math.abs(a.data[i+k]-z.data[i+k])))>35)changed++;
   await fs.writeFile(path.join(OUT,'outline-on.png'),on);await fs.writeFile(path.join(OUT,'outline-off.png'),off);
   try{assert.equal(sha(on),sha(restored),'On must restore exact same canvas');assert.ok(changed>100&&changed/a.width/a.height<.05,`Expected a visible boundary-only change, got ${changed} pixels`);console.log('PASS Lot outline ON → OFF → ON, changed pixels:',changed);}catch(e){failures++;console.error('FAIL Lot outline:',e.message);}
  }
  if(!process.env.QA_SKIP_PHOTO){
   await lot('propose').click();
   for(const [index,label] of (process.env.QA_ONE?[process.env.QA_ONE]:['Stack House','Hill Country Modern','Courtyard L']).entries()){
    const slug=label.toLowerCase().replaceAll(' ','-');
    try{
     if(await lot('try').isVisible())await lot('try').click();else await lot('compare-link').click();
     await lot('choices').getByRole('button',{name:label,exact:true}).click();
     const selection=await lot('mode').textContent(); assert.match(selection,new RegExp(label,'i'));
     await p.evaluate(()=>scrollTo(0,0));
     const capture=p.waitForRequest(r=>r.method()==='POST'&&r.url().endsWith('/house3d-api/photo'),{timeout:20000});
     const start=Date.now(); await lot('photo-start').click(); const request=await capture;
     const post=await request.response();assert.equal(post.status(),202);
     await fs.writeFile(path.join(OUT,`${slug}-input.png`),request.postDataBuffer());
     const {id}=await post.json();let data;
     await p.waitForResponse(async r=>{if(!r.url().endsWith('/photo/'+id))return false;data=await r.json();return data.status!=='rendering';},{timeout:130000});
     if(data.status!=='ready'){await p.screenshot({path:path.join(OUT,slug+'-failed.png')});throw Error(`Job ${data.status}; ${await lot('photo-message').innerText()}`);}
     const img=lot('photo-image');await img.waitFor();const photo=await img.evaluate(async i=>{await i.decode();return {width:i.naturalWidth,height:i.naturalHeight,src:i.src};});
     assert.ok(photo.width>=600&&photo.height>=400);assert.match(await lot('photo-disclosure').innerText(),/not a photo of the property/i);
     const jpeg=Buffer.from(photo.src.split(',')[1],'base64');assert.equal(jpeg.readUInt16BE(),0xffd8);assert.deepEqual(jpeg,Buffer.from(data.image,'base64'));
     await fs.writeFile(path.join(OUT,slug+'.jpg'),jpeg);
     await img.scrollIntoViewIfNeeded();await p.screenshot({path:path.join(OUT,slug+'.png')});
     const dl=p.waitForEvent('download');await lot('photo-download').click();assert.deepEqual(await fs.readFile(await(await dl).path()),jpeg);
     await lot('photo-model').click();await canvas.waitFor();assert.equal(await lot('mode').textContent(),selection);
     if(index===0){await lot('refine-open').click();await lot('refine-form').waitFor();await lot('refine-close').click();}
     console.log(`PASS AI preview ${label}: ${photo.width}×${photo.height}, ${(Date.now()-start)/1000}s, overlap ${data.score}, warning ${data.warning}, download exact, same 3D concept`);
    }catch(e){failures++;console.error('FAIL AI preview',label,e.message);}
   }
  }
  assert.deepEqual(errors,[]);
 }finally{await b.close();}
 if(failures)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;});
