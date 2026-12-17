const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {join}=require('node:path');
const pw=require(process.env.QA_PLAYWRIGHT||'playwright');
const {studioLogin,studioRequest}=require('./outcome/studio-login.cjs');
const url=process.argv[2], device=process.argv[3]||'desktop', only=process.argv[4];
const touch=device!=='desktop', viewport=device==='phone'?{width:390,height:844}:touch?{width:1180,height:820}:{width:1440,height:900};
const digest=b=>createHash('sha256').update(b).digest('hex');
const distance=(a,b)=>Math.hypot(...a.map((n,i)=>n-b[i]));
(async()=>{
 const browser=await (touch?pw.webkit:pw.chromium).launch(touch?{}:{channel:'chromium'});
 let failures=0;
 try{
 const context=await browser.newContext({viewport,hasTouch:touch,isMobile:touch,serviceWorkers:'block'});
 await context.route('**/*',r=>r.request().method()==='GET'||studioRequest(r.request())?r.continue():r.abort());
 const page=await context.newPage();page.setDefaultTimeout(7000);
 const press=s=>touch?page.locator(s).tap():page.locator(s).click();
 const boot=async()=>{const response=await page.goto(url,{waitUntil:'domcontentloaded'});assert(response.ok());const shell=digest(await response.body()), editor=await studioLogin(page); console.log(device,{shell,editor});
 if(process.env.QA_EXPECT_EDITOR)assert.equal(editor||shell,process.env.QA_EXPECT_EDITOR);
 if(await page.locator('#scene-selector').isVisible())await press('#scene-list a[href*="900-w-live-oak-st"]');
 await page.waitForFunction(()=>!!window.designView&&document.body.dataset.ready==='true',null,{timeout:35000});};
 const check=async(name,fn)=>{if(only&&only!==name)return;try{await boot();await fn();console.log('PASS',device,name);}catch(e){failures++;console.error('FAIL',device,name,e.message);}};
 const box=async s=>{const b=await page.locator(s).boundingBox();assert(b,`${s} not visible`);return b;};
 const state=()=>page.evaluate(()=>designView());
 const shot=async name=>{if(process.env.QA_SHOTS)await page.screenshot({path:join(process.env.QA_SHOTS,`${device}-${name}.png`)});};
 await check('scene',async()=>{const a=await box('#scenes'), b=await box('header h1');assert(a.x+a.width<=b.x&&b.x-a.x-a.width<=18,'Scenes must be directly left of current scene name');assert(a.height>=44);await shot('scene');await press('#scenes');await page.locator('#scene-list a[href*="900-w-live-oak-st"]').waitFor({state:'visible'});});
 await check('plan',async()=>{const a=await box('#view-switch'), b=await box('#viewport');assert(a.y+a.height<=b.y&&b.y-a.y-a.height<=6,'Switch must be directly above model');const eye=(await state()).camera;await press('#plan-toggle');assert(await page.locator('#plan-map').isVisible());assert(!(await page.locator('#selection-guide').isVisible()));assert(!(await page.locator('#view-controls').isVisible()));await shot('plan');await press('#plan-close');assert(!(await page.locator('#plan-map').isVisible()));assert.equal(await page.locator('#plan-close').getAttribute('aria-pressed'),'true');assert(distance(eye,(await state()).camera)<.1);});
 await check('camera',async()=>{assert.equal(await page.locator('#fly').textContent(),'Fly through');assert.equal(await page.locator('#realistic').count(),0);assert.equal((await state()).realistic,true);await press('#fly');const a=(await state()).camera;
 if(touch){const p=await box('#joystick'), h=await box('#fly-height'), l=await box('#walk-look');assert(p.x+p.width<=h.x&&h.x+h.width<=l.x,'Fly height buttons must not cover either movement pad');await page.mouse.move(p.x+p.width/2,p.y+4);await page.mouse.down();await page.waitForTimeout(900);await page.mouse.up();const y=(await state()).camera[1];await press('#fly-up');assert((await state()).camera[1]>y+1.9);await press('#fly-down');}else {await page.keyboard.down('w');await page.waitForTimeout(900);await page.keyboard.up('w');}
 const d=distance(a,(await state()).camera);assert(d>=3,`Fly displacement ${d}`);console.log('fly feet',d.toFixed(2));await shot('fly');await press('#orbit');await press('#plan-toggle');
 const floor=page.locator('#plan-map .plan-room:not(.plan-room-open)');const targets=await floor.evaluateAll(els=>els.map(el=>{const b=el.getBBox(),m=el.getScreenCTM(),p=new DOMPoint(b.x+b.width/2,b.y+b.height/2),s=p.matrixTransform(m);return {x:s.x,y:s.y,wx:p.x,wz:p.y,area:b.width*b.height};}).sort((a,b)=>b.area-a.area));
 const p=await box('#walk');let landed;
 for(const q of targets.slice(0,12)){
  await page.mouse.move(p.x+p.width/2,p.y+p.height/2);await page.mouse.down();await page.mouse.move(q.x,q.y,{steps:5});await page.mouse.up();
  const s=await state();if(s.eyeHeight!==null){assert(Math.hypot(s.camera[0]-q.wx,s.camera[2]-q.wz)<.16,`Walk landed at wrong coordinates: ${JSON.stringify({s:s.camera,q})}`);assert(Math.abs(s.eyeHeight-5.5)<.1);landed=s.camera;break;}
 }
 assert(landed,'Could not drop person onto usable floor');console.log('walk eye',landed.map(n=>n.toFixed(2)).join(', '));assert(!(await page.locator('#plan-map').isVisible()));assert.equal((await state()).realistic,true);await shot('walk');await press('#orbit');assert.equal((await state()).eyeHeight,null);assert.equal(await page.locator('#orbit').getAttribute('aria-pressed'),'true');});
 }finally{await browser.close();}process.exitCode=failures?1:0;
})().catch(e=>{console.error(e.message);process.exitCode=1;});
