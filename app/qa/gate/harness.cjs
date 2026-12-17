const assert = require('node:assert/strict');
const {createServer} = require('node:http');
const {readFile, realpath, mkdir} = require('node:fs/promises');
const path = require('node:path');
const {homedir} = require('node:os');
const {chromium, webkit, devices} = require(process.env.QA_PLAYWRIGHT || 'playwright');
const app = path.resolve(__dirname, '../..');
const three = process.env.QA_THREE || path.resolve(app, '../build/node_modules/three');
const cdn = 'https://cdn.jsdelivr.net/npm/three@0.169.0/';
const mime = {'.html':'text/html','.js':'text/javascript','.json':'application/json','.css':'text/css','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp','.glb':'model/gltf-binary'};
const devicesUnderTest = {
  desktop:{viewport:{width:1440,height:900}},
  ipad:{...devices['iPad (gen 7) landscape'],viewport:{width:1180,height:820}},
  phone:{...devices['iPhone 13'],viewport:{width:390,height:844}},
};
const badText = /\{"detail"|Method Not Allowed|Internal Server Error|Traceback|\b(?:NameError|TypeError|AttributeError|KeyError):|jinja2\.exceptions|sqlite3\.|502 Bad Gateway|\bNot Found\b|Cannot GET|Application error/i;

const softwareGL = ['--use-angle=swiftshader','--enable-unsafe-swiftshader'];

async function withStudio(device, work, {pixelBaseline=false}={}) {
  const server = createServer(async (req, res) => {
    try {
      const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
      const file = await realpath(path.join(app, pathname==='/' ? 'index.html' : pathname));
      if (!['GET','HEAD'].includes(req.method) || !file.startsWith(app+path.sep) || !mime[path.extname(file)] || file.startsWith(path.join(app,'qa')+path.sep)) {
        res.writeHead(403).end(); return;
      }
      let body = await readFile(file);
      // Serve a disposable broken copy of just this module; never edit the checkout.
      if (process.env.QA_BREAK_BLOOM === '1' && file === path.join(app,'bloom-ui.js')) {
        const anchor = "$('bl-go').onclick = () => {";
        const text = body.toString();
        assert.equal(text.split(anchor).length,2,'Bloom mutation anchor drifted');
        body = text.replace(anchor,anchor+' return;');
      }
      if (process.env.QA_HIDE_BUDGET === '1' && file === path.join(app,'index.html')) {
        const anchor = 'id="running-budget"';
        const text = body.toString();
        assert.equal(text.split(anchor).length,2,'Budget mutation anchor drifted');
        body = text.replace(anchor,anchor+' hidden');
      }
      res.writeHead(200,{'Content-Type':mime[path.extname(file)]}).end(req.method==='HEAD' ? undefined : body);
    } catch { res.writeHead(404).end(); }
  });
  await new Promise((resolve,reject) => server.once('error',reject).listen(0,'127.0.0.1',resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const url = (params='') => `${origin}/index.html${params}`;
  const touch = device !== 'desktop';
  let browser, page;
  const problems = [], blocked = [], simulated = [];
  const shots = process.env.QA_SHOTS;
  async function shot(name, locator) {
    // Optional evidence should not compete with browser interaction. The
    // exterior comparison passes a locator and always needs its pixel buffer.
    if (!shots && !locator) return;
    // Point + talk changes the canvas size as its dock expands/collapses.
    if (name.startsWith('point-')||name.startsWith('shop-')) await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))));
    const bytes = await (locator ?? page).screenshot({animations:'disabled',timeout:15000});
    if (shots) {
      await mkdir(shots,{recursive:true});
      await require('node:fs/promises').writeFile(path.join(shots, `${device}-${name}.png`),bytes);
    }
    return bytes;
  }
  try {
    // Apple Silicon Chromium can use native Metal headless. Keep SwiftShader
    // for other hosts and the byte-exact exterior reference captured with it.
    const nativeDesktop = process.platform==='darwin' && process.arch==='arm64' && !pixelBaseline;
    browser = touch ? await webkit.launch() : await chromium.launch({channel:'chromium',args:nativeDesktop?[]:softwareGL});
    const ctx = await browser.newContext({...devicesUnderTest[device],serviceWorkers:'block',acceptDownloads:true});
    await ctx.routeWebSocket('**/*', ws => { blocked.push('WebSocket'); ws.close(); });
    await ctx.route('**/*', async r => {
      const req = r.request(), u = new URL(req.url());
      const safeRead = ['GET','HEAD'].includes(req.method());
      if (req.url().startsWith(cdn) && safeRead && /^[-/\w.]+\.js$/.test(req.url().slice(cdn.length)) && !u.pathname.includes('..')) {
        return r.fulfill({path:path.join(three,req.url().slice(cdn.length)),contentType:'text/javascript',headers:{'Access-Control-Allow-Origin':'*'}});
      }
      if(u.origin==='https://api.designease.org' && u.pathname==='/house3d-api/requests' && req.method()==='POST'){
        assert.equal(req.postDataJSON().selected,'Kitchen island');
        simulated.push('Ace receipt fixture');
        return r.fulfill({status:200,json:{receipt:1},headers:{'Access-Control-Allow-Origin':'*'}});
      }
      if (u.hostname==='api.designease.org' && u.pathname==='/house3d-api/scene' && req.method()==='POST') {
        simulated.push('scene service offline');
        return r.fulfill({status:503,json:{state:'failed',message:'Lot data is temporarily unavailable. Try again in a minute.'},headers:{'Access-Control-Allow-Origin':'*'}});
      }
      if (safeRead && u.hostname==='data.austintexas.gov') return r.fulfill({json:[],headers:{'Access-Control-Allow-Origin':'*'}});
      if (u.origin===origin && safeRead && !u.pathname.startsWith('/api/')) return r.continue();
      // Same-origin, inert error response; this does not prove the live service.
      if (u.origin===origin && u.pathname==='/api/scene' && req.method()==='POST') {
        simulated.push('scene service offline');
        return r.fulfill({status:503,json:{error:'Scene service unavailable. Existing saved scenes are still listed.'}});
      }
      if (safeRead && (req.resourceType()==='image' || (u.hostname==='127.0.0.1' && u.origin!==origin))) {
        simulated.push(req.resourceType()==='image' ? 'external product images offline' : 'other loopback service offline');
        return r.abort();
      }
      blocked.push(`${req.method()} ${u.origin===origin ? 'local API' : u.hostname}`);
      return r.abort();
    });
    page = await ctx.newPage();
    page.setDefaultTimeout(15000);
    page.setDefaultNavigationTimeout(25000);
    page.on('pageerror',e=>problems.push(`page: ${e.message}`));
    page.on('console',m=>{
      if(m.type()==='error' && !/Failed to load resource|Load failed|net::ERR_FAILED/.test(m.text())) problems.push(`console: ${m.text()}`);
    });
    page.on('response',r=>{
      if(r.status()>=400 && r.url().startsWith(origin) && new URL(r.url()).pathname!=='/api/scene') problems.push(`HTTP ${r.status()} ${new URL(r.url()).pathname}`);
    });
    const click = sel => touch ? page.locator(sel).tap() : page.locator(sel).click();
    const press = async sel => {
      const loc=page.locator(sel), option=await loc.count()===1 && await loc.evaluate(e=>e.closest('.tool-items')?.id);
      if(option && !await loc.isVisible()){
        if(!await page.locator('#tool-directory').isVisible())await click('#tool-toggle');
        if(!await page.locator('#'+option).isVisible())await click(`[aria-controls="${option}"]`);
      }
      await click(sel);
      if(touch&&sel==='#pt-add')await page.locator('#viewport canvas').scrollIntoViewIfNeeded();
    };
    const point = ([x,y]) => touch ? page.touchscreen.tap(x,y) : page.mouse.click(x,y);
    const shown = async sel => page.locator(sel).waitFor({state:'visible'});
    const checkText = async () => assert(!badText.test(await page.locator('body').innerText()),'Raw error in rendered page');
    const ready = async () => { await shown('body[data-ready=true] #viewport canvas'); await checkText(); };
    await work({page, url, press, point, shown, ready, checkText, shot, simulated, touch});
  } catch(e) {
    if(page && shots) await shot('failure-'+process.pid).catch(()=>{});
    throw e;
  } finally {
    try { await browser?.close(); } finally { server.closeAllConnections(); await new Promise(resolve=>server.close(resolve)); }
    console.log(`${device}: blocked requests=${JSON.stringify([...new Set(blocked)])}; simulated=${JSON.stringify([...new Set(simulated)])}; unexpected errors=${JSON.stringify(problems)}`);
  }
  assert.deepEqual(problems,[],'Unexpected application/asset errors');
  assert.deepEqual(blocked.filter(s=>!/^GET (fonts.googleapis.com|fonts.gstatic.com|data.austintexas.gov)$/.test(s)),[],'Unexpected outbound request (blocked)');
}

const uxAuditPath = path.join(homedir(),'.hermes/skills/creative/ux-design-mastery/scripts/ux_audit.py');
module.exports = {withStudio,uxAuditPath};
