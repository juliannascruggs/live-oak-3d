const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {studioLogin,studioRequest}=require('./outcome/studio-login.cjs');
const sha=b=>createHash('sha256').update(b).digest('hex');
(async()=>{
 const url=process.argv[2],live=new URL(url).hostname==='designease.org',ipad=process.env.QA_IPAD==='1', probe=!live&&new URL(url).searchParams.has('qa');
 const browser=await (ipad?webkit:chromium).launch(ipad?{}:{channel:'chromium'});
 try{
 const page=await browser.newPage(ipad?devices['iPad Pro 11']:{viewport:{width:1440,height:900}});
 const errors=[],blocked=[];
 page.on('pageerror',err=>errors.push(err.message));
 // Corrections must finish without sending any request. Abort business writes if the old editor falls through.
 await page.route('**/*',r=>['GET','HEAD','OPTIONS'].includes(r.request().method())||studioRequest(r.request())?r.continue():(blocked.push(new URL(r.request().url()).pathname),r.abort()));
 const res=await page.goto(url,{waitUntil:'domcontentloaded'});const shell=sha(await res.body());
 const editor=live?await studioLogin(page):shell;
 console.log(JSON.stringify({engine:ipad?'iPad-size WebKit':'Chromium desktop',shell,editor}));
 if(process.env.QA_EDITOR_SHA)assert.equal(editor,process.env.QA_EDITOR_SHA);
 if(!probe){
  const entry=page.locator('#scene-list a[href*="900-w-live-oak"]');
  const packageResponse=live?page.waitForResponse(r=>r.url().endsWith('/owner-ace')&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor'):null;
  await entry.click();
  if(packageResponse)assert.equal(sha((await (await packageResponse).json()).html),editor);
 }
 const q=id=>page.locator(`#${id}`), click=id=>q(id).click();
 await page.locator('body[data-ready=true]').waitFor({timeout:45000});
 await click('ground');await click('plan-toggle');
 const map=q('plan-map'), labels=()=>map.locator('.plan-label').allTextContents();
 const openings=()=>map.locator('.plan-existing-opening,.plan-opening,.plan-swing').evaluateAll(nodes=>nodes.map(n=>n.outerHTML));
 const openingsBefore=await openings();
 const walls=()=>map.locator('.plan-wall').evaluateAll(lines=>lines.map(l=>['x1','y1','x2','y2'].map(k=>+l.getAttribute(k))));
 const target=l=>l.every((v,i)=>Math.abs(v-[42.75,-10.875,39.1667,-10.875][i])<.03);
 const model=()=>page.evaluate(()=>{const out={};qaScene.traverse(m=>{if(m.isMesh&&m.visible&&(/^(Partition (569|97|A3|4)|Door leaf · (280|2A2)|Lower flight tread)$/.test(m.name)||m.name.startsWith('Door leaf · ')))out[m.name]=(out[m.name]||0)+1;});return out;});
 const exportMeshes=async()=>{
  await click('plan-close');await page.getByRole('button',{name:'Tools',exact:true}).click();
  const files=page.getByRole('button',{name:'Files',exact:true});
  if(!await files.isVisible())await page.getByRole('button',{name:'Project',exact:true}).click();
  await files.click();
  const downloaded=page.waitForEvent('download');await click('glb');
  const bytes=fs.readFileSync(await (await downloaded).path());assert.equal(bytes.toString('ascii',0,4),'glTF');
  const json=JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
  const counts={};for(const n of json.nodes){if(n.mesh!==undefined&&/^(Partition |Door leaf|Lower flight tread|Upper flight tread|Landing)/.test(n.name))counts[n.name]=(counts[n.name]||0)+1;}
  await click('plan-toggle');return counts;
 };
 const before=await labels(),wallBefore=await walls(), camera=await page.evaluate(()=>designView().camera), meshBefore=probe?await model():null;
 assert.equal(before.filter(s=>s==='Closet').length,2);assert.equal(wallBefore.filter(target).length,1);
 const beforeExport=process.env.QA_GLB?await exportMeshes():null;
 const select=async points=>{
  const pixels=await map.evaluate((s,p)=>p.map(([x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON()),points);
  if(ipad){for(const p of pixels)await page.touchscreen.tap(p.x,p.y);}
  else{await page.mouse.move(pixels[0].x,pixels[0].y);await page.mouse.down();for(const p of pixels.slice(1))await page.mouse.move(p.x,p.y,{steps:8});await page.mouse.up();}
 };
 const shot=async name=>{if(process.env.QA_SHOTS)await page.screenshot({path:`${process.env.QA_SHOTS}/${ipad?'ipad':'desktop'}-${name}.png`});};
 const roomFills=()=>map.locator('.plan-room').evaluateAll(p=>p.map(e=>e.getAttribute('points')));
 const roomFillsBefore=await roomFills();
 const openedFootprints=await map.evaluate((s,points)=>[...s.querySelectorAll('.plan-room')].filter(e=>points.some(([x,y])=>e.isPointInFill(new DOMPoint(x,y)))).map(e=>e.getAttribute('points')),[[40.5,-13.1],[36.8,-7.1]]);
 assert.equal(openedFootprints.length,2);
 await shot('plan-before');
 await select([[40.5,-13.1],[41.7,-13.1]]);await select([[36.8,-7.1],[38.3,-7.1]]);
 const submit=async(text,pattern)=>{
  const requestsBefore=blocked.length;
  await q('plan-request').fill(text);
  await page.evaluate(()=>{const result=document.querySelector('#plan-result');delete result.dataset.elapsed;document.querySelector('#plan-form').addEventListener('submit',()=>{const start=performance.now();new MutationObserver((_,o)=>{result.dataset.elapsed=performance.now()-start;o.disconnect();}).observe(result,{subtree:true,childList:true});},{capture:true,once:true});});
  await click('plan-send');
  assert.match(await q('plan-result').textContent(),pattern);
  const elapsed=Number(await q('plan-result').getAttribute('data-elapsed'));assert.ok(Number.isFinite(elapsed)&&elapsed>=0&&elapsed<1000,`${elapsed} ms`);
  if(!text.startsWith('asdf'))assert.equal(blocked.length,requestsBefore,'Instant correction made a network write');
  console.log(`${elapsed.toFixed(1)}ms: ${text}`);
 };
 await submit("These are not closets. They're open space. fix it",/Opened 2 areas/);
 assert.equal(await q('plan-request').inputValue(),'');
 assert.equal((await labels()).filter(s=>s==='Closet').length,0);
 assert.deepEqual((await labels()).filter(s=>/^(open space|other|unlabeled|area|hallway|corridor)$/i.test(s.trim())),[],'Open circulation must have no visible label');
 assert.doesNotMatch(await q('plan-selection').textContent(),/\b(?:open space|other|unlabeled)\b/i);
 assert.deepEqual(await roomFills(),roomFillsBefore.filter(p=>!openedFootprints.includes(p)),'Opened pockets must use the continuous floor, not separate outlined polygons');
 assert.deepEqual(await walls(),wallBefore.filter(l=>!target(l)));
 assert.deepEqual(await page.evaluate(()=>designView().camera),camera);
 const state=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('live-oak-design-v1')));
 const opened=await state();assert.equal(opened.history.cursor,1);assert.equal(opened.surfaceOps.filter(o=>o.kind==='delete').length,1);
 if(probe){const expected={...meshBefore};delete expected['Partition 569'];assert.deepEqual(await model(),expected);}
 assert.deepEqual(await openings(),openingsBefore,'Separate doors and openings must stay in place');
 await click('plan-clear');await shot('plan-after');
 if(beforeExport){assert.equal(beforeExport['Partition 569'],1);const expected={...beforeExport};delete expected['Partition 569'];assert.deepEqual(await exportMeshes(),expected);console.log('GLB: exact partition mesh removed; other partitions, doors and stair geometry unchanged');}

 await click('plan-undo');assert.deepEqual(await labels(),before);assert.deepEqual(await walls(),wallBefore);assert.deepEqual(await roomFills(),roomFillsBefore);if(probe)assert.deepEqual(await model(),meshBefore);
 await select([[40.5,-13.1],[41.7,-13.1]]);
 await submit('make this open space',/Opened 1 area/);
 assert.equal((await labels()).filter(s=>s==='Closet').length,1);
 assert.ok(!(await labels()).includes('Open space'));
 assert.deepEqual(await walls(),wallBefore.filter(l=>!target(l)));
 await click('plan-undo');await click('plan-clear');await select([[55.6,-9.5],[55.8,-9.5]]);
 await submit("This isn't a bathroom, it's a pantry",/Relabeled.*Pantry/);assert.ok((await labels()).includes('Pantry'));assert.deepEqual(await walls(),wallBefore);
 await click('plan-clear');await select([[7,.4],[7.5,.4]]);
 await submit('This is a hallway',/Removed the room label/);assert.ok(!(await labels()).includes('Hallway'));
 await click('plan-clear');await select([[40.5,-10.875],[41.3,-10.875]]);
 await submit("There's no wall here",/Removed.*partition/);assert.deepEqual(await walls(),wallBefore.filter(l=>!target(l)));
 await click('plan-undo');await click('plan-clear');
 await select([[40.5,-13.1],[41.7,-13.1]]);await select([[36.8,-7.1],[38.3,-7.1]]);
 // A stroke grazing adjacent rooms is not a series of explicit room taps.
 const extra=await map.evaluate(s=>[[36.9,-2.5],[40.8,-2.5]].map(([x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON()));
 await page.mouse.move(extra[0].x,extra[0].y);await page.mouse.down();await page.mouse.move(extra[1].x,extra[1].y,{steps:8});await page.mouse.up();
 await submit('these areas are incorrect and should just be open',/Opened 2 areas/);
 assert.deepEqual(await walls(),wallBefore.filter(l=>!target(l)));
 assert.equal((await labels()).filter(s=>s==='Closet').length,0);
 if(beforeExport){const expected={...beforeExport};delete expected['Partition 569'];assert.deepEqual(await exportMeshes(),expected);}
 await click('plan-undo');assert.deepEqual(await walls(),wallBefore);assert.equal((await labels()).filter(s=>s==='Closet').length,2);
 await submit('Make these open space',/Opened 2 areas/);
 await click('plan-clear');await select([[42.96,-6],[42.96,-5.5]]);
 await submit("There's no wall here",/didn’t remove|did not remove/i);assert.equal(await q('plan-request').inputValue(),"There's no wall here");
 await submit('asdf mouse moon',/preparing a design preview|request is still here/i);
 await page.waitForFunction(()=>document.querySelector('#plan-result').textContent.includes('still here'));
 const blockedBefore=blocked.filter(p=>p.endsWith('/owner-ace'));if(live)assert.equal(blockedBefore.length,1);
 assert.equal(await q('plan-request').inputValue(),'asdf mouse moon');
 assert.ok(blocked.length<=1,JSON.stringify(blocked));
 await click('plan-close');assert.ok(await q('plan-view').isHidden());assert.notEqual(await page.locator('body').getAttribute('data-edit-mode'),'plan');
 const fromReload=live?page.waitForResponse(r=>r.url().endsWith('/owner-ace')&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor'):null;
 await page.reload();await page.locator('body[data-ready=true]').waitFor({timeout:45000});
 if(fromReload)assert.equal(sha((await (await fromReload).json()).html),editor);
 await click('plan-toggle');assert.ok((await labels()).includes('Pantry'));assert.deepEqual(await walls(),wallBefore.filter(l=>!target(l)));
 assert.ok(!(await labels()).some(s=>/^(?:closet|open space|other|unlabeled|area)$/i.test(s)));
 assert.deepEqual(errors,[]);console.log('PASS: scoped correction, model, camera, Undo, variants, and reload');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
