const assert=require('node:assert/strict');
const fs=require('node:fs');
const http=require('node:http');
const {chromium,webkit,devices}=require('playwright');
const path=require('node:path');
(async()=>{
 const live=process.argv.includes('--live'), mobile=process.argv.includes('--webkit');
 const out=process.env.OUT||path.resolve('build');
 const server=http.createServer((req,res)=>{
   if(new URL(req.url,'http://localhost').pathname!=='/'){res.writeHead(404).end();return;}
   res.setHeader('Content-Type','text/html; charset=utf-8');res.end(fs.readFileSync('build/public-site/index.html'));
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const browser=await (mobile?webkit.launch():chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader',...(process.env.RESOLVER?['--host-resolver-rules='+process.env.RESOLVER]:[])]}));
 try{
 const context=await browser.newContext({viewport:mobile?{width:390,height:844}:{width:1180,height:820},acceptDownloads:true});
 const page=await context.newPage(), errors=[], transport=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('request',r=>{if(r.url().includes('/house3d-api/'))transport.push([r.method(),!!r.headers()['authorization'],!!r.headers()['cookie']]);});
 if(!live)await page.route('**/house3d-api/**',async route=>{
   const r=route.request();
   try{const response=await context.request.fetch('http://127.0.0.1:3343'+new URL(r.url()).pathname,{method:r.method(),headers:{Origin:'https://designease.org',...(r.headers()['content-type']?{'Content-Type':r.headers()['content-type']}:{})},data:r.postDataBuffer()??undefined});
    await route.fulfill({response,headers:{...response.headers(),'access-control-allow-origin':'*'}});
   }catch(e){console.error(e);await route.abort();}
 });
 const base=live?'https://designease.org/':`http://127.0.0.1:${server.address().port}/`;
 await page.goto(base,{timeout:240000});
 assert.equal(await page.locator('#password,#login,input[type=password]').count(),0);
 const links=page.locator('#scene-list a');
 await links.first().waitFor({timeout:90000});
 assert.equal(await links.count(),1); assert.match(await links.first().innerText(),/Live Oak/);
 await links.first().click();
 await page.locator('[data-ready=true]').waitFor({timeout:90000});
 assert.equal(await page.locator('#render-auth,input[type=password]').count(),0);
 await page.locator('#viewport').screenshot({path:path.join(out,`designease-${live?'live':'local'}${mobile?'-phone':''}.png`)});
 for(const tab of ['cabinet-studio','bloom-panel','floor-studio']){
   const button=page.locator(`[data-tab=${tab}]`);
   if(await button.count() && await button.first().isVisible()){await button.first().click();assert(!/could not load/i.test(await page.locator('#'+tab).innerText()));}
 }
 if(!process.argv.includes('--open-only')){
   await page.locator('[data-tab=files]').click();
   await page.locator('#render-unreal').click();
   await page.waitForFunction(()=>/ready|could not|busy|too large|taking too long/i.test(document.querySelector('#render-status').textContent),{},{timeout:290000});
   assert.equal(await page.locator('#render-status').innerText(),'Unreal render ready.');
   assert(await page.locator('#render-image').evaluate(im=>im.complete&&im.naturalWidth>=400&&im.naturalHeight>=400));
   const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#render-download').click()]);
   await download.saveAs(path.join(out,`designease-${live?'live':'local'}-render.jpg`));
   assert(transport.some(([m])=>m==='POST')); assert(transport.every(([,a,c])=>!a&&!c));
 }
 assert.deepEqual(errors,[]);
 console.log('PASS cold '+(live?'public HTTPS':'standalone loopback')+' '+(mobile?'WebKit phone':'Chromium iPad size')+(process.argv.includes('--open-only')?' opened':' opened and downloaded Unreal still with no credentials'));
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1)});
