const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {chromium,webkit}=require(process.env.QA_PLAYWRIGHT||'playwright');
const {studioLogin,studioRequest}=require('./studio-login.cjs');
const sha=b=>createHash('sha256').update(b).digest('hex');
const key='live-oak-design-v1';
const url=process.argv[2]||'https://designease.org/';
const close=(a,b,eps=1e-5)=>assert.ok(Math.hypot(...a.map((n,i)=>n-b[i]))<eps,`${a} vs ${b}`);
async function run(touch){
 const browser=await (touch?webkit:chromium).launch(touch?{}:{channel:'chromium'});
 try{
 const ctx=await browser.newContext({viewport:{width:touch?1180:1440,height:touch?820:960},isMobile:touch,hasTouch:touch,serviceWorkers:'block'});
 await ctx.addInitScript(()=>sessionStorage.setItem('designease-design-scratch','off'));
 const denied=[],errors=[];
 await ctx.route('**/*',r=>{const q=r.request();if(['GET','HEAD','OPTIONS'].includes(q.method())||studioRequest(q))return r.continue();denied.push(new URL(q.url()).pathname);return r.abort();});
 const p=await ctx.newPage();p.setDefaultTimeout(5500);p.on('pageerror',e=>errors.push(e.message));
 const l=s=>p.locator(s), click=s=>touch?l(s).tap():l(s).click();
 const enter=async response=>{assert(response.ok());const root=sha(await response.body()), editor=await studioLogin(p); console.log(touch?'WebKit iPad emulation':'Chromium desktop',root,editor||'staged'); if(process.env.EXPECT_EDITOR)assert.equal(editor,process.env.EXPECT_EDITOR);};
 await enter(await p.goto(url,{waitUntil:'domcontentloaded'}));
 const link=l('#scene-list a[href*="900-w-live-oak"]');await link.waitFor();
 const [response]=await Promise.all([p.waitForNavigation({waitUntil:'domcontentloaded'}),touch?link.tap():link.click()]);await enter(response);
 const canvas=l('body[data-ready=true] #viewport canvas');await canvas.waitFor();
 const state=()=>p.evaluate(k=>JSON.parse(localStorage.getItem(k)),key);
 const view=()=>p.evaluate(()=>designView().camera);
 const tab=async (group,id)=>{if(!await l('#tool-directory').isVisible())await click('#tool-toggle');if(!await l('#group-'+group).isVisible())await click(`[data-tools=${group}]`);await click(`[data-tab=${id}]`);};
 await click('#walk');
 await tab('project','files');await click('#files details summary');
 await l('#view-bookmark-name').fill('QA spawn');await click('#view-bookmark-form button');
 const pose=(await p.evaluate(k=>JSON.parse(localStorage.getItem(k+':views')),key)).find(v=>v.name==='QA spawn').view;
 const spawned=await view();close(spawned,pose.eye);console.log('Walk spawn',JSON.stringify(pose));
 const f=pose.target.map((n,i)=>(n-pose.eye[i])/4),r=[-f[2],0,f[0]], horiz=Math.hypot(r[0],r[2]);r[0]/=horiz;r[2]/=horiz;
 const points=[[-.55,2.65],[.55,2.65],[0,2.8]];
 const boxes=points.map(([x,z],i)=>({id:'qa-box-'+i,label:`QA block ${i+1}`,type:'furniture',color:'#c08354',w:9,d:8,h:14,level:0,liftIn:60,turn:0,x:pose.eye[0]+x*r[0]+z*f[0]/horiz,z:pose.eye[2]+x*r[2]+z*f[2]/horiz}));
 await click('#save');
 await p.waitForFunction(k=>{const d=JSON.parse(localStorage.getItem(k));return Array.isArray(d?.objects)&&Array.isArray(d?.directEdits);},key);
 const fixture=await state(); await p.evaluate(([k,fixture,boxes])=>{delete fixture.history;fixture.objects.push(...boxes);const [o]=boxes.slice(-1);fixture.directEdits.push({kind:'rotate',target:'object:'+o.id,degrees:80,pivot:[o.x,5.58,o.z]});localStorage.setItem(k,JSON.stringify(fixture));},[key,fixture,boxes]);
 await enter(await p.reload({waitUntil:'domcontentloaded'}));await canvas.waitFor();await click('#walk');await canvas.scrollIntoViewIfNeeded();
 const up=[r[1]*f[2]-r[2]*f[1],r[2]*f[0]-r[0]*f[2],r[0]*f[1]-r[1]*f[0]];
 const project=async world=>{const b=await canvas.boundingBox(),rel=world.map((v,i)=>v-pose.eye[i]),dot=(a,b)=>a.reduce((n,x,i)=>n+x*b[i],0),m=b.height*.5/Math.tan(42*Math.PI/360)/dot(rel,f);return [b.x+b.width*.5+dot(rel,r)*m,b.y+b.height*.5-dot(rel,up)*m];};
 const center=o=>[o.x,(60+7)/12,o.z];
 const pick=async (xyz,n=1,add=false)=>{await canvas.scrollIntoViewIfNeeded();const xy=await project(xyz);assert(await p.evaluate(([x,y])=>document.elementFromPoint(x,y)?.tagName==='CANVAS',xy),`Unreachable target ${xy}`);if(touch){for(let i=0;i<n;i++){if(i)await p.waitForTimeout(80);await p.touchscreen.tap(...xy);}}else{if(add)await p.keyboard.down('Shift');try{await (n===2?p.mouse.dblclick(...xy):p.mouse.click(...xy));}finally{if(add)await p.keyboard.up('Shift');}}};
 await pick(center(boxes[0]),2);await l('#selected-panel').waitFor();
 if(touch)await click('#pt-add');await pick(center(boxes[1]),2,true);if(touch)await click('#pt-add');
 assert.equal(await l('#selection-label').textContent(),'2 surfaces','Walk must select both distinct box faces');
 const before=await state(),camera=await view();
 await click('.face-arrows [data-key=ArrowUp]');
 const after=await state();assert.equal(after.directEdits.length-before.directEdits.length,2,'Walk Push out must move both selected faces');
 assert.equal(after.history.cursor,before.history.cursor+1);close(camera,await view());
 assert.deepEqual(after.directEdits.slice(-2).map(o=>[o.kind,o.amount]),[['face',1],['face',1]]);
 console.log('PASS Walk / 2 parallel faces / Push out');
 if(process.env.NAV==='1'&&!touch){
  const hold=async key=>{await canvas.focus();const a=await view();await p.keyboard.down(key);await p.waitForTimeout(230);await p.keyboard.up(key);await p.waitForTimeout(260);assert(Math.hypot(...(await view()).map((x,i)=>x-a[i]))>.25,key);assert.deepEqual((await state()).directEdits,after.directEdits);};
  await hold('ArrowDown');await hold('w');
  const b=await canvas.boundingBox(), x=b.x+b.width*.52,y=b.y+b.height*.34;
  await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+60,y+24,{steps:6});await p.mouse.up();
  assert.equal((await state()).history.cursor,after.history.cursor);
  await tab('project','files');if(!await l('#files details').evaluate(e=>e.open))await click('#files details summary');
  await l('#view-bookmark-name').fill('QA after look');await click('#view-bookmark-form button');
  const look=await p.evaluate(k=>JSON.parse(localStorage.getItem(k+':views')).at(-1).view,key);
  assert(Math.hypot(...look.target.map((x,i)=>(x-look.eye[i])-(pose.target[i]-pose.eye[i])))>.25,'drag-look changes facing');
  console.log('PASS Walk / arrow, WASD and drag-look still navigate with faces selected');
 }
 if(process.env.SMOKE!=='1'){
 const selection=s=>s.history.entries[s.history.cursor].state.selection;
 const editState=s=>s.history.entries[s.history.cursor].state;
 const undo=()=>p.keyboard.press('Control+z');
 const redo=()=>p.keyboard.press('Control+Shift+z');
 const prompt=async text=>{await click('#selected-ace');await l('#ace-request').fill(text);await click('#ace-submit');await p.waitForFunction(()=>!document.querySelector('#ace-submit').disabled);return l('#ace-result').textContent();};
 const turn=async (kind)=>{
  await l('#tool-close').isVisible()&&await click('#tool-close');
  if(kind==='Walk'||kind==='Fly-through'){await click(kind==='Walk'?'#walk':'#fly');close(pose.eye,await view());}
  else {await tab('project','files');if(!await l('#files details').getAttribute('open').then(x=>x!==null))await click('#files details summary');await click('#view-bookmarks button:text-is("QA spawn")');await click('#tool-close');}
 };
 const fpos=boxes.map(center);
 const choose=async points=>{
  if(await l('#tool-close').isVisible())await click('#tool-close');
  await canvas.focus();await p.keyboard.press('Escape');await p.keyboard.press('Escape');await pick(points[0][0],points[0][1]);
  if(touch&&points.length>1)await click('#pt-add');
  for(const [pos,n] of points.slice(1))await pick(pos,n,true);
  if(touch&&points.length>1)await click('#pt-add');
  if(points.at(-1)[1]===1&&points.length>1)await p.waitForFunction(([key,n])=>{const d=JSON.parse(localStorage.getItem(key));return (d.history.entries[d.history.cursor].state.selection?.extra?.length??0)===n-1;},[key,points.length]);
  const s=selection(await state());assert(s);const members=[s,...s.extra??[]];
  assert.equal(members.length,points.length,JSON.stringify(members));
  assert.equal(members.filter(x=>x.face).length,points.filter(x=>x[1]===2).length,JSON.stringify(members));
 };
 const trial=async (mode,which,name,fn,verify)=>{
  const a=await state(), cam=await view();
  try{
   const receipt=await fn(), b=await state();
   const good=verify(a,b,receipt);
   assert.equal(b.history.cursor,a.history.cursor+(good?1:0));close(cam,await view());
   if(good){await undo();assert.deepEqual(editState(await state()),editState(a));await redo();assert.deepEqual(editState(await state()),editState(b));await undo();}
   else assert.deepEqual(editState(a),editState(b));
   console.log(`PASS ${mode} / ${which} / ${name}${good?'':' (explained; unchanged)'}`);
  }catch(e){console.error(`FAIL ${mode} / ${which} / ${name}`,e.message);process.exitCode=1;if((await state()).history.cursor===a.history.cursor+1)await undo();}
 };
 const operations=(kind,count,amount)=>(a,b,receipt)=>{
  const ops=b.directEdits.slice(a.directEdits.length);assert.equal(ops.length,count,receipt||JSON.stringify(ops));assert(ops.every(o=>o.kind===kind&&(amount===undefined||o.amount===amount)));return true;
 };
 const stop=(re)=>(a,b,receipt)=>{assert.match(receipt,re);return false;};
 const faceHint=async()=>l('#selection-action-hint').textContent();
 const panel=s=>async()=>{await click(s);return l('#selection-action-result').textContent();};
 await undo(); // Restore the initial face pair after the red/green smoke.
 for(const mode of ['Walk','Orbit','Fly-through','Top-down 3D']){
  try{
   if(process.env.MODE&&process.env.MODE!==mode)continue;
   await turn(mode);
   if(mode==='Top-down 3D'){
    const topEye=[pose.eye[0]+f[0]*2.9,pose.eye[1]+7,pose.eye[2]+f[2]*2.9+.3], topTarget=[topEye[0],pose.eye[1],topEye[2]-.1];
    await p.evaluate(([k,eye,target])=>{const rows=JSON.parse(localStorage.getItem(k+':views'));rows.push({name:'QA top',view:{floor:'ground',eye,target}});localStorage.setItem(k+':views',JSON.stringify(rows));},[key,topEye,topTarget]);
    await enter(await p.reload({waitUntil:'domcontentloaded'}));await canvas.waitFor();await tab('project','files');if(!await l('#files details').getAttribute('open').then(x=>x!==null))await click('#files details summary');await click('#view-bookmarks button:text-is("QA top")');await click('#tool-close');
    // The same product camera, approached from above without entering Plan.
    pose.eye=topEye;f.splice(0,3,...topTarget.map((n,i)=>n-topEye[i]));const len=Math.hypot(...f);f.forEach((_,i)=>f[i]/=len);r.splice(0,3,-f[2]/Math.abs(f[2]),0,0);up.splice(0,3,0,-r[0]*f[2],r[0]*f[1]);
    for(let i=0;i<boxes.length;i++)fpos[i]=[boxes[i].x,(60+14)/12,boxes[i].z];
   }
   if(process.env.TAP_TRACE)await p.evaluate(()=>{window.qaTapTrace=[];for(const type of ['pointerdown','pointerup','pointercancel','lostpointercapture'])document.addEventListener(type,e=>qaTapTrace.push([type,e.timeStamp,e.target.id||e.target.tagName,e.pointerType,e.clientX,e.clientY]),true);});
   const cases=[['one face',[[fpos[0],2]]],['two parallel faces',[[fpos[0],2],[fpos[1],2]]],['two objects',[[fpos[0],1],[fpos[1],1]]],['face + object',[[fpos[0],2],[fpos[1],1]]]];
   if(mode!=='Top-down 3D')cases.splice(2,0,['three nonparallel faces',[[fpos[0],2],[fpos[1],2],[fpos[2],2]]]);
   cases.push(['one object',[[fpos[0],1]]]);
   for(const [which,points] of cases){
    await choose(points);
    if(mode==='Top-down 3D'&&which==='one face'){
     assert.equal(selection(await state()).id,`object:${boxes[0].id}`);
     assert.match(await l('#selection-label').textContent(),/QA block 1 · top face/);
     console.log('PASS Top-down 3D / double pick selects the exact top face');
    }
    const n=points.filter(x=>x[1]===2).length, c=points.length;
    if(which==='three nonparallel faces'){
     const s=selection(await state()), normals=[s,...s.extra].map(x=>x.face.normal.join(','));assert(new Set(normals).size>=2,normals.join(';'));
    }
    for(const [title,sign,keyName] of [['Pull in',-1,'ArrowDown'],['Push out',1,'ArrowUp']]){
     if(n)await trial(mode,which,title,panel(`.face-arrows [data-key=${keyName}]`),operations('face',n,sign));
     else assert(!await l(`.face-arrows [data-key=${keyName}]`).isVisible());
    }
    if(n){
     await trial(mode,which,'bracket shortcut',async()=>{await canvas.focus();await p.keyboard.press('BracketRight');},(a,b)=>operations('face',n,1)(a,b));
     await trial(mode,which,'Tell Ace push 2 in',()=>prompt('push these out 2 inches'),operations('face',n,2));
     if(!touch){await trial(mode,which,'face handle',async()=>{await canvas.scrollIntoViewIfNeeded();await l('#face-handle').waitFor({timeout:2000});const b=await l('#face-handle').boundingBox();assert(b);const x=b.x+b.width/2,y=b.y+b.height/2;await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+14,y,{steps:3});await p.mouse.up();},operations('face',n,1));}
    }
    await trial(mode,which,'Finish sage',()=>prompt('paint these sage'),operations('finish',c));
    await trial(mode,which,'Move',()=>prompt('move these 2 inches left'),n?stop(/only whole objects/):operations('move',c));
    await trial(mode,which,'Lift',()=>prompt('raise these 2 inches'),n?stop(/only whole objects/):operations('move',c));
    await trial(mode,which,'Resize',()=>prompt('make these 2 inches wider'),n?stop(/only whole objects/):(a,b)=>{const ids=[selection(a),...selection(a).extra??[]].map(s=>(typeof s==='string'?s:s.id).slice(7));for(const o of a.objects)assert.equal(b.objects.find(x=>x.id===o.id).w,o.w+(ids.includes(o.id)?2:0));return true;});
    await trial(mode,which,'Duplicate',()=>prompt('duplicate these'),n?stop(/only whole objects/):(a,b)=>{assert.equal(b.objects.length,a.objects.length+c);return true;});
    await trial(mode,which,'Rotate',n?faceHint:panel('#rotate'),n?stop(/only whole objects/):operations('rotate',c));
    await trial(mode,which,'Delete',n?faceHint:panel('#delete'),n?stop(/only whole objects/):(a,b)=>{assert.equal(b.objects.length,a.objects.length-c);return true;});
   }
  }catch(e){console.error(`Incomplete matrix for ${mode}:`,e.message);if(process.env.TAP_TRACE)console.log(await p.evaluate(()=>qaTapTrace.slice(-16)));process.exitCode=1;}
 }
 if(await l('#tool-close').isVisible())await click('#tool-close');
 const planBefore=await state(), planCam=await view();await click('#plan-toggle');
 assert(await l('#plan-map').isVisible());
 for(const sel of ['#selected-panel','#pt-add','#face-handle','#lift-handle','#rotate','#delete','.face-arrows'])assert(!await l(sel).isVisible(),sel);
 assert.match(await l('#plan-panel').innerText(),/Drag to paint an area, or tap a room/);
 await click('#plan-close');assert.deepEqual(editState(planBefore),editState(await state()));close(planCam,await view());
 console.log('PASS Plan / 3D selection controls excluded; 3D state and camera retained');
 }
 assert.deepEqual(errors,[]);assert.deepEqual(denied,[]);
 }finally{await browser.close();}
}
(async()=>{for(const touch of process.env.DEVICE==='ipad'?[true]:process.env.DEVICE==='desktop'?[false]:[false,true])await run(touch);})().catch(e=>{console.error(e);process.exitCode=1;});
