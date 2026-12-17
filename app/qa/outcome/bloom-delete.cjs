const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {studioLogin,studioRequest}=require('./studio-login.cjs');
const URL_TO_TEST=process.argv[2]||'https://designease.org/';
const live=new URL(URL_TO_TEST).origin==='https://designease.org';
const ipad=process.env.QA_IPAD==='1';
const sha=b=>createHash('sha256').update(b).digest('hex');
(async()=>{
 const browser=await (ipad?webkit:chromium).launch(ipad?{}:{channel:'chromium'});
 try{
 const page=await browser.newPage(ipad?{...devices['iPad Pro 11'],deviceScaleFactor:1}:{viewport:{width:1440,height:900}});
 page.setDefaultTimeout(15000);
 await page.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','off'));
 const errors=[],blocked=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>['GET','HEAD','OPTIONS'].includes(r.request().method())||studioRequest(r.request())?r.continue():(blocked.push(new URL(r.request().url()).pathname),r.abort()));
 // Observe the production renderer. No test-only setters or synthetic selection events.
 await page.addInitScript(()=>{const hub=new EventTarget();window.__THREE_DEVTOOLS__=hub;hub.addEventListener('observe',e=>{const r=e.detail;if(r.isWebGLRenderer){const orig=r.render;r.render=function(scene,camera,...args){if(scene.getObjectByName('Bloom placement'))window.bloomRender={scene,camera};return orig.call(this,scene,camera,...args);};}});});
 const editorResponse=()=>page.waitForResponse(r=>studioRequest(r.request())&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor');
 const res=await page.goto(URL_TO_TEST,{waitUntil:'domcontentloaded'});assert(res.ok());const shell=sha(await res.body());
 const editor=live?await studioLogin(page):shell;assert(editor);if(process.env.QA_EDITOR_SHA)assert.equal(editor,process.env.QA_EDITOR_SHA);
 console.log(JSON.stringify({engine:ipad?'iPad-size WebKit':'desktop Chromium',shell,editor}));
 const q=id=>page.locator(`#${id}`),press=id=>ipad?q(id).tap():q(id).click(),canvas=page.locator('#viewport canvas');
 const entry=page.locator('#scene-list a[href*="900-w-live-oak"]');
 if(await entry.isVisible()){const reload=live?editorResponse():null;await entry.click();if(reload)assert.equal(sha((await (await reload).json()).html),editor);}
 const ready=()=>page.locator('body[data-ready=true]').waitFor({timeout:60000});await ready();
 async function tool(group,panel){await press('tool-toggle');await page.locator(`[data-tools=${group}]`).click();await page.locator(`[data-tab=${panel}]`).click();}
 const at=([x,y],mods)=>ipad?page.touchscreen.tap(x,y):page.mouse.click(x,y,mods);
 const showCanvas=()=>canvas.evaluate(e=>e.scrollIntoView({block:'start'}));
 const snap=()=>page.evaluate(()=>{
  const {scene,camera}=bloomRender,frame=scene.getObjectByName('Bloom placement'),sculpture=frame.getObjectByName('Bloom sculpture'),geo=[];
  sculpture?.traverseVisible(m=>{if(m.isMesh)geo.push([m.name,m.geometry.attributes.position.count,m.material.color?.getHex(),m.position.toArray()]);else if(m.isLight)geo.push([m.name,m.intensity,m.color.getHex(),m.position.toArray()]);});
  const overlay=scene.getObjectByName('Selection highlight');
  const mark=overlay?.children.some(n=>n.isLineSegments&&n.visible&&n.geometry.attributes.position.count>0);
  return {geo,mark,pose:[...camera.position.toArray(),...camera.quaternion.toArray()],frame:frame.matrix.toArray()};
 });
 const coords=async(name)=>page.evaluate(name=>{
  const {scene,camera}=bloomRender,canvas=document.querySelector('#viewport canvas'),r=canvas.getBoundingClientRect();
  const o=scene.getObjectByName(name);if(!o)return null;
  o.updateWorldMatrix(true,false);camera.updateMatrixWorld();o.geometry.computeBoundingBox();
  const p=o.geometry.boundingBox.getCenter(o.position.clone());if(name==='Black steel base')p.y+=.2;else p.y+=.01;
  p.applyMatrix4(o.matrixWorld).project(camera);return [r.x+(1+p.x)*r.width/2,r.y+(1-p.y)*r.height/2];
 },name);
 const shot=async name=>{if(process.env.QA_SHOTS){await page.waitForTimeout(350);await page.screenshot({path:`${process.env.QA_SHOTS}/${ipad?'ipad':'desktop'}-${name}.png`});}};
 await press('ground');await tool('bloom','bloom');await showCanvas();
 const floor=await page.evaluate(()=>{
  const {scene,camera}=bloomRender,canvas=document.querySelector('#viewport canvas'),r=canvas.getBoundingClientRect();
  // Project an unobstructed ground-floor point into the ordinary browser viewport.
  const p=camera.position.clone().set(16,.02,-8).project(camera);
  return [r.x+(1+p.x)*r.width/2,r.y+(1-p.y)*r.height/2];
 });
 assert(await page.evaluate(p=>document.elementFromPoint(...p)?.matches('canvas'),floor),`Floor point not on canvas: ${floor}`);
 await at(floor);await press('bl-go');await page.waitForFunction(()=>document.querySelector('#bl-strip-count').textContent==='3 of 3 ready',{},{timeout:60000});
 await page.locator('#bl-strip button').nth(1).click();await press('tool-close');await showCanvas();
 const before=await snap();assert(before.geo.length>10,'Expected the generated Bloom in the real render');
 const pt=await coords('Black steel base');assert(pt);
 assert(await page.evaluate(p=>document.elementFromPoint(...p)?.matches('canvas'),pt),`Bloom center not on canvas: ${pt}`);
 await at(pt);const label=await q('selection-label').textContent();
 assert(await q('selected-panel').isVisible()&&/^Bloom\b/.test(label),`Clicking the placed Bloom should select Bloom; selected: ${label||'(nothing)'}`);
 assert((await snap()).mark,'No visible-model selection outline geometry');
 await shot('selected');
 await press('delete');const removed=await snap();assert.equal(removed.geo.length,0,'Bloom geometry survived Delete');
 assert(removed.pose.every((v,i)=>Math.abs(v-before.pose[i])<1e-5),'Delete moved the camera');
 await shot('deleted');
 await press('bloom-delete-undo');assert.deepEqual((await snap()).geo,before.geo,'Visible Undo did not restore Bloom');
 assert.equal(await q('selection-label').textContent(),'Bloom');await shot('restored');
 if(!ipad){await at(pt);await page.keyboard.press('Delete');assert.equal((await snap()).geo.length,0);await page.keyboard.press('Control+z');assert.deepEqual((await snap()).geo,before.geo);
 await at(pt);await page.keyboard.press('Backspace');assert.equal((await snap()).geo.length,0);await press('bloom-delete-undo');}
 await press('delete');assert.equal((await snap()).geo.length,0);
 // Reload the normal authenticated entry to prove the deletion and its History entry persisted.
 const reload=live?editorResponse():null;const res2=await page.reload({waitUntil:'domcontentloaded'});assert.equal(sha(await res2.body()),shell);
 if(reload)assert.equal(sha((await (await reload).json()).html),editor);
 await ready();assert.equal((await snap()).geo.length,0,'Bloom came back after reload');
 await tool('project','history-panel');
 const list=q('history-list').getByRole('button');const labels=await list.allTextContents();
 assert.equal(labels.filter(s=>s==='Deleted Bloom').length,1,'Delete should have exactly one History row');
 const current=await q('history-list').locator('[aria-current=step]').textContent();assert.equal(current,'Deleted Bloom');
 await q('history-list').getByRole('button',{name:'Selected Bloom',exact:true}).click();
 const restored=await snap();assert.deepEqual(restored.geo,before.geo,'Undo did not restore the same meshes, colors and lights');assert.deepEqual(restored.frame,before.frame);
 assert.equal(await q('selection-label').textContent(),'Bloom');assert(restored.mark);
 await press('plan-toggle');const footprint=page.locator('#plan-map [data-bloom]');
 assert(await footprint.isVisible(),'Bloom footprint missing in Plan');
 if(ipad)await footprint.tap();else await footprint.click();
 assert.equal(await footprint.getAttribute('aria-pressed'),'true');
 await press('plan-bloom-delete');assert.equal(await footprint.count(),0);assert.equal((await snap()).geo.length,0);
 await press('bloom-delete-undo');assert.equal(await footprint.count(),1);assert.deepEqual((await snap()).geo,before.geo);
 await press('plan-close');assert.deepEqual((await snap()).geo,before.geo);assert(await q('budget-preview').isVisible());
 await press('selected-ace').catch(async()=>{await page.locator('nav [data-tab=ace]').click();});
 for(const text of ['delete this','remove the bloom']){
  if(!await q('ace-selection').isVisible()){await showCanvas();await at(await coords('Black steel base'));}
  await q('ace-request').fill(text);await press('ace-submit');await q('ace-undo').waitFor({state:'visible'});
  assert.equal((await snap()).geo.length,0,`Tell Ace failed: ${text}`);
  await press('ace-undo');assert.deepEqual((await snap()).geo,before.geo);
 }
 assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
 console.log(`PASS: clicked Bloom, outline + Selected panel, Delete ${before.geo.length} → 0 render parts, stable camera, button/History Undo and reload; Plan and Tell Ace Delete / Undo`);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
