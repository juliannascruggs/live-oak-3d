// QA_PLAYWRIGHT=... QA_THREE=... node --test app/qa/island-sculpt.browser.cjs
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const {createServer}=require('node:http');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const root=path.resolve(__dirname,'..'),three=process.env.QA_THREE||path.resolve(root,'../build/node_modules/three');
const sizes={desktop:{width:1440,height:900},ipad:{width:1024,height:1366},phone:{width:390,height:844}};
const CDN='https://cdn.jsdelivr.net/npm/three@0.169.0/';
const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.jpg':'image/jpeg','.png':'image/png','.glb':'model/gltf-binary'};
for(const size of Object.keys(sizes))test(`sculpt island: ${size}`,{timeout:150000},async()=>{
 const server=createServer(async(req,res)=>{try{const f=path.resolve(root,'.'+new URL(req.url,'http://localhost').pathname);if(!f.startsWith(root+path.sep)||!types[path.extname(f)])return res.writeHead(404).end();let body=await fs.readFile(f);if(process.env.QA_BREAK_SCULPT==='1'&&f.endsWith('index.html'))body=String(body).replace('data-tab="island-sculpt"','data-tab="missing-island"');res.writeHead(200,{'Content-Type':types[path.extname(f)]}).end(body);}catch{res.writeHead(404).end();}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const url=`http://127.0.0.1:${server.address().port}/index.html?qa`;
 const touch=size!=='desktop', phone=size==='phone';let browser;
 try{
  browser=phone?await webkit.launch():await chromium.launch({channel:'chromium',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const ctx=await browser.newContext({...phone?devices['iPhone 13']:{hasTouch:touch},viewport:sizes[size],acceptDownloads:true});
  await ctx.route('**/*',r=>r.request().url().startsWith(CDN)?r.fulfill({path:path.join(three,r.request().url().slice(CDN.length)),contentType:'text/javascript',headers:{'Access-Control-Allow-Origin':'*'}}):r.request().url().startsWith(url.split('/index')[0])?r.continue():r.abort());
  if(size==='desktop')await ctx.addInitScript(()=>{
   window.SpeechRecognition=class {start(){setTimeout(()=>{this.onresult?.({results:[[{transcript:'make it 10 feet long with waterfall ends'}]]});this.onend?.();},30);}abort(){this.onend?.();}};
  });
  const page=await ctx.newPage(), errors=[];page.setDefaultTimeout(18000);page.on('pageerror',e=>errors.push(e.message));
  const click=s=>touch?page.locator(s).tap():page.locator(s).click(), text=s=>page.locator(s).innerText(), design=()=>page.evaluate(()=>qaDesign().objects.filter(o=>o.sculpt)), canvas=page.locator('#viewport canvas');
  const shot=async id=>{if(!process.env.QA_SHOTS)return;await fs.mkdir(process.env.QA_SHOTS,{recursive:true});await page.screenshot({path:path.join(process.env.QA_SHOTS,`${size}-island-${id}.png`)});};
  await page.goto(url);await page.locator('body[data-ready=true]').waitFor();
  const cam=await page.evaluate(()=>qaCamera());
  async function tool(group, tab){
   await click('#tool-toggle');
   const selector=`[data-tools=${group}]`;
   if(await page.locator(selector).getAttribute('aria-expanded')==='false')await click(selector);
   await click(`nav [data-tab=${tab}]`);
  }
  await tool('design','cabinets');await click('#cabinets [data-tab=island-sculpt]');await click('#is-draw');assert.match(await text('#is-status'),/Trace one loop/);
  await shot('draw');
  if(!phone){
   const b=await canvas.boundingBox(),cx=b.x+b.width*.50,cy=b.y+Math.min(b.height*.48,innerViewport(size)*.26),a=b.width*.167,h=a*.40;
   const coords=Array.from({length:57},(_,i)=>{const t=i/56*Math.PI*2;return {x:Math.round(cx+a*Math.cos(t)),y:Math.round(cy+h*Math.sin(t))};});
   if(touch){const cdp=await ctx.newCDPSession(page),send=(type,p=[])=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:p});await send('touchStart',[coords[0]]);await send('touchMove',[coords[5]]);await send('touchStart',[{...coords[5],id:0},{x:coords[5].x+35,y:coords[5].y+35,id:1}]);await send('touchEnd');assert.match(await text('#is-status'),/canceled/);await send('touchStart',[coords[0]]);for(const p of coords.slice(1))await send('touchMove',[p]);await send('touchEnd');}
   else{await page.mouse.move(coords[0].x,coords[0].y);await page.mouse.down();for(const p of coords.slice(1))await page.mouse.move(p.x,p.y);await page.mouse.up();}
   assert.match(await text('#is-choice'),/1 \/ [234]/);await click('#is-next');assert.match(await text('#is-choice'),/2 \//);await click('#is-prev');await click('#is-next');await shot('options');
  }else{await click('#is-cancel');await click('#is-starter');await click('#is-center');}
  assert.deepEqual(await design(),[]);await click('#is-3d');assert.equal(await page.locator('#is-3d').getAttribute('aria-pressed'),'true');await click('#is-plan');await click('#is-3d');
  if(!touch){await click('#is-mic');await page.waitForFunction(()=>document.querySelector('#is-text').value.includes('10 feet'));}
  else await page.locator('#is-text').fill('make it 10 feet long with waterfall ends');
  await click('#is-words button[type=submit]');assert.equal(await page.locator('#is-text').inputValue(),'');assert.match(await text('#is-parts'),/120 ×/);
  await page.locator('#is-text').fill('rectangular island, 44 inches deep, 15 inch overhang');await click('#is-words button[type=submit]');assert.match(await text('#is-parts'),/[1-9] catalog boxes · 2 waterfall panels/);assert.match(await text('#is-checks'),/42 in target|overlaps a modeled obstacle/);assert.match(await text('#is-checks'),/confirm|fabricator/i);
  await shot('built');
  if(!touch){const pending=page.waitForEvent('download');await click('#is-export');const dl=await pending;const report=JSON.parse(await fs.readFile(await dl.path(),'utf8'));assert.equal(report.spec.w,3048);assert.equal(report.waterfallPanels.length,2);}
  await click('#is-apply');assert.equal((await design())[0].w,120);
  const after=await page.evaluate(()=>qaCamera());assert.equal(after[6],cam[6]);assert.ok(after.slice(0,6).every((v,i)=>Math.abs(v-cam[i])<1e-8),'Camera moved');
  const id=(await design())[0].id;
  const slabWidth=()=>page.evaluate(id=>{const obj=qaScene.getObjectByName('Design objects').children.find(o=>o.userData.objectId===id),slab=obj.getObjectByName('Island slab');slab.geometry.computeBoundingBox();const b=slab.geometry.boundingBox;return (b.max.x-b.min.x)*12;},id);
  assert.ok(Math.abs(await slabWidth()-120)<.001);
  await click('#is-edit');await page.locator('#is-text').fill('longer by a foot');await click('#is-words button[type=submit]');await click('#is-apply');assert.ok(Math.abs(await slabWidth()-132)<.001);
  await tool('project','history-panel');await click('#history-list button:text-is("Added sculpted island")');assert.ok(Math.abs(await slabWidth()-120)<.001);
  await click('#history-list button:text-is("Updated sculpted island")');assert.ok(Math.abs(await slabWidth()-132)<.001);
  await page.reload();await page.locator('body[data-ready=true]').waitFor();await page.waitForFunction(()=>qaDesign().objects.some(o=>o.sculpt));assert.ok(Math.abs(await slabWidth()-132)<.001);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert.deepEqual(errors,[]);
 }finally{await browser?.close();server.closeAllConnections();await new Promise(r=>server.close(r));}
});
function innerViewport(s){return sizes[s].height;}
