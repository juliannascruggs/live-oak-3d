const assert = require('node:assert/strict');
const {chromium,webkit}=require('playwright');
const {mkdirSync}=require('node:fs');
const url=process.argv[2], out=process.argv[3], localFile=process.env.QA_LOCAL_HTML;
const groups={design:['materials','floor-studio','cabinets','add','objects'],outside:['yard','deck'],bloom:['bloom'],budget:['estimate','shop'],project:['files','history-panel','measure-panel']};
const sizes=[['ipad',1180,820,webkit],['phone',390,844,webkit],['desktop',1440,900,webkit]].filter(([name])=>!process.env.QA_DEVICE||process.env.QA_DEVICE===name);
(async()=>{mkdirSync(out,{recursive:true});const failures=[];for(const [name,width,height,engine] of sizes){
 const browser=await engine.launch(engine===chromium?{args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']}:{});
 try{const c=await browser.newContext({viewport:{width,height},hasTouch:name!=='desktop',acceptDownloads:true});const page=await c.newPage();page.setDefaultTimeout(12000);
 const errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('dialog',async d=>{errors.push(`${d.type()} dialog: ${d.message()}`);await d.dismiss();});
 let busy=false, posts=0;
 await page.route('https://api.designease.org/**',async r=>{if(r.request().method()!=='GET')posts++;await r.fulfill({status:503,json:{status:busy?'busy':'offline'}});});
 const pw=async()=>assert.equal(await page.locator('input[type=password],#password,#render-auth,#render-password').count(),0,'password UI in DOM');
 const ready=async()=>{await page.locator('[data-ready=true]').first().waitFor({timeout:120000});await pw();};
 if(localFile)await page.route(url,r=>r.fulfill({path:localFile,contentType:'text/html'}),{times:1});
 await page.goto(url,{waitUntil:'domcontentloaded',timeout:120000});await pw();
 const sceneLink=page.locator('#scene-list a:visible').first();
 await page.locator('body[data-ready=true],#scene-list a:visible').first().waitFor({timeout:90000});
 if(await sceneLink.isVisible())await sceneLink.click();await ready();await page.screenshot({path:`${out}/${name}-default.png`,timeout:60000});
 const visible=await page.locator('nav[aria-label="Design tools"] button:visible').count();console.log(`${name}: ${visible} top-level tool controls`);
 assert.ok(visible<=6,'the 13-button row is still showing');
 const hit=async sel=>{const loc=page.locator(sel);await loc.scrollIntoViewIfNeeded();const b=await loc.boundingBox();assert.ok(b?.height>=44&&b.width>=44,`small touch target ${sel}`);await loc.click();await pw();};
 const open=async key=>{if(await page.locator('#tool-toggle').getAttribute('aria-expanded')!=='true')await hit('#tool-toggle');const group=page.locator(`[data-tools=${key}]`);if(await group.getAttribute('aria-expanded')!=='true')await hit(`[data-tools=${key}]`);};
 for(const [group,items] of Object.entries(groups))for(const id of items){await open(group);if(id==='materials'||id==='estimate')await page.screenshot({path:`${out}/${name}-${group}.png`});await hit(id==='measure-panel'?'#measure':`[data-tab=${id}]`);await page.locator('#'+id).waitFor();await hit('#tool-close');}
 await hit('[data-tab=ace]');await page.locator('#ace').waitFor();await hit('#tool-close');
 await open('project');await hit('[data-tab=files]');
 for(const id of ['save','load','json','import','glb','open-baked','unreal'])await hit('#'+id);
 await page.locator('#files summary').click();await page.locator('#view-bookmark-name').fill('QA only');await page.locator('#view-bookmark-form button').click();await pw();
 for(const state of ['offline','busy']){busy=state==='busy';await hit('#render-unreal');await page.waitForFunction(s=>document.querySelector('#render-status').textContent.includes(s),state);}
 assert.equal(await page.locator('#render-baked:visible').count(),0,'public bake action should stay disabled');assert.equal(posts,0,'no render submitted');
 await hit('#tool-close');await hit('#scenes');await page.locator('#scene-selector').waitFor();await pw();const link=page.locator('#scene-list a').first();if(await link.count())await link.click();else await hit('#scenes');await ready();
 assert.deepEqual(errors,[]);console.log(`${name}: all 13 original tools, Files, Scenes, offline/busy and no prompts PASS`);
 }catch(e){failures.push(`${name}: ${e.message}`);}finally{await browser.close();}
 }if(failures.length)throw Error(failures.join('\n'));})().catch(e=>{console.error(e);process.exitCode=1;});
