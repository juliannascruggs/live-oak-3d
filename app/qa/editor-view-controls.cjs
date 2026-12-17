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
 await context.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','off'));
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
 await check('flight',async()=>{
  const pos=async()=> (await state()).camera;
  const hold=async key=>{await page.keyboard.down(key);await page.waitForTimeout(500);await page.keyboard.up(key);};
  const drag=async(x,y,dx,dy)=>{await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+dx,y+dy,{steps:6});await page.mouse.up();};
  await press('#walk');const entry=await pos();assert.equal((await state()).eyeHeight,5.5);await press('#orbit');
  await press('#fly');assert(distance(entry,await pos())<.1,`Fly-through did not start at the front entry: ${await pos()} vs ${entry}`);
  assert.equal(await page.locator('#fly').textContent(),'Fly-through');assert.match(await page.locator('#view-hint').textContent(),/Fly-through/);
  await shot('flight-entry');
  if(touch){await press('#fly-up');await press('#fly-up');}else await hold('e');
  const raised=await pos();assert(raised[1]-entry[1]>3.9 && Math.hypot(raised[0]-entry[0],raised[2]-entry[2])<.01,`Rise: ${raised} vs ${entry}`);
  if(touch){const l=await box('#walk-look');await drag(l.x+l.width/2,l.y+l.height/2,0,-85);}else{const b=await box('#viewport canvas');await drag(b.x+b.width*.52,b.y+b.height*.5,0,-85);}
  if(touch){const p=await box('#joystick');await page.mouse.move(p.x+p.width/2,p.y+4);await page.mouse.down();await page.waitForTimeout(900);await page.mouse.up();}else await hold('w');
  const flown=await pos();assert(flown[1]-raised[1]>1.3 && distance(flown,raised)>3,`Forward must fly upwards when looking up: ${flown} vs ${raised}`);
  await shot('flight-raised');
  await press('#plan-toggle');await press('#plan-close');assert(distance(flown,await pos())<.01,'Plan changed the Fly-through pose');
  if(touch)await press('#fly-down');else {await page.locator('#viewport canvas').focus();await hold('q');}
  assert((await pos())[1]<flown[1]-1.9,'Sink failed');
  await press('#reset');assert(distance(entry,await pos())<.1,'Reset did not return to entry');
  console.log('flight proof ft', {entry, raised, flown});
 });
 await check('camera',async()=>{assert.equal(await page.locator('#fly').textContent(),'Fly-through');assert.equal(await page.locator('#realistic').count(),0);assert.equal((await state()).realistic,true);await press('#fly');const a=(await state()).camera;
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
