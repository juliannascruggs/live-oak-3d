const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{
 const ipad=process.env.QA_IPAD==='1', b=await (ipad?webkit:chromium).launch({...ipad?{}:{channel:'chromium'},headless:!process.env.QA_MANUAL_LOGIN});
 try{
 const p=await b.newPage(ipad?devices['iPad Pro 11']:{viewport:{width:1440,height:900}}), errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/house3d-api/interpret',r=>r.abort());await p.route('**/house3d-api/requests',r=>r.abort());
 const url=process.argv[2], live=new URL(url).hostname==='designease.org';
 if(!live)await p.route('**/house3d-api/owner-ace',async route=>{
  const req=route.request().postDataJSON();assert.ok(['submit','status','cancel'].includes(req.action));
  if(req.action==='submit'){assert.equal(req.context.area.level,0);assert.ok(req.context.area.rooms.length);assert.ok(req.context.area.polygon.length>=3);return route.fulfill({json:{status:'queued'}});}
  if(req.action==='status')await new Promise(resolve=>setTimeout(resolve,350));
  return route.fulfill({json:{status:'failed'}});
 });
 await p.goto(url,{waitUntil:'domcontentloaded'});
 if(live){
  await p.locator('#studio-entry input[type=password]').waitFor();
  if(!process.env.QA_MANUAL_LOGIN)throw Error('Live QA needs QA_MANUAL_LOGIN=1 and secure interactive form login.');
  console.log('Unlock the studio using the password manager in the opened browser.');
 }
 const entry=p.locator('#scene-list a[href*="900-w-live-oak"]');await p.locator('body[data-ready=true]').or(entry).waitFor({timeout:live?180000:45000});if(await entry.isVisible())await entry.click();await p.locator('body[data-ready=true]').waitFor({timeout:live?180000:45000});
 assert.ok(await p.locator('#pt-add').isVisible());
 await p.locator('#plan-toggle').click({timeout:3000});
 assert.doesNotMatch(await p.locator('body').innerText(),/Select more|\bShift\b|double-click|double-tap/i);
 assert.ok(await p.getByText('Drag to paint an area, or tap a room. Then tell Ace what to change.',{exact:true}).isVisible());
 const submit=async(text)=>{
  await p.locator('#plan-request').fill(text);
  await p.evaluate(()=>{const result=document.querySelector('#plan-result');delete result.dataset.qaElapsed;document.querySelector('#plan-form').addEventListener('submit',()=>{const start=performance.now();new MutationObserver((_,o)=>{if(!result.textContent.trim())return;result.dataset.qaElapsed=String(performance.now()-start);o.disconnect();}).observe(result,{childList:true,subtree:true,characterData:true});},{once:true,capture:true});});
  await p.locator('#plan-send').click();
  await p.waitForFunction(()=>document.querySelector('#plan-result').dataset.qaElapsed!==undefined,{},{timeout:1000});
  assert.ok(await p.locator('#plan-result').isVisible());
  const ms=Number(await p.locator('#plan-result').getAttribute('data-qa-elapsed'));assert.ok(Number.isFinite(ms)&&ms<1000);console.log(text,Math.round(ms),'ms to response');
 };
 await p.selectOption('#plan-level','1');
 const svg=p.locator('#plan-map');assert.equal(await svg.getAttribute('data-level'),'1');
 const wall=svg.locator('[data-cuttable][data-length]');
 assert.ok(await wall.count()>0);
 const xy=await wall.evaluateAll(lines=>{const l=lines.sort((a,b)=>Number(b.dataset.length)-Number(a.dataset.length))[0];const s=l.ownerSVGElement;return new DOMPoint((+l.getAttribute('x1')+ +l.getAttribute('x2'))/2,(+l.getAttribute('y1')+ +l.getAttribute('y2'))/2).matrixTransform(s.getScreenCTM()).toJSON();});
 async function paint(){if(ipad)await p.touchscreen.tap(xy.x,xy.y);else{await p.mouse.move(xy.x-3,xy.y);await p.mouse.down();await p.mouse.move(xy.x+3,xy.y,{steps:5});await p.mouse.up();}await p.locator('#plan-selection').filter({hasText:'Upstairs'}).waitFor();}
 await paint();if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/plan-paint${ipad?'-ipad':''}.png`});
 const edit=async word=>{const t=Date.now();await submit(word==='door'?'put a door here':'add a window here');const cut=svg.locator(`[data-plan-opening=${word}]`);await cut.waitFor({state:'attached',timeout:5000});console.log(`${word}: ${Date.now()-t} ms`);assert.equal(await cut.count(),1);assert.match(await p.locator('#plan-result').textContent(),new RegExp(`Added.*${word}`,'i'));};
 await edit('door');
 if(process.argv[2].includes('qa=')){
 const mesh=()=>p.evaluate(()=>{const found=[];qaScene.traverse(m=>{if(m.isMesh&&m.userData.planOpening)found.push([m.name,m.userData.planOpening]);});return found;});
 assert.ok((await mesh()).some(([name,kind])=>name==='Door leaf'&&kind==='door'));
 }
 await p.locator('#plan-undo').click();assert.equal(await svg.locator('[data-plan-opening]').count(),0);
 await edit('window');await p.reload();await p.locator('body[data-ready=true]').waitFor({timeout:live?180000:45000});await p.locator('#plan-toggle').click();await p.selectOption('#plan-level','1');await svg.locator('[data-plan-opening=window]').waitFor({state:'attached'});
 await p.selectOption('#plan-level','0');
 const ground=await svg.evaluate(s=>new DOMPoint(17,-10).matrixTransform(s.getScreenCTM()).toJSON());
 if(ipad)await p.touchscreen.tap(ground.x,ground.y);else await p.mouse.click(ground.x,ground.y);
 for(const text of ['Reimagine this area as a dirty kitchen with a half bath under the stairs and a doorway','redesign this as a mudroom with a bench','asdf']){
  await submit(text);
  await svg.locator('#plan-work > *').first().waitFor({state:'attached',timeout:3000});
  assert.equal(await p.locator('#viewport').getAttribute('data-plan-work-area'),'true');
  if(process.env.QA_SHOTS&&text.startsWith('Reimagine'))await p.screenshot({path:`${process.env.QA_SHOTS}/plan-working${ipad?'-ipad':''}.png`});
  await p.locator('#plan-result').filter({hasText:/Done:|still here/}).waitFor({timeout:110000});
  if(!(await p.locator('#plan-result').textContent()).startsWith('Done:'))assert.equal(await p.locator('#plan-request').inputValue(),text);
  assert.equal(await svg.locator('#plan-work > *').count(),0);
 }
 await p.locator('#plan-close').click();assert.ok(await p.locator('#viewport').isVisible());assert.ok(await p.locator('#pt-add').isVisible());assert.deepEqual(errors,[]);
 console.log(`${ipad?'iPad WebKit touch':'desktop Chromium drag'}: plan level, instant openings, undo, reload, return to 3D`);
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
