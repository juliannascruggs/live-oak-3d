/* On a Mac with Playwright: NODE_PATH=/path/to/node_modules node app/qa/mobile_navigation.cjs URL
 * On a booted iOS Simulator with local Appium/XCUITest running:
 *   IOS_UDID=<uuid> node app/qa/mobile_navigation.cjs URL
 * Serve app/ locally and pass /index.html?qa; no production data is written.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {setTimeout: sleep} = require('node:timers/promises');
const base = process.argv[2];
const path = require('node:path');
assert(base && ['127.0.0.1','localhost'].includes(new URL(base).hostname) && new URL(base).searchParams.has('qa'), 'Pass a disposable loopback editor URL with ?qa');
const udid = process.env.IOS_UDID;

async function native() {
  const endpoint = process.env.APPIUM_URL || 'http://127.0.0.1:4723';
  let session = '';
  const wd = async (path, body, method = body === undefined ? 'GET' : 'POST') => {
    const response = await fetch(endpoint + session + path, {method, headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)});
    const {value} = await response.json();
    if (!response.ok) throw Error(value?.message ?? response.statusText);
    return value;
  };
  const result = await wd('/session', {capabilities:{alwaysMatch:{platformName:'iOS', browserName:'Safari', 'appium:automationName':'XCUITest', 'appium:udid':udid, 'appium:derivedDataPath':`${process.env.HOME}/.hermes/cache/scratch/live-oak-ios/wda`, 'appium:reduceMotion':true}}});
  session = `/session/${result.sessionId}`;
  const evaluate = (script, ...args) => wd('/execute/sync', {script:`return (${script})(...arguments)`,args});
  let offset;
  const gesture = async (...paths) => {
    // WDA's viewport origin is the native screen, including Safari's toolbar.
    if (!offset) offset=await wd('/execute/sync',{script:'mobile: calibrateWebToRealCoordinatesTranslation',args:[]});
    const coord = ([x,y]) => ({x:Math.round(x*(offset.pixelRatioX??1)+offset.offsetX), y:Math.round(y*(offset.pixelRatioY??1)+offset.offsetY)});
    try {
      await wd('/actions', {actions: paths.map(([a,b,ms], i) => ({type:'pointer',id:`finger${i}`,parameters:{pointerType:'touch'},actions:[
        {type:'pointerMove',duration:0,...coord(a),origin:'viewport'},
        {type:'pointerDown',button:0},
        ...(b?[{type:'pointerMove',duration:ms,...coord(b),origin:'viewport'}]:[{type:'pause',duration:ms}]),
        {type:'pointerUp',button:0},
      ]}))});
    } finally { await wd('/actions',undefined,'DELETE'); }
  };
  return {evaluate, gesture, tap: p => gesture([p,null,45]), goto: url => wd('/url',{url}), screenshot: async path => fs.writeFileSync(path,Buffer.from(await wd('/screenshot'),'base64')), close: () => wd('',undefined,'DELETE')};
}

async function webkit(browser, device) {
  const context = await browser.newContext(device);
  const three = process.env.QA_THREE;
  if (three) await context.route('https://cdn.jsdelivr.net/npm/three@0.169.0/**', route => route.fulfill({
    path: path.join(three, route.request().url().split('@0.169.0/')[1]), contentType:'text/javascript',
  }));
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  return {evaluate:(fn,...args)=>page.evaluate(`(${fn})(...${JSON.stringify(args)})`), tap: ([x,y])=>page.touchscreen.tap(x,y), goto:url=>page.goto(url), screenshot:path=>page.screenshot({path,timeout:20000}), close:async()=>{await context.close();assert.deepEqual(errors,[]);}};
}

async function journey(driver, name) {
  const {evaluate:e, tap, gesture} = driver;
  const until = async (fn, message, ...args) => {
    const deadline = Date.now()+20000;
    do { const result = await e(fn,...args); if (result) return result; await sleep(180); } while(Date.now()<deadline);
    throw Error(message);
  };
  const hit = selector => e(s => {
    const el=document.querySelector(s), r=el.getBoundingClientRect();
    const x=r.x+r.width/2,y=r.y+r.height/2;
    const actual=document.elementFromPoint(x,y);
    return {p:[x,y], target:actual?.id||actual?.tagName, ok:el.contains(actual)};
  },selector);
  const at = async selector => {
    let result;
    for(let i=0;i<12;i++) {
      result=await hit(selector);
      if(result.ok)return result.p;
      await sleep(100);
    }
    throw Error(`${selector} tap intercepted by ${result.target}`);
  };
  const scroll = selector => e(s=>document.querySelector(s).scrollIntoView({block:'nearest'}),selector);
  const press = async (selector, intoView=false) => {
    if (intoView) await scroll(selector);
    await tap(await at(selector));
  };
  const checkpoint = text => console.log(`${name}: ${text}`);
  const record = async file => {
    if (process.env.QA_SHOTS) await driver.screenshot(`${process.env.QA_SHOTS}/${file}.png`);
  };
  const dist = (a,b) => Math.hypot(...a.map((x,i)=>x-b[i]));
  // Appium may reuse Safari storage between runs. Clear only this disposable
  // loopback test origin before the journey (never accept a hosted editor URL).
  await driver.goto(base);
  if (udid && await e(()=>localStorage.length>0)) {
    await e(()=>localStorage.clear());
    await driver.goto(base);
  }
  await until(()=>document.querySelector('[data-ready=true]') && typeof qaWalkPose==='function','Editor never started');
  await e(()=>{window.qaMobileEvents=[];for(const type of ['pointerdown','pointerup','pointercancel'])document.addEventListener(type,v=>qaMobileEvents.push([v.pointerType,v.isTrusted,v.type,v.target.id||v.target.tagName,v.clientX,v.clientY,v.timeStamp]),true);});
  checkpoint(await e(()=>`${innerWidth}×${innerHeight}; ${navigator.maxTouchPoints} touch points; ${navigator.userAgent}`));

  // A double tap selects a real wall and opens Wall Finishes. While it is open,
  // the visible floor buttons and the Walk controls must still receive input.
  await e(()=>qaEditView([14,5.5,-6],[30,5,-6]));
  if (!gesture) {
    const wall = await until(()=>{
      const c=document.querySelector('#viewport canvas'), r=c.getBoundingClientRect();
      for(let fy=.35;fy<.74;fy+=.03)for(let fx=.25;fx<.75;fx+=.03){
        const x=r.x+r.width*fx,y=r.y+r.height*fy;
        if(document.elementFromPoint(x,y)===c&&qaHit(x,y)?.name==='Partition 4C')return [x,y];
      }
    },'No tappable wall');
    await tap(wall); await tap(wall);
    await until(()=>qaWall().faces.length,'Double tap did not select a wall').catch(async error=>{
      console.error('Wall touch evidence', wall, await e(()=>qaMobileEvents));
      await record('wall-failure'); throw error;
    });
    assert.equal(await e(()=>document.querySelector('#view').contains(document.querySelector('#wf-chat'))),false,'Wall Finishes remains an overlay over the touch viewport');
  }
  await press('#ground');
  await until(()=>document.querySelector('#ground').ariaPressed==='true','Ground only did not respond');
  await press('#walk');
  await until(()=>document.querySelector('#walk').ariaPressed==='true','Walk did not start');
  checkpoint(gesture ? 'floor controls and Walk respond to touch' : 'wall selected; Wall Finishes open without blocking floor controls or Walk');

  let start=await e(()=>qaWalkPose());
  const look=await at('#walk-look');
  const joy=await at('#joystick');
  if(gesture) {
    await gesture([look,[look[0]-20,look[1]+54],300]);
    const looked=await e(()=>qaWalkPose());
    assert(Math.abs(looked[1]-start[1])>.1 && dist(start.slice(2),looked.slice(2))<.05,'Look pad did not rotate in place');
    checkpoint('right pad rotates without walking');
  }
  const floor = await until(()=>{
    const c=document.querySelector('#viewport canvas'), r=c.getBoundingClientRect();
    for(let fy=.55;fy<.9;fy+=.03)for(let fx=.3;fx<.72;fx+=.035){
      const x=Math.round(r.x+r.width*fx),y=Math.round(r.y+r.height*fy);
      const floorAt=(a,b)=>{
        if(document.elementFromPoint(a,b)!==c)return false;
        const hit=qaHit(a,b);
        return hit?.normal[1]>.95&&/floor/i.test(hit.name);
      };
      if([[0,0],[-3,-3],[3,-3],[-3,3],[3,3]].every(([dx,dy])=>floorAt(x+dx,y+dy)))return [x,y];
    }
  },'No tappable floor from Walk spawn');
  start=await e(()=>qaWalkPose());
  await tap(floor);
  await until(()=>document.querySelector('#selection-label').textContent.toLowerCase().includes('floor'),'Floor tap did not select in Walk');
  assert(dist(start,await e(()=>qaWalkPose()))<.05,'Floor tap moved camera');
  // Verify both pads again with the floor selection toolbar visible.
  await at('#walk-look');await at('#joystick');
  checkpoint('floor tap selects without changing pose; both pads still tappable');
  await record('walk');
  if(gesture) {
    await press('#reset'); start=await e(()=>qaWalkPose());
    await gesture([[joy[0],joy[1]-27],null,1400]);
    const moved=await e(()=>qaWalkPose());
    assert(dist(moved.slice(2),start.slice(2))>2 && dist(moved.slice(0,2),start.slice(0,2))<.05,'Joystick did not walk forward');
    await sleep(450); const settled=await e(()=>qaWalkPose()); await sleep(450);
    assert(dist(settled,await e(()=>qaWalkPose()))<.05,'Joystick kept moving after release');
    checkpoint('left joystick walks forward and stops on release');
  }

  await press('#orbit');
  await until(()=>document.querySelector('#orbit').ariaPressed==='true'&&document.querySelector('#walk-look').hidden,'Orbit did not hide touch pads');
  if(gesture) {
    const p=await at('#viewport canvas');
    const eye=await e(()=>qaCamera().slice(0,3));
    await gesture([p,[p[0]+67,p[1]+15],380]);
    await until(eye=>Math.hypot(...eye.map((v,i)=>v-qaCamera()[i]))>1,'One-finger drag did not orbit',eye);
    const radius=await e(()=>{const a=qaCamera();return Math.hypot(...a.slice(0,3).map((v,i)=>v-a[i+3]));});
    await gesture([[p[0]-26,p[1]],[p[0]-70,p[1]],400],[[p[0]+26,p[1]],[p[0]+70,p[1]],400]);
    await until(r=>{const a=qaCamera();return Math.abs(r-Math.hypot(...a.slice(0,3).map((v,i)=>v-a[i+3])))>1;},'Pinch did not zoom',radius);
    checkpoint('one-finger Orbit drag and two-finger pinch zoom');
  }

  await press('#ground');
  await e(()=>qaEditView([19.2,8,-7],[19.2,2.5,-14]));
  const island=await until(()=>{
    const p=qaProject(18.7,3.045,-13.4);
    return document.elementFromPoint(...p)?.tagName==='CANVAS'&&qaHit(...p)?.name==='Island counter'&&p;
  },'Wall UI or another overlay covers the island tap');
  await tap(island);
  await until(()=>document.querySelector('#selection-label').textContent==='Kitchen island','Island did not select');
  await press('#selection-tools [data-key=Delete]');
  await until(()=>!qaScene.getObjectByName('Island counter').visible,'Delete did not remove the island');
  checkpoint(gesture ? 'tap selects object and Delete works' : 'tap selects object and Delete works while Wall Finishes is open');
  if (!gesture) {
    await press('#wf-close',true);
    await until(()=>document.querySelector('#wf-chat').hidden,'Wall Finishes did not close');
    checkpoint('Wall Finishes close works');
  }

  await press('[data-tab=floor-studio]',true);
  await until(()=>!document.querySelector('#floor-studio').hidden,'Floors tab did not open');
  await scroll('#viewport');
  await e(()=>qaEditView([28,88,-10.9],[28,0,-11]));
  const point=await until(()=>qaFloorPoints()[0]?.slice(1),'No room floor visible from above');
  await tap(point);
  await until(()=>document.querySelector('#floor-selection').textContent.includes('1 room'),'Floor tab tap did not select a room');
  await e(()=>{document.querySelector('#floor-query').value='show me light white oak 7-in plank under $8/sq ft';});
  await press('#floor-send',true);
  await until(()=>document.querySelector('#floor-results article')?.textContent.includes('Lyon Valley'),'No flooring result');
  if (process.env.QA_FLOOR_APPLY) {
    await press('#floor-results article:first-child button',true);
    await until(()=>document.querySelector('#floor-reply').textContent.includes('Applied')&&qaFloorFinishCheck(),'Floor finish did not apply (is the Shop texture service running?)');
    checkpoint('Floors tab: product applied');
  }
  await scroll('#viewport');
  await record('floors');
  checkpoint('Floors tab: room tap and product search');

  await press('[data-tab=bloom]',true);
  await press('#bl-draw',true);
  await scroll('#viewport');
  await e(()=>qaEditView([10,25,5],[18,0,-15]));
  if (gesture) {
    const path=await until(()=>{
      const c=document.querySelector('#viewport canvas'), r=c.getBoundingClientRect();
      const floor=(x,y)=>{
        if(document.elementFromPoint(x,y)!==c)return false;
        const hit=qaHit(x,y);
        return hit?.normal[1]>.9&&hit.point[1]<.3;
      };
      for(let fy=.45;fy<.8;fy+=.03)for(let fx=.3;fx<.65;fx+=.03){
        const x=r.x+r.width*fx,y=r.y+r.height*fy,a=x+r.width*.14,b=y+r.height*.08;
        if(floor(x,y)&&floor(a,b))return [[x,y],[a,b]];
      }
    },'No visible floor for Bloom draw');
    await gesture([...path,420]);
    await until(()=>qaBloom().step==='ready','Bloom box did not draw with a finger');
    checkpoint('Bloom tab: finger-drawn box');
  } else await until(()=>qaBloom().step==='draw','Bloom did not enter drawing mode');
  assert(await e(()=>qaMobileEvents.length>=8&&qaMobileEvents.every(([type,trusted])=>type==='touch'&&trusted)),'Input was not trusted touch');
}

(async()=>{
  if (udid) {
    const driver=await native();try {await journey(driver,udid);} finally {await driver.close();}
  } else {
    const {webkit:engine,devices}=require('playwright');
    const browser=await engine.launch();
    try {
      console.log(`Playwright WebKit ${browser.version()} (trusted taps; use iOS Simulator for touch gestures)`);
      for (const name of ['iPad Pro 11','iPhone 15']) {
        const driver=await webkit(browser,devices[name]);try {await journey(driver,name);} finally {await driver.close();}
      }
    } finally {await browser.close();}
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
