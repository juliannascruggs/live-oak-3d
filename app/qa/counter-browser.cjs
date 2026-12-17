const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{for(const [name,engine,opts] of [['desktop',chromium,{viewport:{width:1440,height:900}}],['phone',webkit,devices['iPhone 13']],['small-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}}]]){
 if(process.env.QA_ONLY&&!process.env.QA_ONLY.split(',').includes(name))continue;
 const b=await engine.launch(engine===chromium?{channel:'chromium'}:{});try{
 const p=await b.newPage(opts),errors=[];p.on('pageerror',e=>errors.push(e.message));
 const base=process.env.QA_URL||'https://designease.org/';
 const pose={floor:'ground',eye:[19.2,9,-4],target:[19.2,2.5,-14]};
 await p.addInitScript(pose=>{if(!localStorage.getItem('live-oak-design-v1:views'))localStorage.setItem('live-oak-design-v1:views',JSON.stringify([{name:'QA Counter',view:pose}]));},pose);
 await p.goto(base+'?scene=900-w-live-oak-st'+(new URL(base).hostname==='127.0.0.1'?'&qa':''),{waitUntil:'domcontentloaded'});await p.locator('body[data-ready=true] canvas').first().waitFor();
 assert.equal(await p.locator('#password').count(),0);
 const tap=async s=>{const l=p.locator(s);await (opts.hasTouch?l.tap({timeout:10000}):l.click({timeout:10000}));};
 const local=new URL(base).hostname==='127.0.0.1';
 if(local){await tap('#ground');await p.evaluate(v=>qaEditView(v.eye,v.target),pose);}else{
  await tap('#tool-toggle');await tap('[aria-controls=group-project]');await tap('[data-tab=files]');await tap('#files summary:text-is("Camera bookmarks")');await tap('#view-bookmarks button:text-is("QA Counter")');
 }
 const canvas=p.locator('#viewport canvas');await canvas.scrollIntoViewIfNeeded();
 const xy=local?await p.evaluate(()=>qaProject(18.7,3.045,-13.4)):JSON.parse(process.env.QA_HIT)[name];
 if(local)assert.equal(await p.evaluate(pt=>qaHit(...pt)?.name,xy),'Island counter');
 console.log(name,'point',JSON.stringify(xy));
 await (opts.hasTouch?p.touchscreen.tap(...xy):p.mouse.click(...xy));
 assert.match(await p.locator('#selection-label').innerText(),/Kitchen island/);
 const row=()=>p.locator('#estimate-rows').innerText();const total=()=>p.locator('#budget-total').innerText();
 const snapshot=local?await p.evaluate(()=>({cam:qaCamera(),pieces:qaCounterPieces(),design:qaDesign()})):null;
 const old=await total();await tap('#shop-this-open');
 assert.match(await p.locator('#shop-this-target').innerText(),/Island counter · [\d.]+ sq ft/);
 assert.ok(await p.getByRole('button',{name:'Preview Solid Hevea Butcher Block'}).isDisabled());
 const product=p.getByRole('button',{name:'Preview KASKER Concrete-Effect Quartz'});
 await (opts.hasTouch?product.tap():product.click());
 assert.match(await p.locator('#shop-this-cost').innerText(),/sq ft × \$69\.00/);
 assert.equal(await total(),old);
 const expect=(await p.locator('#budget-shop-preview').innerText()).match(/If applied (\$[\d,.]+)/)[1];
 if(local){const preview=await p.evaluate(()=>({cam:qaCamera(),pieces:qaCounterPieces(),design:qaDesign()}));assert.deepEqual(preview.cam,snapshot.cam);assert.deepEqual(preview.design,snapshot.design);assert.equal(preview.pieces.filter((q,i)=>q.color!==snapshot.pieces[i].color).length,1);}
 const shot=async mode=>{if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/counter-${name}-${mode}.png`});};
 await shot('preview');await tap('#shop-this-apply');assert.equal(await total(),expect);
 if(local){const rows=await p.evaluate(()=>qaEstimate().filter(r=>r.category==='Countertops'));assert.equal(rows.length,1);assert.equal(rows[0].price,69);assert.equal(rows[0].rate,0);}
 await shot('applied');await tap('#shop-this-undo');assert.equal(await total(),old);
 if(local){assert.deepEqual(await p.evaluate(()=>qaCounterPieces()),snapshot.pieces);assert.deepEqual(await p.evaluate(()=>qaDesign()),snapshot.design);}
 await shot('undone');assert.deepEqual(errors,[]);console.log(`PASS ${name}: ${old} → ${expect} → ${old}`);
 }finally{await b.close();}
}})().catch(e=>{console.error(e);process.exitCode=1;});
