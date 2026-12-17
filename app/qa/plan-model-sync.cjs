const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {studioLogin,studioRequest}=require('./outcome/studio-login.cjs');
const sha=b=>createHash('sha256').update(b).digest('hex');
const url=process.argv[2]||'https://designease.org/';
const live=new URL(url).origin==='https://designease.org', ipad=process.env.QA_IPAD==='1';
const key='live-oak-design-v1';
(async()=>{
 const browser=await (ipad?webkit:chromium).launch(ipad?{}:{channel:'chromium'});
 try{
 const page=await browser.newPage(ipad?devices['iPad Pro 11']:{viewport:{width:1440,height:900}});
 const issues=[],errors=[],blocked=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>['GET','HEAD','OPTIONS'].includes(r.request().method())||studioRequest(r.request())?r.continue():(blocked.push(new URL(r.request().url()).pathname),r.abort()));
 // Three's standard devtools observer provides actual rendered scene meshes independent of Plan.
 await page.addInitScript(()=>{const hub=new EventTarget();window.__THREE_DEVTOOLS__=hub;hub.addEventListener('observe',e=>{const r=e.detail;if(r.isScene)window.planQAWorld=r;else if(r.isWebGLRenderer){const render=r.render;r.render=function(scene,...args){if(scene.isScene&&scene.children.length>2)window.planQAWorld=scene;return render.call(this,scene,...args);};}});});
 const editorResponse=()=>page.waitForResponse(r=>studioRequest(r.request())&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor');
 const res=await page.goto(url,{waitUntil:'domcontentloaded'});assert.ok(res.ok());const shell=sha(await res.body());
 const editor=live?await studioLogin(page):shell;assert.ok(editor);
 if(process.env.QA_EDITOR_SHA)assert.equal(editor,process.env.QA_EDITOR_SHA);
 console.log(JSON.stringify({engine:ipad?'iPad-size WebKit':'Chromium desktop',shell,editor}));
 const q=id=>page.locator(`#${id}`), click=id=>ipad?q(id).tap():q(id).click();
 const entry=page.locator('#scene-list a[href*="900-w-live-oak"]');
 if(await entry.count()){const response=live?editorResponse():null;await entry.click();if(response)assert.equal(sha((await (await response).json()).html),editor);}
 const ready=()=>page.locator('body[data-ready=true]').waitFor({timeout:60000});await ready();
 await page.waitForFunction(()=>window.planQAWorld?.children.length>0);
 async function read(level){return page.evaluate(level=>{
  const scene=window.planQAWorld, svg=document.querySelector('#plan-map');
  const levels=[];scene.traverse(n=>{if(n.name==='Ground floor')levels[0]=n;if(n.name==='Upper floor')levels[1]=n;});
  const walls=[],landmarks=[];
  function mesh(m,name,id,wall=false){
   m.updateWorldMatrix(true,false);m.geometry.computeBoundingBox();const {min,max}=m.geometry.boundingBox;
   const mid=min.clone().lerp(max,.5), xyz=v=>m.localToWorld(v).toArray();
   const [x,y,z]=xyz(mid.clone());
   if(wall){const a=xyz(mid.clone().setX(min.x)),b=xyz(mid.clone().setX(max.x));walls.push({id,name,a:[a[0],a[2]],b:[b[0],b[2]],y});}
   if(m.userData.cabinet||name==='Added wall test'||m.userData.planOpening)landmarks.push({id,name,x,y,z});
  }
  function walk(n,fn){if(!n.visible)return;if(n.isMesh)fn(n);for(const c of n.children)walk(c,fn);}
  if(!levels[level])throw Error('Could not find model level '+level+': '+scene.children.flatMap(n=>n.children.map(c=>c.name)).slice(0,20).join(', '));
  // Ignore the parent-level camera visibility; only inspect that level's own mesh visibility.
  for(const c of levels[level].children)walk(c,m=>mesh(m,m.name,m.userData.surfaceId,!!m.userData.wallSolid));
  const edits=scene.getObjectByName('Surface design edits');
  for(const n of edits?.children??[])if(n.userData.designLevel===level)walk(n,m=>{
   const name=n.userData.surfaceId?.startsWith('added:qa-wall')?'Added wall test':m.name;
   mesh(m,name,n.userData.surfaceId,name==='Added wall test');
  });
  const readLine=l=>({a:[+l.getAttribute('x1'),+l.getAttribute('y1')],b:[+l.getAttribute('x2'),+l.getAttribute('y2')]});
  return {walls,landmarks,plan:[...svg.querySelectorAll('.plan-wall')].map(readLine),openings:[...svg.querySelectorAll('.plan-opening')].map(readLine),fixtures:[...svg.querySelectorAll('.plan-fixture')].map(r=>({x:+r.getAttribute('x')+r.width.baseVal.value/2,z:+r.getAttribute('y')+r.height.baseVal.value/2})),labels:[...svg.querySelectorAll('.plan-label')].map(r=>r.textContent)};
 },level);}
 const gap=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
 const match=(l,r)=>Math.min(Math.max(gap(l.a,r.a),gap(l.b,r.b)),Math.max(gap(l.a,r.b),gap(l.b,r.a)))<=2/12;
 const check=(ok,reason,details)=>{if(!ok)issues.push({reason,...details});};
 const snapshot=(name,level,s)=>console.log(JSON.stringify({name,level,modelWalls:s.walls.length,planWalls:s.plan.length,modelLandmarks:s.landmarks.length,planFixtures:s.fixtures.length,openings:s.openings.length}));
 await click('ground');const camera=await page.evaluate(()=>designView().camera);await click('plan-toggle');
 const baseline=[];
 for(const level of [0,1]){
  await q('plan-level').selectOption(String(level));const s=await read(level);baseline.push(s);snapshot('baseline',level,s);
  assert.ok(s.walls.length>8&&s.plan.length>8,`No walls on level ${level}`);
  for(const w of s.walls.filter(w=>gap(w.a,w.b)>=2&&w.y< (level?15:8)))check(s.plan.some(l=>match(w,l)), 'missing model wall',{level,wall:w});
 }
 await q('plan-level').selectOption('0');const map=q('plan-map');
 const target=await map.locator('[data-cuttable]').evaluateAll(ls=>ls.filter(l=>+l.dataset.length>5).map(l=>[+l.getAttribute('x1'),+l.getAttribute('y1'),+l.getAttribute('x2'),+l.getAttribute('y2')]));
 assert.ok(target.length,'No cuttable walls');
 // Pick a clear known stretch via the visible Plan control. Never invoke the editor's internal apply functions.
 for(const [x,z,X,Z] of target){
  const p=await map.evaluate((s,[x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON(),[(x+X)/2,(z+Z)/2]);
  if(ipad)await page.touchscreen.tap(p.x,p.y);else await page.mouse.click(p.x,p.y);
  await q('plan-request').fill('put a door here');await click('plan-send');
  if(await map.locator('.plan-opening').count())break;
  await click('plan-clear');
 }
 const cut=await read(0);snapshot('door',0,cut);assert.equal(cut.openings.length,1,await q('plan-result').textContent());
 const door=cut.landmarks.find(m=>m.name==='Door leaf');
 const [opening]=cut.openings;
 check(door&&gap([door.x,door.z],[(opening.a[0]+opening.b[0])/2,(opening.a[1]+opening.b[1])/2])<=2/12,'door not at same location',{door,opening});
 await click('plan-undo');assert.equal((await read(0)).openings.length,0);await click('plan-close');
 assert.ok((await page.evaluate(()=>designView().camera)).every((v,i)=>Math.abs(v-camera[i])<1e-5),'Plan moved the camera');
 // Replay a disposable saved design to cover the same restoration path used on reload.
 const prior=baseline[0].walls.find(w=>w.id&&gap(w.a,w.b)>3&&baseline[0].plan.some(l=>match(w,l)));
 assert.ok(prior,'No comparable wall to delete');
 const cab=baseline[0].landmarks.find(m=>m.id&&baseline[0].fixtures.some(f=>gap([f.x,f.z],[m.x,m.z])<.03)&&m.z<-4);assert.ok(cab,'No comparable cabinet to move');
 await page.evaluate(({key,prior,cab})=>{
   const d=JSON.parse(localStorage.getItem(key));if(!d)throw Error('No saved scratch design');delete d.history;
   d.surfaceOps=[{id:'qa-wall',kind:'add',shape:'wall',target:prior.id,level:0,at:[18,0,-13.25],yaw:.33,size:[69,6,96]},
     {id:'qa-delete',kind:'delete',target:prior.id},{id:'qa-move',kind:'move',target:cab.id,delta:[21,0,-13]}];
   localStorage.setItem(key,JSON.stringify(d));
 },{key,prior,cab});
 const reload=live?editorResponse():null;await page.reload({waitUntil:'domcontentloaded'});if(reload)assert.equal(sha((await (await reload).json()).html),editor);
 await ready();await click('plan-toggle');const modified=await read(0);snapshot('saved changes',0,modified);
 const wall=modified.walls.find(w=>w.name==='Added wall test');assert.ok(wall,'Saved new wall was not replayed in 3D');
 check(modified.plan.some(l=>match(l,wall)),'saved new wall absent from plan',{wall});
 check(!modified.walls.some(w=>w.id===prior.id)&&!modified.plan.some(l=>match(l,prior)),'deleted wall survived',{wall:prior});
 const moved=[cab.x+21/12,cab.z-13/12];
 check(modified.fixtures.some(f=>gap([f.x,f.z],moved)<.06),'moved cabinet missing at its new location',{id:cab.id,before:[cab.x,cab.z],expected:moved});
 check(!modified.fixtures.some(f=>gap([f.x,f.z],[cab.x,cab.z])<.03),'stale cabinet at old location',{id:cab.id,before:[cab.x,cab.z]});
 assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
 for(const issue of issues)console.error(JSON.stringify(issue));
 assert.equal(issues.length,0,`${issues.length} Plan/3D mismatches`);
 console.log('PASS: both floors, scoped door and Undo, camera, saved wall add/delete and cabinet move');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
