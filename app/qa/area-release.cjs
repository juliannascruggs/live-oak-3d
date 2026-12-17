const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {createHash}=require('node:crypto');
const sha=b=>createHash('sha256').update(b).digest('hex');
(async()=>{
 const url=process.argv[2], live=new URL(url).hostname==='designease.org', ipad=process.env.QA_IPAD==='1';
 const b=await (ipad?webkit:chromium).launch(ipad?{}:{channel:'chromium'});
 try{
 const p=await b.newPage(ipad?devices['iPad Pro 11']:{viewport:{width:1440,height:900}}),errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/house3d-api/**',r=>{
  const req=r.request();try{if(live&&req.url().endsWith('/owner-ace')&&(req.method()==='OPTIONS'||['unlock','editor'].includes(req.postDataJSON()?.action)))return r.continue();}catch{}
  return r.abort();
 });
 const entry=await p.goto(url,{waitUntil:'domcontentloaded'});
 console.log('entry digest',sha(await entry.body()));
 if(live){const {studioLogin}=require('./outcome/studio-login.cjs');const editor=await studioLogin(p);assert.equal(editor,process.env.QA_SHA);console.log('editor digest',editor);}
 const link=p.locator('#scene-list a').filter({hasText:'Live Oak'});
 if(await link.isVisible())await link.click();
 await p.locator('body[data-ready=true]').waitFor({timeout:35000});
 const snapshot=()=>p.evaluate(()=>window.designView().camera);
 const state=()=>p.evaluate(()=>{const s=JSON.parse(localStorage.getItem('live-oak-design-v1'));return [s?.surfaceOps??[],s?.history?.cursor??0];});
 const camera=await snapshot(), before=await state();
 await p.locator('#plan-toggle').click();const svg=p.locator('#plan-map');
 const tap=async(x,z)=>{await svg.scrollIntoViewIfNeeded();const pos=await svg.evaluate((s,[x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON(),[x,z]);await (ipad?p.touchscreen.tap(pos.x,pos.y):p.mouse.click(pos.x,pos.y));};
 const paint=async()=>{await tap(17,-10);
 if(process.env.QA_BATH==='1'){
  await p.selectOption('#plan-brush','8');
  await svg.scrollIntoViewIfNeeded();
  const pts=await svg.evaluate(s=>[[36.9,-11.9],[37.3,-5.3]].map(([x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON()));
  await p.mouse.move(pts[0].x,pts[0].y);await p.mouse.down();await p.mouse.move(pts[1].x,pts[1].y,{steps:14});await p.mouse.up();
 }};await paint();
 const start=async(text)=>{await p.locator('#plan-request').fill(text);const t=Date.now();await p.locator('#plan-send').click();return t;};
 const brief=process.env.QA_BATH==='1'?'Reimagine this area as a dirty kitchen with a half bath under the stairs and a doorway':'Reimagine this area as a dirty kitchen';
 const t=await start(brief);await p.locator('#plan-job').waitFor({timeout:1000});
 const sink=p.locator('[data-plan-piece=sink]');await sink.waitFor({state:'attached',timeout:20000});
 console.log('first concept',Date.now()-t,'ms');if(process.env.QA_BATH==='1'){for(const k of ['toilet','door','vanity'])assert.equal(await svg.locator(`[data-plan-piece=${k}]`).count(),1);}
 await p.locator('#plan-concept').filter({hasText:'of 3'}).waitFor();
 const pieces=()=>svg.locator('[data-plan-piece]').evaluateAll(es=>es.map(e=>e.outerHTML));const first=await pieces();
 await p.locator('#plan-next').click();assert.match(await p.locator('#plan-concept').textContent(),/^2 of/);assert.notDeepEqual(await pieces(),first);
 assert.deepEqual(await state(),before);
 await p.locator('#plan-feedback').fill('Use white oak and open shelves');
 await p.locator('#plan-revise').click();await p.locator('[data-plan-piece=shelf]').waitFor({state:'attached'});
 assert.equal(await sink.getAttribute('fill'),'#b89567');
 if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/area-${ipad?'ipad':'desktop'}.png`});
 await p.locator('#plan-apply').click();assert.match(await p.locator('#plan-result').textContent(),/Kept/);
 assert.equal((await state())[1],before[1]+1);assert.ok((await state())[0].some(o=>o.conceptPiece==='sink'));
 await p.locator('#plan-undo').click();assert.deepEqual(await state(),before);
 await p.reload();await p.locator('body[data-ready=true]').waitFor({timeout:35000});
 await p.locator('#plan-toggle').click();await paint();await start(brief);
 await p.locator('[data-plan-piece=shelf]').waitFor({state:'attached'});assert.equal(await sink.getAttribute('fill'),'#b89567');
 await p.locator('#plan-discard').click();await sink.waitFor({state:'detached'});assert.deepEqual(await state(),before);
 await p.locator('#plan-close').click();const after=await snapshot();
 for(const k of Object.keys(camera))if(typeof camera[k]==='number')assert.ok(Math.abs(camera[k]-after[k])<1e-6);
 assert.deepEqual(errors,[]);console.log('Compare, revise, later reuse, Keep, Undo, Discard passed',ipad?'WebKit iPad':'Chromium desktop');
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
