const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const mode=process.env.QA_MODE||'staged',dir=process.env.QA_SHOTS,origin='https://designease.org/',id=process.env.QA_ADDRESS||'1208';
(async()=>{const device=process.env.QA_DEVICE||'desktop';const b=await (device==='desktop'?chromium.launch({channel:'chromium'}):webkit.launch());
 try{const p=await b.newPage(device==='desktop'?{viewport:{width:1440,height:900}}:device==='small'?{...devices['iPhone SE'],viewport:{width:375,height:667}}:device==='mini'?devices['iPhone SE']:devices['iPhone 13']);const $=s=>p.locator(s),tap=s=>$(s).click({timeout:10000}),errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 if(process.env.QA_STAGE)await p.route(origin,r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
 if(process.env.QA_FIXTURE){const ready=JSON.parse(fs.readFileSync(`${__dirname}/budget-fixtures/${id}.json`));const headers={'Access-Control-Allow-Origin':'https://designease.org','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'GET,POST,OPTIONS'};
  await p.route('https://api.designease.org/house3d-api/scene**',r=>{const method=r.request().method();return r.fulfill(method==='OPTIONS'?{status:204,headers}:{headers,status:method==='POST'?202:200,json:method==='POST'?{lookup:'a'.repeat(32)}:ready});});}
 const res=await p.goto(origin,{waitUntil:'domcontentloaded'});const sha=crypto.createHash('sha256').update(await res.body()).digest('hex');if(process.env.QA_DIGEST)assert.equal(sha,process.env.QA_DIGEST);
 assert.equal(await $('#password').count(),0);await $('#scene-address').fill(id==='1208'?'1208 Kinney Ave':'1805 Barbara St');await tap('#scene-form button[type=submit]');await $('#lot-preview[data-ready=true]').waitFor({timeout:90000});await tap('#lot-propose');
 const canvas=$('#lot-viewport canvas');
 const names=id==='1208'?['Kinney Split','Courtyard L','Stack House']:['Stack House','Courtyard L','Porch House'];
 for(const [i,name] of names.entries()){
  await tap('#lot-compare-link');const table=p.getByRole('table',{name:'House concepts'});assert.equal(await table.getByRole('button').count(),3);
  await table.getByRole('button',{name:new RegExp(name)}).click();await p.evaluate(()=>scrollTo(0,0));
  await canvas.screenshot({path:`${dir}/${mode}-${id}-${device}-${i}.png`});
  await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${dir}/${mode}-${id}-${device}-${i}-ui.png`});
  if(device==='small'||device==='mini'){const v=await $('#lot-refine-open').evaluate(e=>[e.getBoundingClientRect().bottom,innerHeight,scrollY]);console.log('short phone CTA bottom / viewport / scroll',v);if(mode!=='base')assert.ok(v[0]<=v[1]+1&&v[2]===0,'Edit this house must fit after switching every concept');}
  if(mode==='base'||(process.env.QA_REAL_PHOTO&&i!==0))continue;
  assert.match(await $('#lot-project').textContent(),/Deep shade overhang/);
  if(process.env.QA_REAL_PHOTO){await p.getByRole('button',{name:'AI preview',exact:true}).click();if(await $('#lot-photo-start').isVisible())await tap('#lot-photo-start');await p.waitForFunction(()=>{const img=document.querySelector('#lot-photo-image');return !img.hidden&&img.naturalWidth>=600;},null,{timeout:135000});const src=await $('#lot-photo-image').getAttribute('src');fs.writeFileSync(`${dir}/${mode}-${id}-${device}-photo.jpg`,Buffer.from(src.split(',')[1],'base64'));await p.getByRole('button',{name:'3D model',exact:true}).click();}
  for(const cmd of ['deeper overhang','remove the terrace']){
   const before=await $('#lot-budget').textContent();await tap('#lot-refine-open');await $('#lot-refine-text').fill(cmd);await tap('#lot-refine-preview');await tap('#lot-refine-apply');assert.notEqual(await $('#lot-budget').textContent(),before,`${cmd} must update cost`);await tap('#lot-refine-undo');assert.equal(await $('#lot-budget').textContent(),before,'undo restores exact estimate');console.log(mode,device,name,cmd,before);
  }
 }
 assert.deepEqual(errors,[]);console.log('PASS',mode,device,id,sha);
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});