// Two isolated browser contexts. Only the isolated feedback lane can write.
const assert=require('node:assert/strict');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {createHash,randomUUID}=require('node:crypto');
const {studioLogin}=require('./outcome/studio-login.cjs');
const sha=b=>createHash('sha256').update(b).digest('hex');
const url=process.argv[2], live=new URL(url).hostname==='designease.org';
const endpoint='https://api.designease.org/house3d-api/owner-ace', evaluation=randomUUID();
const brief='Reimagine this area as a dirty kitchen';
const state=p=>p.evaluate(()=>{const s=JSON.parse(localStorage.getItem('live-oak-design-v1'));return [s?.surfaceOps??[],s?.history?.cursor??0];});
// Keep the real worker's delivery pending on demand, to make the overlap
// deterministic on fast computers. No synthetic concept results are supplied.
function holdConcepts(){
 const Native=window.Worker;
 let held=[];
 window.qaHoldArea=false;
 window.qaReleaseArea=()=>{window.qaHoldArea=false;for(const fn of held.splice(0))fn();};
 window.Worker=class extends Native{
  set onmessage(handler){const hold=window.qaHoldArea;super.onmessage=e=>{if(hold&&window.qaHoldArea)held.push(()=>handler(e));else handler(e);};}
 };
}
async function main(){
 const desktop=await chromium.launch({channel:'chromium'});
 let tablet;
 try{
 const first=await desktop.newPage({viewport:{width:1440,height:900}});
 async function open(p){
  await p.addInitScript(holdConcepts);
  await p.addInitScript(id=>sessionStorage.setItem('designease-area-eval',id),evaluation);
  const errors=[], feedback=[];p.on('pageerror',e=>errors.push(e.message));
  await p.route('**/house3d-api/**',r=>{
   const req=r.request();try{
    if(req.url()===endpoint&&req.method()==='OPTIONS')return r.continue();
    const data=req.postDataJSON();
    if(req.url()===endpoint&&(['unlock','editor'].includes(data?.action)||
      (['area-feedback-save','area-feedback-list'].includes(data?.action)&&data.evaluation===evaluation)))return r.continue();
   }catch{}
   return r.abort();
  });
  p.on('response',r=>{if(r.url()===endpoint&&r.request().method()==='POST'&&r.request().postDataJSON()?.action?.startsWith('area-feedback-'))feedback.push(r.status());});
  const entry=await p.goto(url,{waitUntil:'domcontentloaded'}), entrySHA=sha(await entry.body());
  if(live){assert.equal(entrySHA,process.env.QA_ENTRY_SHA);assert.equal(await studioLogin(p,{fresh:true}),process.env.QA_SHA);}
  console.log('entry',entrySHA,'editor',process.env.QA_SHA||'local');
  const link=p.locator('#scene-list a').filter({hasText:'Live Oak'});if(await link.isVisible())await link.click();
  await p.locator('body[data-ready=true]').waitFor({timeout:45000});
  await p.locator('#plan-toggle').click();
  return {errors,feedback};
 }
 const a=await open(first);
 first.setDefaultTimeout(12000);
 const map=p=>p.locator('#plan-map'), sink=p=>map(p).locator('[data-plan-piece=sink]');
 async function paint(p,touch,x=17,z=-10){const svg=map(p);await svg.scrollIntoViewIfNeeded();const pt=await svg.evaluate((s,[x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON(),[x,z]);await(touch?p.touchscreen.tap(pt.x,pt.y):p.mouse.click(pt.x,pt.y));}
 async function ask(p,text=brief){await p.locator('#plan-request').fill(text);await p.locator('#plan-send').click();await sink(p).waitFor({state:'attached',timeout:20000});}
 await paint(first,false);await ask(first);
 assert.equal(await map(first).locator('[data-plan-piece=shelf]').count(),0);
 assert.notEqual(await sink(first).getAttribute('fill'),'#b89567');
 await first.locator('#plan-feedback').fill('Use white oak and open shelves');
 await first.locator('#plan-revise').click();
 await first.getByText('Feedback saved and shared across your devices.',{exact:true}).waitFor({timeout:8000});
 await map(first).locator('[data-plan-piece=shelf]').waitFor({state:'attached'});
 assert.equal(await sink(first).getAttribute('fill'),'#b89567');
 assert.ok(a.feedback.includes(200),'real feedback endpoint never returned 200');
 tablet=await webkit.launch();
 const second=await tablet.newPage(devices['iPad Pro 11']);
 const b=await open(second);
 assert.equal(await second.evaluate(()=>Object.keys(localStorage).some(k=>k.includes('area-feedback'))),false);
 await paint(second,true);await ask(second);
 await map(second).locator('[data-plan-piece=shelf]').waitFor({state:'attached'});
 assert.equal(await sink(second).getAttribute('fill'),'#b89567');
 assert.ok(b.feedback.includes(200));
 console.log('Feedback changed visible cabinet finish and shelving in a fresh WebKit studio');
 async function concurrent(p,touch){
  p.setDefaultTimeout(8000);
  const model=()=>p.evaluate(()=>({finishes:designView().finishes,camera:designView().camera}));
  const before=await model(), prior=await state(p);
  await p.evaluate(()=>{window.qaHoldArea=true;});
  await p.locator('#plan-request').fill('Reimagine this area as a prep kitchen');
  const click=sel=>p.locator(sel)[touch?'tap':'click']();
  await click('#plan-send');
  await p.locator('#plan-job-state').filter({hasText:'You can keep editing'}).waitFor();
  await click('#plan-close');
  await click('#tool-toggle');
  const materials=p.locator('[data-tab="materials"]').first();
  const group=await materials.evaluate(el=>el.closest('.tool-items')?.id);
  if(group&&!await p.locator('#'+group).isVisible())await click(`[aria-controls="${group}"]`);
  await materials[touch?'tap':'click']();
  await p.locator('#surface').selectOption('exterior');
  const finish=await p.locator('#finish option').evaluateAll((options,original)=>options.find(o=>!['custom',original].includes(o.value)).value,before.finishes.exterior.key);
  await p.locator('#finish').selectOption(finish);
  await p.getByRole('button',{name:'Apply material',exact:true})[touch?'tap':'click']();
  const edited=await model();
  assert.equal(edited.finishes.exterior.key,finish);
  assert.notEqual(edited.finishes.exterior.key,before.finishes.exterior.key);
  assert.equal((await state(p))[1],prior[1]+1);
  assert.match(await p.locator('#plan-toggle').textContent(),/designing/);
  await click('#plan-toggle');
  assert.match(await p.locator('#plan-job-state').textContent(),/You can keep editing/);
  assert.equal(await sink(p).count(),0,'concept appeared before the finish edit');
  await p.locator('#plan-level').selectOption('1');
  const wall=await map(p).locator('[data-cuttable]').evaluateAll(lines=>{
   const l=lines.sort((a,b)=>+b.dataset.length-+a.dataset.length)[0];
   return [(l.x1.baseVal.value+l.x2.baseVal.value)/2,(l.y1.baseVal.value+l.y2.baseVal.value)/2];
  });
  await paint(p,touch,...wall);
  await p.locator('#plan-request').fill('Put a door here');
  await click('#plan-send');
  const door=map(p).locator('[data-plan-opening=door]');
  await door.waitFor({state:'attached'});
  const opening=(await state(p))[0].find(o=>o.openingType==='door');
  assert.equal(opening.w,32);assert.equal(opening.h,80);
  const span=await door.evaluate(l=>Math.hypot(l.x2.baseVal.value-l.x1.baseVal.value,l.y2.baseVal.value-l.y1.baseVal.value));
  assert.ok(Math.abs(span*12-32)<.01);
  assert.match(await p.locator('#plan-toggle').textContent(),/designing/);
  await p.locator('#plan-level').selectOption('0');
  assert.match(await p.locator('#plan-job-state').textContent(),/You can keep editing/);
  if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/area-working-${touch?'ipad':'desktop'}.png`});
  await p.evaluate(()=>window.qaReleaseArea());
  await sink(p).waitFor({state:'attached'});
  const afterEdit=await state(p);
  await click('#plan-apply');
  assert.match(await p.locator('#plan-result').textContent(),/Kept/);
  const kept=await state(p);
  assert.equal(kept[1],afterEdit[1]+1);
  assert.ok(kept[0].some(o=>o.conceptPiece==='sink'&&o.color==='#b89567'));
  assert.deepEqual((await model()).finishes,edited.finishes);
  assert.deepEqual(kept[0].find(o=>o.openingType==='door'),opening);
  if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/area-kept-${touch?'ipad':'desktop'}.png`});
  await click('#plan-undo');
  assert.deepEqual(await state(p),afterEdit);
  assert.deepEqual((await model()).finishes,edited.finishes);
  assert.ok((await model()).camera.every((v,i)=>Math.abs(v-before.camera[i])<1e-6));
  console.log(`${touch?'iPad-size WebKit':'Desktop Chromium'}: applied an exterior finish and measured an upstairs 32-inch door while the real worker result was pending; Keep and Undo affected only the concept.`);
 }
 await concurrent(first,false);
 await concurrent(second,true);
 await second.locator('#plan-clear').tap();await paint(second,true);
 await second.locator('#plan-brush').selectOption('8');
 const pts=await map(second).evaluate(s=>[[36.9,-11.9],[37.3,-5.3]].map(([x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON()));
 await second.mouse.move(pts[0].x,pts[0].y);await second.mouse.down();await second.mouse.move(pts[1].x,pts[1].y,{steps:14});await second.mouse.up();
 await ask(second,'Reimagine this area as a dirty kitchen with a half bath under the stairs and a doorway');
 await second.locator('#plan-feedback').fill('The bath door should face the hall');
 await second.locator('#plan-revise').tap();
 const guidance=second.locator('#plan-description').filter({hasText:/door faces the hall|hall-facing door didn’t fit/});
 await guidance.waitFor();
 assert.equal(await map(second).locator('[data-plan-piece=door]').count(),1);
 console.log('Hall feedback:',await guidance.textContent());
 assert.deepEqual([...a.errors,...b.errors],[]);
 }finally{await desktop.close();await tablet?.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
