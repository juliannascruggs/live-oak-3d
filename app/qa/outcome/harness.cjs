const {studioLogin,studioRequest}=require('./studio-login.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {createHash} = require('node:crypto');
const URL_LIVE = 'https://designease.org/';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const scene = '?scene=900-w-live-oak-st';
const key = 'live-oak-design-v1';
class Blocked extends Error {}
const need = (condition, reason) => { if (!condition) throw new Blocked(reason); };
function glb(bytes) {
  assert.equal(bytes.toString('ascii',0,4),'glTF'); assert.equal(bytes.readUInt32LE(4),2);
  assert.equal(bytes.readUInt32LE(8),bytes.length); assert.equal(bytes.toString('ascii',16,20),'JSON');
  const data=JSON.parse(bytes.toString('utf8',20,20+bytes.readUInt32LE(12)));
  assert(data.nodes.length>0 && data.meshes.length>0); return data;
}
function setup(p, base, receipt, touch) {
  const l = sel=>p.locator(sel), click=sel=>touch?l(sel).tap():l(sel).click();
  const see = sel=>l(sel).waitFor({state:'visible'});
  const tool = async (sel) => {
    if (!await l(sel).isVisible()) {
      const group=await l(sel).evaluate(e=>e.closest('.tool-items')?.id);
      if (!await l('#tool-directory').isVisible()) await click('#tool-toggle');
      if (group&&!await l('#'+group).isVisible()) await click(`[aria-controls="${group}"]`);
    }
    await click(sel);
  };
  const tab = async id=>{await tool(`[data-tab="${id}"]`);await see('#'+id);};
  const ready=()=>l('body[data-ready=true] #viewport canvas').waitFor({state:'visible',timeout:22000});
  const verify = async r=>{
    assert(r?.ok(),`Navigation returned ${r?.status()}`); assert.equal(new URL(r.url()).origin,new URL(base).origin);
    const digest=sha(await Promise.race([r.body(), require('node:timers/promises').setTimeout(10000,undefined,{ref:false}).then(()=>{throw Error('Could not read browser navigation bytes within 10 seconds');})])); if(receipt.hash) assert.equal(digest,receipt.hash,'Release changed inside this journey'); else receipt.hash=digest;
    const editorHash=await studioLogin(p);
    if(editorHash){if(receipt.editorHash)assert.equal(editorHash,receipt.editorHash,'Protected editor changed during the journey');receipt.editorHash=editorHash;}
    assert.equal(await l('input[type=password]').count(),0);
  };
  const go=async (suffix='')=>verify(await p.goto(new URL(suffix,base).href,{waitUntil:'domcontentloaded'}));
  const reload=async()=>{await verify(await p.reload({waitUntil:'domcontentloaded'}));await ready();};
  const editor=async()=>{await go(); const [response]=await Promise.all([p.waitForNavigation({waitUntil:"domcontentloaded"}),click(`#scene-list a[href$="${scene}"]`)]);await verify(response);await ready();};
  const view=()=>p.evaluate(()=>window.designView());
  const saved=()=>p.evaluate(k=>JSON.parse(localStorage.getItem(k)),key);
  const download=async sel=>{
    const [d]=await Promise.all([p.waitForEvent('download',{timeout:45000}),click(sel)]);
    return fs.readFile(await d.path());
  };
  const point=async (u,v)=>{
    const b=await l('#viewport canvas').boundingBox();assert(b);
    const xy=[b.x+b.width*u,b.y+b.height*v];
    assert(await p.evaluate(([x,y])=>document.elementFromPoint(x,y)?.tagName==='CANVAS',xy),'Point is outside visible canvas');return xy;
  };
  const tap=async (u,v)=>{const xy=await point(u,v);await (touch?p.touchscreen.tap(...xy):p.mouse.click(...xy));return xy;};
  // A disposable camera bookmark, not an app/state mutation or a QA hook.
  // Projection uses the documented fixture pose and normal 42-degree orbit camera.
  async function frame(eye,target) {
    await p.evaluate(([k,eye,target])=>localStorage.setItem(k+':views',JSON.stringify([{name:'QA view',view:{floor:'ground',eye,target}}])),[key,eye,target]);
    await reload();await tab('files');await click('#files summary');await click('#view-bookmarks button:text-is("QA view")');
    await click('#tool-close');
    await l('#viewport canvas').scrollIntoViewIfNeeded();
    return async world=>{
      const sub=(a,b)=>a.map((x,i)=>x-b[i]), dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0), norm=a=>a.map(x=>x/Math.hypot(...a));
      const f=norm(sub(target,eye)), r=norm([-f[2],0,f[0]]), u=[r[1]*f[2]-r[2]*f[1],r[2]*f[0]-r[0]*f[2],r[0]*f[1]-r[1]*f[0]];
      const rel=sub(world,eye), b=await l('#viewport canvas').boundingBox(), pixels=b.height/2/Math.tan(42*Math.PI/360)/dot(rel,f);
      return [b.x+b.width/2+dot(rel,r)*pixels,b.y+b.height/2+dot(rel,u)*pixels];
    };
  }
  const wait=(fn,arg)=>p.waitForFunction(fn,arg,{timeout:12000});
  const output=(sel)=>l(sel).innerText();
  return {p,l,click,see,tool,tab,ready,go,reload,editor,view,saved,download,point,tap,frame,wait,output,touch,base};
}
async function run(cases,argv) {
  const base=argv.shift() || URL_LIVE;
  assert(new URL(base).protocol==='https:' || new URL(base).hostname==='127.0.0.1','Use HTTPS or a local staged package');
  if(argv.length) for(const name of argv) assert(Object.hasOwn(cases,name),`Unknown case ${name}`);
  const selected=argv.length?argv:Object.keys(cases);
  assert(selected.length);
  const {chromium,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
  const evidence=process.env.QA_EVIDENCE || path.join(os.homedir(),'.hermes/cache/documents/outcome-fails');
  const results=[];
  const report=process.env.QA_REPORT||path.join(__dirname,"last-run.md");
  const browser=await chromium.launch({channel:'chromium', ...(process.env.QA_HEADED==='1'?{headless:false}:{})});
  try {
    console.log(`LIVE ${base} Chromium ${browser.version()} (browser response SHA256 in each receipt)`);
    for (const name of selected) {
      const spec=cases[name], touch=!!spec.touch, denied=[], errors=[];
      const context=await browser.newContext({...touch?devices['iPhone 13']:{viewport:{width:1440,height:960}},acceptDownloads:true,serviceWorkers:'block'});
      await context.routeWebSocket('**/*',ws=>ws.close());
      await context.route('**/*',route=>{
        const r=route.request(),u=new URL(r.url());
        if (studioRequest(r)||['GET','HEAD'].includes(r.method()) || (u.origin==='https://api.designease.org'&&u.pathname==='/house3d-api/scene'&&['POST','OPTIONS'].includes(r.method())&&spec.lot)) return route.continue();
        denied.push(`${r.method()} ${u.origin}${u.pathname}`); return route.abort();
      });
      await context.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','off'));
      const p=await context.newPage();p.setDefaultTimeout(7500);p.setDefaultNavigationTimeout(25000);
      p.on('pageerror',e=>errors.push(e.message));
      let status='PASS',detail='',screenshot=null;const observed={hash:null};
      try {
        detail=await spec.test(setup(p,base,observed,touch));
        assert.equal(typeof detail,'string');assert(detail.trim());
        assert.deepEqual(errors,[],'Browser exceptions');
        assert.deepEqual(denied,[],'Non-test writes blocked');
      } catch(e) {
        status=e instanceof Blocked?'BLOCKED':'FAIL';
        const lines=e.message.split('\n').map(x=>x.trim()); detail=[lines[0],lines.find(x=>/waiting for locator|navigating to/.test(x))].filter(Boolean).join(' — ').replace(/\x1b\[[0-9;]*m/g,'');
        if (status==='FAIL') {
          await fs.mkdir(evidence,{recursive:true});
          const image=path.join(evidence,name+'.png');
          try {await p.screenshot({path:image,timeout:8000});screenshot=image;}catch(err){console.error(`${name}: screenshot failed: ${err.message}`);}
        }
        if (errors.length) detail+=' | Browser: '+errors[0]; if (process.env.QA_VERBOSE) console.error(e.stack);
      } finally {await context.close();}
      const receipt={name,status,detail,screenshot,hash:observed.hash,editorHash:observed.editorHash,device:touch?'Chromium iPhone-sized touch emulation':'Chromium desktop',denied};
      results.push(receipt);console.log(`${status} ${name}: ${detail}`);
      if(process.env.QA_RESULTS)await fs.writeFile(process.env.QA_RESULTS,JSON.stringify(results,null,2)+'\n');
    }
  } finally {await browser.close();}
  console.log(`TOTAL ${results.filter(r=>r.status==='PASS').length} passed, ${results.filter(r=>r.status==='FAIL').length} failed, ${results.filter(r=>r.status==='BLOCKED').length} blocked`);
  await fs.writeFile(report,`# DesignEase outcome run — ${new Date().toISOString()}\n\n${base} · ${results.length} cases\n\n| Case | Result | Entry SHA-256 | Editor SHA-256 | Outcome |\n|---|---|---|---|---|\n${results.map(r=>`| ${r.name} | ${r.status} | ${r.hash??'—'} | ${r.editorHash??'—'} | ${r.detail.replaceAll('|','/')} |`).join('\n')}\n`);
  if (!results.length||results.some(r=>r.status!=='PASS'))process.exitCode=1;
}
function single(module,test,opts={}){
  const spec={test,...opts};
  if (require.main===module) run({[path.basename(module.filename,'.cjs')]:spec},process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});
  return spec;
}
module.exports={assert,need,glb,single,run,scene};
