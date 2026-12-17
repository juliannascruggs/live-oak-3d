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
async function main(){
 const desktop=await chromium.launch({channel:'chromium'});
 let tablet;
 try{
 const first=await desktop.newPage({viewport:{width:1440,height:900}});
 async function open(p){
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
  p.on('response',r=>{if(r.url()===endpoint&&r.request().method()==='POST'&&r.request().postDataJSON()?.action.startsWith('area-feedback-'))feedback.push(r.status());});
  const entry=await p.goto(url,{waitUntil:'domcontentloaded'}), entrySHA=sha(await entry.body());
  if(live){assert.equal(entrySHA,process.env.QA_ENTRY_SHA);assert.equal(await studioLogin(p,{fresh:true}),process.env.QA_SHA);}
  console.log('entry',entrySHA,'editor',process.env.QA_SHA||'local');
  const link=p.locator('#scene-list a').filter({hasText:'Live Oak'});if(await link.isVisible())await link.click();
  await p.locator('body[data-ready=true]').waitFor({timeout:45000});
  await p.locator('#plan-toggle').click();
  return {errors,feedback};
 }
 const a=await open(first);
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
 await first.close();
 tablet=await webkit.launch();
 const second=await tablet.newPage(devices['iPad Pro 11']);
 const b=await open(second);
 assert.equal(await second.evaluate(()=>Object.keys(localStorage).some(k=>k.includes('area-feedback'))),false);
 await paint(second,true);await ask(second);
 await map(second).locator('[data-plan-piece=shelf]').waitFor({state:'attached'});
 assert.equal(await sink(second).getAttribute('fill'),'#b89567');
 assert.ok(b.feedback.includes(200));
 console.log('Feedback changed visible cabinet finish and shelving in a fresh WebKit studio');
 assert.deepEqual([...a.errors,...b.errors],[]);
 }finally{await desktop.close();await tablet?.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
