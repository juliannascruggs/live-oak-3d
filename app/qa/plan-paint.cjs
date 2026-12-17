const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
(async()=>{
 const ipad=process.env.QA_IPAD==='1', b=await (ipad?webkit:chromium).launch(ipad?{}:{channel:'chromium'});
 try{
 const p=await b.newPage(ipad?devices['iPad Pro 11']:{viewport:{width:1440,height:900}}), errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/house3d-api/interpret',r=>r.abort());await p.route('**/house3d-api/requests',r=>r.abort());
 await p.goto(process.argv[2],{waitUntil:'domcontentloaded'});const entry=p.locator('#scene-list a[href*="900-w-live-oak"]');await p.locator('body[data-ready=true]').or(entry).waitFor({timeout:45000});if(await entry.isVisible())await entry.click();await p.locator('body[data-ready=true]').waitFor({timeout:45000});
 await p.locator('#plan-toggle').click({timeout:3000});
 await p.selectOption('#plan-level','1');
 const svg=p.locator('#plan-map');assert.equal(await svg.getAttribute('data-level'),'1');
 const wall=svg.locator('[data-cuttable][data-length]');
 assert.ok(await wall.count()>0);
 const xy=await wall.evaluateAll(lines=>{const l=lines.sort((a,b)=>Number(b.dataset.length)-Number(a.dataset.length))[0];const s=l.ownerSVGElement;return new DOMPoint((+l.getAttribute('x1')+ +l.getAttribute('x2'))/2,(+l.getAttribute('y1')+ +l.getAttribute('y2'))/2).matrixTransform(s.getScreenCTM()).toJSON();});
 async function paint(){if(ipad)await p.touchscreen.tap(xy.x,xy.y);else{await p.mouse.move(xy.x-3,xy.y);await p.mouse.down();await p.mouse.move(xy.x+3,xy.y,{steps:5});await p.mouse.up();}await p.locator('#plan-selection').filter({hasText:'Upstairs'}).waitFor();}
 await paint();if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/plan-paint${ipad?'-ipad':''}.png`});
 const edit=async word=>{await p.locator('#plan-request').fill(word==='door'?'put a door here':'add a window here');const t=Date.now();await p.locator('#plan-send').click();const cut=svg.locator(`[data-plan-opening=${word}]`);await cut.waitFor({state:'attached',timeout:5000});console.log(`${word}: ${Date.now()-t} ms`);assert.equal(await cut.count(),1);assert.match(await p.locator('#plan-result').textContent(),new RegExp(`Added.*${word}`,'i'));};
 await edit('door');
 if(process.argv[2].includes('qa=')){
 const mesh=()=>p.evaluate(()=>{const found=[];qaScene.traverse(m=>{if(m.isMesh&&m.userData.planOpening)found.push([m.name,m.userData.planOpening]);});return found;});
 assert.ok((await mesh()).some(([name,kind])=>name==='Door leaf'&&kind==='door'));
 }
 await p.locator('#plan-undo').click();assert.equal(await svg.locator('[data-plan-opening]').count(),0);
 await edit('window');await p.reload();await p.locator('body[data-ready=true]').waitFor({timeout:45000});await p.locator('#plan-toggle').click();await p.selectOption('#plan-level','1');await svg.locator('[data-plan-opening=window]').waitFor({state:'attached'});
 await p.locator('#plan-close').click();assert.ok(await p.locator('#viewport').isVisible());assert.deepEqual(errors,[]);
 console.log(`${ipad?'iPad WebKit touch':'desktop Chromium drag'}: plan level, instant openings, undo, reload, return to 3D`);
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
