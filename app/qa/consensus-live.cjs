// Disposable address-to-Shop and existing editor checks. Only QA_STAGE_EDITOR substitutes the editor payload.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {studioLogin, studioRequest} = require('./outcome/studio-login.cjs');
const {chromium, webkit, devices} = require(process.env.QA_PLAYWRIGHT || 'playwright');
const staged = process.env.QA_STAGE_EDITOR;
const root = 'https://designease.org/';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
async function main() {
  const out = path.resolve(process.argv[2]);
  const images = [], receipts = [];
  for (const phone of [false, true]) {
    const device = phone ? 'phone' : 'desktop';
    const browser = phone ? await webkit.launch() : await chromium.launch({channel:'chromium'});
    try {
      const context = await browser.newContext({...phone ? devices['iPhone 13'] : {}, viewport:phone ? {width:390,height:844} : {width:1440,height:900}, reducedMotion:'reduce', serviceWorkers:'block'});
      await context.addInitScript(() => sessionStorage.setItem('designease-design-scratch','off'));
      await context.routeWebSocket('**/*', ws => ws.close());
      const denied = [];
      await context.route('**/*', async route => {
        const r = route.request(), url = new URL(r.url());
        if (staged && studioRequest(r) && r.method()==='POST' && r.postDataJSON().action==='editor') {
          try {
            const response=await route.fetch(); assert(response.ok());
            return await route.fulfill({response,json:{...await response.json(),html:await fs.readFile(staged,'utf8')}});
          } catch {
            denied.push('Staged editor substitution failed');
            return route.abort().catch(()=>{});
          }
        }
        if (studioRequest(r) || ['GET','HEAD'].includes(r.method()) ||
            (url.origin === 'https://api.designease.org' && url.pathname === '/house3d-api/scene' && ['POST','OPTIONS'].includes(r.method()))) return route.continue();
        denied.push(`${r.method()} ${url.pathname}`);
        return route.abort();
      });
      const p = await context.newPage(); p.setDefaultTimeout(15000);
      const l = s => p.locator(s), click = s => phone ? l(s).tap() : l(s).click();
      const text=s=>l(s).textContent();
      const show=async(s)=>{await l(s).waitFor();await l(s).scrollIntoViewIfNeeded();};
      const shot = async name => {
        await p.evaluate(async () => {await document.fonts.ready; await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));});
        const filename = path.join(out,`${device}-${name}.png`);
        await p.screenshot({path:filename,animations:'disabled'});
        images.push(filename);
        console.log(`${device}: ${name}`);
      };
      const navigation = await p.goto(root,{waitUntil:'domcontentloaded'});
      assert(navigation.ok());
      const entry = sha(await navigation.body());
      const editor = await studioLogin(p,{fresh:true});
      if(staged)assert.equal(editor,sha(await fs.readFile(staged)));
      assert(editor, 'No protected editor digest');
      if (receipts.length) assert.deepEqual([entry,editor],[receipts[0].entry,receipts[0].editor],'Live build changed between devices');
      const reopen=async()=>{
        const payload=p.waitForResponse(r=>studioRequest(r.request())&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor');
        payload.catch(()=>{});
        const shell=await p.reload({waitUntil:'domcontentloaded'});assert(shell.ok());
        const response=await payload;assert(response.ok());
        await l('#scene-address:visible,body[data-ready=true] #viewport canvas:visible').first().waitFor({timeout:35000});
        assert.deepEqual([sha(await shell.body()),sha((await response.json()).html)],[entry,editor],'Editor identity changed after reload');
      };
      await l('#scene-address').waitFor({state:'visible'});
      await shot('address');
      if(!process.env.QA_PLAN_ONLY){
      await l('#scene-address').fill('1208 Kinney Ave Austin TX');
      await click('#scene-form button[type=submit]');
      await Promise.race([l('#lot-preview[data-ready=true]').waitFor({timeout:120000}),p.waitForFunction(()=>/unavailable|couldn.t|too many|outside/i.test(document.querySelector('#scene-status')?.innerText||''),null,{timeout:120000}).then(async()=>{throw Error(await text('#scene-status'))})]);
      await shot('lot');
      await click('#lot-propose');await click('#lot-compare-link');await shot('compare');
      const options=l('#lot-choices thead button');assert((await options.count())>=3);
      await options.first()[phone?'tap':'click']();await click('#lot-return');await shot('concept');
      await click('#lot-refine-open');
      // The dock's ResizeObserver can recalculate the cues after the first layout.
      const cue=await p.waitForFunction(()=>{
        const label=document.querySelector('#lot-part-cues [data-part="Roof"]');
        if(!label)return;
        const r=label.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
        if(r.width&&document.elementFromPoint(x,y)?.matches('#lot-viewport canvas'))return [x,y];
      });
      const roof=await cue.jsonValue();
      await (phone?p.touchscreen.tap(...roof):p.mouse.click(...roof));assert.equal(await text('#lot-refine-target'),'Roof');
      const total=()=>text('#lot-project-total');const base=await total();assert.match(base,/\$[\d,]+/);
      await l('#lot-refine-text').fill('make it a flat roof');await click('#lot-refine-preview');
      assert.match(await text('#lot-refine-status'),/Preview: Flat roof.*Not applied/s);assert.equal(await total(),base);await shot('edit-preview');
      await click('#lot-refine-apply');assert.match(await text('#lot-refine-status'),/Applied: Flat roof/);const edited=await total();assert.notEqual(edited,base);
      await click('#lot-project summary');
      await p.waitForFunction(()=>{const bar=document.querySelector('#lot-budget-bar').getBoundingClientRect(),summary=document.querySelector('#lot-project summary').getBoundingClientRect(),reconcile=document.querySelector('#lot-house-reconcile').getBoundingClientRect();return summary.top>=bar.bottom-1&&reconcile.top>=bar.bottom&&reconcile.bottom<=innerHeight;});
      assert.match(await text('#lot-project-summary'),/construction and site costs/i);
      assert.match(await text('#lot-budget-excludes'),/Land not included/);
      const asProposed=(await text('#lot-project-table tr[data-line=house] td')).replace(/\u2060/g,'');
      assert((await text('#lot-house-reconcile')).includes(`as proposed: ${asProposed}`));
      assert.match(await text('#lot-house-reconcile'),/House only after applied edits/);
      await shot('estimate');
      await click('#lot-shop-open');await l('#lot-shop-heading').waitFor();
      assert.match(await text('#lot-shop-list'),/in low estimate.*in high estimate/s);await shot('shop');
      const pick=l('#lot-shop-list li').filter({hasText:'Lyon Valley'}).getByRole('button',{name:/^Preview/});
      await pick[phone?'tap':'click']();assert.match(await text('#lot-refine-status'),/Not applied yet/);assert.equal(await total(),edited);await shot('shop-preview');
      await click('#lot-refine-apply');assert.match(await text('#lot-refine-status'),/Added to estimate/);assert.notEqual(await total(),edited);
      await click('#lot-refine-undo');assert.equal(await total(),edited);await click('#lot-refine-undo');assert.equal(await total(),base);
      console.log(`${device}: address, concepts, scoped roof edit, budget, Shop and both undos passed`);
      await reopen();
      }
      await click('#scene-list a[href*="900-w-live-oak-st"]');
      await l('body[data-ready=true] #viewport canvas').waitFor({state:'visible',timeout:35000});
      await shot('orbit');
      await click('#fly');
      await shot('fly');
      await click('#orbit');
      await click('#plan-toggle');
      await l('#plan-map').waitFor({state:'visible'});
      await shot('plan');
      const xy=await l('#plan-map').evaluate(s=>{
        const label=[...s.querySelectorAll('.plan-label')].find(e=>e.textContent==='Powder');const x=+label.getAttribute('x'),y=+label.getAttribute('y');
        const q=new DOMPoint(x,y).matrixTransform(s.getScreenCTM());return [q.x,q.y];
      });
      await (phone?p.touchscreen.tap(...xy):p.mouse.click(...xy));
      assert.match(await text('#plan-selection'),/Touches .*Powder/);
      await shot('plan-selection');
      await click('#plan-close');
      await click('#tool-toggle');
      await shot('tools');
      if(!await l('#tool-directory [data-tab=bloom]').isVisible())await click('[aria-controls=group-bloom]');
      if(await l('[data-tab=bloom]:visible').count()){await click('[data-tab=bloom]:visible');await shot('bloom');}
      else throw Error('Bloom tool not reachable');
      assert.deepEqual(denied,[],'Unexpected attempted writes');
      // Read both identities again without another password submission.
      await reopen();
      receipts.push({device,engine:phone?'WebKit':'Chromium',version:browser.version(),entry,editor,viewport:p.viewportSize(),staged:Boolean(staged),denied});
    } finally { await browser.close(); }
  }
  await fs.writeFile(path.join(out,'capture.json'),JSON.stringify(receipts,null,2)+'\n');
  await fs.writeFile(path.join(out,'REVIEW-LIST.txt'),images.join('\n')+'\n');
  console.log(`Captured ${images.length} ${staged?'staged':'live'} screens`);
}
main().catch(e=>{console.error(String(e.message));process.exitCode=1;});
