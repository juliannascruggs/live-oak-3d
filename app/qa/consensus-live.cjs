// Read-only evidence for the exact live protected editor. No fixture responses.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {studioLogin, studioRequest} = require('./outcome/studio-login.cjs');
const {chromium, webkit, devices} = require(process.env.QA_PLAYWRIGHT || 'playwright');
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
      await context.route('**/*', route => {
        const r = route.request(), url = new URL(r.url());
        if (studioRequest(r) || ['GET','HEAD'].includes(r.method()) ||
            (url.origin === 'https://api.designease.org' && url.pathname === '/house3d-api/scene' && ['POST','OPTIONS'].includes(r.method()))) return route.continue();
        denied.push(`${r.method()} ${url.pathname}`);
        return route.abort();
      });
      const p = await context.newPage(); p.setDefaultTimeout(15000);
      const l = s => p.locator(s), click = s => l(s).click();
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
      const editor = await studioLogin(p);
      assert(editor, 'No protected editor digest');
      if (receipts.length) assert.deepEqual([entry,editor],[receipts[0].entry,receipts[0].editor],'Live build changed between devices');
      await l('#scene-address').waitFor({state:'visible'});
      await shot('address');
      // Address lookup was unavailable on two live attempts. Review the existing
      // editor without creating a scene or exposing the owner's saved edits.
      await click('#scene-list a[href*="900-w-live-oak-st"]');
      await l('body[data-ready=true] #viewport canvas').waitFor({state:'visible',timeout:35000});
      await shot('orbit');
      await click('#fly');
      await shot('fly');
      await click('#orbit');
      await click('#plan-toggle');
      await l('#plan-map').waitFor({state:'visible'});
      await shot('plan');
      await l('#plan-map').click();
      await shot('plan-selection');
      await click('#plan-close');
      await click('#tool-toggle');
      await shot('tools');
      assert.deepEqual(denied,[],'Unexpected attempted writes');
      // Read both identities again without another password submission.
      const reload = await p.reload({waitUntil:'domcontentloaded'});
      assert(reload.ok());
      const after = [sha(await reload.body()), await studioLogin(p)];
      assert.deepEqual(after,[entry,editor],'Live build changed during capture');
      receipts.push({device,engine:phone?'WebKit':'Chromium',version:browser.version(),entry,editor,viewport:p.viewportSize(),denied});
    } finally { await browser.close(); }
  }
  await fs.writeFile(path.join(out,'capture.json'),JSON.stringify(receipts,null,2)+'\n');
  await fs.writeFile(path.join(out,'REVIEW-LIST.txt'),images.join('\n')+'\n');
  console.log(`Captured ${images.length} live screens`);
}
main().catch(e=>{console.error(String(e.message));process.exitCode=1;});
