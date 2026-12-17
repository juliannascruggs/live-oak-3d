const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const pw = require(process.env.QA_PLAYWRIGHT || 'playwright');
const {studioLogin, studioRequest} = require('./outcome/studio-login.cjs');
const url = process.argv[2] || 'https://designease.org/';
const devices = {short:[375,667], phone:[390,844], small:[320,568], ipad:[1180,820], desktop:[1440,900]};
const names = process.argv.slice(3);
const sha = b => createHash('sha256').update(b).digest('hex');

(async()=>{
 for(const name of names.length ? names : Object.keys(devices)){
  assert(devices[name], `Unknown device ${name}`);
  const [width,height] = devices[name], touch = name !== 'desktop';
  const browser = await (touch ? pw.webkit.launch() : pw.chromium.launch({channel:'chromium'}));
  try {
   const context = await browser.newContext({viewport:{width,height},hasTouch:touch,isMobile:touch,serviceWorkers:'block'});
   await context.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','off'));
   let forbidden = 0;
   await context.route('**/*', async route=>{
    const rq = route.request();
    if (studioRequest(rq)) {
     if(process.env.QA_STAGE_EDITOR && rq.method()==='POST' && rq.postDataJSON().action==='editor'){
      const response = await route.fetch();
      assert(response.ok());
      return route.fulfill({response,json:{...await response.json(),html:readFileSync(process.env.QA_STAGE_EDITOR,'utf8')}});
     }
     return route.continue();
    }
    if (rq.method()==='GET' && !rq.url().startsWith('https://api.designease.org/house3d-api/owner-ace')) return route.continue();
    forbidden++; return route.abort();
   });
   const page = await context.newPage();
   const press = s => touch ? page.locator(s).tap() : page.locator(s).click();
   const doc = await page.goto(url,{waitUntil:'domcontentloaded'});
   assert(doc.ok());
   const shell = sha(await doc.body()), editor = await studioLogin(page,{fresh:true});
   console.log(name,{shell,editor,staged:Boolean(process.env.QA_STAGE_EDITOR)});
   if(process.env.QA_EXPECT_EDITOR) assert.equal(editor||shell,process.env.QA_EXPECT_EDITOR);
   if(await page.locator('#scene-selector').isVisible()) await press('#scene-list a[href*="900-w-live-oak-st"]');
   await page.locator('body[data-ready=true] #viewport canvas').waitFor({state:'visible',timeout:35000});
   await press('#plan-toggle');
   const button = page.locator('#plan-send');
   const prove = async label=>{
    await button.waitFor({state:'visible'});
    const result = await button.evaluate(el=>{
     const r=el.getBoundingClientRect(), v=visualViewport;
     // Sample inside the rounded corners as well as at the center.
     const inset=5, {left,top,right,bottom,height}=r;
     const hits=[left+inset,(left+right)/2,right-inset].flatMap(x=>[top+inset,(top+bottom)/2,bottom-inset].map(y=>document.elementFromPoint(x,y)));
     const hit=hits.every(node=>el.contains(node));
     return {left,top,right,bottom,height, hit, blockedBy:[...new Set(hits.filter(node=>!el.contains(node)).map(node=>node?.id||node?.className||node?.tagName))], view:{left:v.offsetLeft,top:v.offsetTop,right:v.offsetLeft+v.width,bottom:v.offsetTop+v.height}};
    });
    if(process.env.QA_SHOTS) await page.screenshot({path:join(process.env.QA_SHOTS,`${name}-${label}.png`)});
    console.log(name,label,JSON.stringify(result));
    const {left,top,right,bottom,height,hit,view}=result;
    assert(height>=44 && left>=view.left-.5 && right<=view.right+.5 && top>=view.top-.5 && bottom<=view.bottom+.5 && hit,`${name} ${label}: Tell Ace is clipped or obscured`);
   };
   await prove('entry');
   const input = page.locator('#plan-request');
   await press('#plan-request');
   assert(await input.evaluate(el=>el===document.activeElement),'Plan input did not focus');
   await input.fill('Disposable draft — not submitted');
   await prove('focused');
   if (touch && width<=740) {
    const resize = async height => {
     await page.setViewportSize({width,height});
     // WebKit publishes the viewport resize on an animation frame.
     await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    };
    await resize(Math.round(height*.60));
    await prove('shortened-viewport');
    await resize(height);
    assert.equal(await input.inputValue(),'Disposable draft — not submitted');
    await prove('restored-viewport');
   }
   // Verify a real touch/click on the visible submit button with an empty required
   // field. Browser validation prevents submission; the route guard is a backstop.
   const map = page.locator('#plan-map');
   const size = await map.boundingBox();
   const point = {x:size.width/2,y:size.height/2};
   if(touch) await map.tap({position:point}); else await map.click({position:point});
   await prove('selected');
   await input.fill('');
   assert(await button.isEnabled(),'Tell Ace did not enable for a Plan selection');
   assert.equal(await button.evaluate(el=>el.form?.id),'plan-form');
   await button.evaluate(el=>el.addEventListener('click',()=>el.dataset.qaTap='yes',{once:true}));
   await press('#plan-send');
   assert.equal(await button.getAttribute('data-qa-tap'),'yes');
   assert.equal(forbidden,0,'An unexpected request was blocked');
   console.log('PASS',name,'Tell Ace is fully visible and tappable; no request submitted');
  } finally { await browser.close(); }
 }
})().catch(e=>{console.error(e.message);process.exitCode=1;});
