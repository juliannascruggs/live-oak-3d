const assert=require('node:assert/strict'), fs=require('node:fs'), crypto=require('node:crypto');
const {chromium,webkit}=require(process.env.QA_PLAYWRIGHT||'playwright');
const root='https://designease.org/', api='https://api.designease.org/house3d-api/owner-ace';
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
const cases=[
 ['Paint this cabinet navy (#26364d) and raise it 6 inches.',{color:'#26364d',delta:[0,6,0]}],
 ['Make this cabinet walnut and turn it 90 degrees clockwise.',{finish:'walnut',deg:90}],
 ['Make this cabinet 36 inches wide and 18 inches deep, leave its height alone.',{size:[36,18,36]}],
 ['Turn this cabinet 45 degrees counterclockwise and paint it charcoal (#383838).',{deg:-45,color:'#383838'}],
 ['Make this cabinet 42 inches tall and give it a white oak finish.',{size:[30,24,42],finish:'white'}],
 ['Lower this cabinet 2 inches and paint it cream (#f5efe1).',{delta:[0,-2,0],color:'#f5efe1'}],
 ['Make this cabinet look like black steel and raise it 4 inches.',{finish:'steel',delta:[0,4,0]}],
 ['Make this cabinet 6 inches wider and 3 inches taller.',{size:[36,24,39]}],
 ['Move this cabinet 8 inches up and rotate it 30 degrees clockwise.',{delta:[0,8,0],deg:30}],
 ['Paint this cabinet sage (#9caf88) and make it 20 inches deep.',{color:'#9caf88',size:[30,20,36]}],
 ['Call this the Coffee Station and finish it in walnut.',{label:'Coffee Station',finish:'walnut'}],
 ['Paint this cabinet terracotta (#b65f46) and the Dining Console midnight blue (#243552).',{color:'#b65f46',other:'#243552'}],
 ['Remove this cabinet and paint the Dining Console cream (#f1e8d7).',{remove:true,other:'#f1e8d7'}],
 ['Swap this cabinet and the Dining Console, keeping their sizes and finishes.',{swap:true}],
 ['Make a copy of this cabinet 18 inches to the right and leave the original alone.',{copy:true}],
 ['Put a 36-inch wide open shelving unit, 12 inches deep and 48 inches high, 3 feet to the left of this cabinet.',{add:['shelf',36,12,48]}],
 ['Make this cabinet 48 inches wide and turn it 15 degrees clockwise so I can compare the angle.',{size:[48,24,36],deg:15}],
 ['Change this cabinet to warm plaster and paint the Dining Console forest green (#244735).',{finish:'plaster',other:'#244735'}],
 ['Make this cabinet 32 inches high and paint it dusty blue (#66859b).',{color:'#66859b',size:[30,24,32]}],
 ['Rotate this cabinet 180 degrees and give it a terrazzo finish.',{deg:180,finish:'terrazzo'}],
 ['Make this a mudroom with a bench and coat hooks.',{area:['bench','hooks']}],
 ['Put a half bath here, with a toilet and a small sink.',{area:['partition','toilet','sink']}],
 ['Open this wall up with a centered 48-inch passage.',{area:[],opening:48}],
 ['Add a pantry here with open shelving and a tall storage cabinet.',{area:['shelf','cabinet']}],
 ['Make this a dirty kitchen with a prep sink, dishwasher and counter.',{area:['sink','dishwasher','cabinet']}],
];
const close=(x,y,tol=.1)=>assert.ok(Math.abs(x-y)<=tol,`${x} != ${y}`);
const state=p=>p.evaluate(()=>JSON.parse(localStorage.getItem('live-oak-design-v1')));
const model=s=>Object.fromEntries(['objects','directEdits','surfaceOps','cabinets','finishes','scoped'].map(k=>[k,s?.[k]??(k==='objects'||k.endsWith('Ops')||k==='directEdits'?[]:{})]));
const same=(a,b)=>assert.deepEqual(model(a),model(b));
async function tab(p,name){const target=p.locator(`[data-tab="${name}"]`).first();if(!await target.isVisible()){await p.locator('#tool-toggle').click();const group=await target.evaluate(e=>e.closest('.tool-items')?.id);if(group&&!await p.locator('#'+group).isVisible())await p.locator(`[aria-controls="${group}"]`).click();}await target.click();}
async function fixture(p){
 await tab(p,'add');for(const label of ['Entry Cabinet','Dining Console']){await p.locator('#object-type').selectOption('cabinet');await p.locator('#object-label').fill(label);await p.locator('#object-form button').click();}
 const [a,b]= (await state(p)).objects;
 await p.locator('#object-list').selectOption(a.id,{force:true});await tab(p,'ace');assert.match(await p.locator('#ace-selection').innerText(),/Entry Cabinet/);return [a,b];
}
async function paint(p,opening){
 await p.locator('#plan-toggle').click();await p.locator('#plan-level').selectOption(opening?'1':'0');
 const map=p.locator('#plan-map');await map.scrollIntoViewIfNeeded();
 const point=await map.evaluate((svg,opening)=>{
  let x,z,dx=.12,dz=0;
  if(opening){const w=[...svg.querySelectorAll('[data-cuttable]')].sort((a,b)=>+b.dataset.length-+a.dataset.length)[0];const a=w.x1.baseVal.value,b=w.x2.baseVal.value,c=w.y1.baseVal.value,d=w.y2.baseVal.value;x=(a+b)/2;z=(c+d)/2;dx=(b-a)*.08;dz=(d-c)*.08;}
  else{
   const rooms=[...svg.querySelectorAll('.plan-room')];
   const poly=r=>[...Array(r.points.numberOfItems)].map((_,i)=>{const p=r.points.getItem(i);return [p.x,p.y];});
   const area=a=>Math.abs(a.reduce((s,p,i)=>s+p[0]*a[(i+1)%a.length][1]-p[1]*a[(i+1)%a.length][0],0));
   const room=rooms.sort((a,b)=>area(poly(b))-area(poly(a)))[0];const xy=poly(room);x=xy.reduce((s,p)=>s+p[0],0)/xy.length;z=xy.reduce((s,p)=>s+p[1],0)/xy.length;
   // Find a true internal point even for concave rooms.
   if(!room.isPointInFill(new DOMPoint(x,z))){outer:for(let i=-10;i<=10;i++)for(let j=-10;j<=10;j++)if(room.isPointInFill(new DOMPoint(x+i,z+j))){x+=i;z+=j;break outer;}}
  }
  const project=(a,b)=>{const q=new DOMPoint(a,b).matrixTransform(svg.getScreenCTM());return [q.x,q.y];};return [project(x,z),project(x-dx,z-dz),project(x+dx,z+dz)];
 },opening);
 if(opening){await p.locator('#plan-brush').selectOption('8');await p.mouse.move(...point[1]);await p.mouse.down();await p.mouse.move(...point[2],{steps:8});await p.mouse.up();}
 else await p.mouse.click(...point[0]);
 assert.match(await p.locator('#plan-selection').innerText(),/Painted area/);
}
function outcome(expected,before,after,item,control){
 assert.equal(after.history.cursor,(before?.history.cursor??0)+1);
 if(expected.area){
  if(expected.opening){const o=after.surfaceOps.at(-1);assert.equal(o.openingType,'opening');close(o.w,expected.opening);close(o.station,0);assert.equal(after.objects.length,0);}
  else{const types=new Set(after.objects.map(o=>o.type));for(const t of expected.area)assert.ok(types.has(t),`missing ${t}`);assert.ok(after.objects.every(o=>o.level===0));if(types.has('hooks'))assert.ok(after.objects.find(o=>o.type==='hooks').liftIn>=48);}
  return;
 }
 const id=`object:${item.id}`, other=`object:${control.id}`, got=after.objects.find(o=>o.id===item.id), rest=after.objects.find(o=>o.id===control.id), edits=after.directEdits;
 assert.deepEqual(rest,control);
 if(expected.remove)assert.equal(got,undefined);else{
  const size=expected.size??[item.w,item.d,item.h];assert.deepEqual([got.w,got.d,got.h],size);assert.equal(got.label,expected.label??item.label);
 }
 for(const [k,v] of Object.entries(expected)){
  if(k==='color'||k==='finish')assert.ok(edits.some(e=>e.target===id&&e[k]?.toLowerCase()===v),JSON.stringify(edits));
  if(k==='other')assert.ok(edits.some(e=>e.target===other&&e.color?.toLowerCase()===v),JSON.stringify(edits));
  if(k==='delta')assert.deepEqual(edits.find(e=>e.target===id&&e.kind==='move')?.delta,v);
  if(k==='deg')assert.equal(edits.find(e=>e.target===id&&e.kind==='rotate')?.degrees,v);
  if(k==='swap'){const a=edits.find(e=>e.target===id)?.delta,b=edits.find(e=>e.target===other)?.delta;assert.ok(a&&b);close(a[0],(control.x-item.x)*12,.2);close(a[2],(control.z-item.z)*12,.2);close(a[0]+b[0],0);close(a[2]+b[2],0);}
  if(k==='copy'){const c=after.objects.find(o=>o.id!==item.id&&o.id!==control.id);assert.ok(c);close(Math.hypot(c.x-item.x,c.z-item.z),1.5,.12);}
  if(k==='add'){const c=after.objects.find(o=>o.id!==item.id&&o.id!==control.id);assert.ok(c);assert.deepEqual([c.type,c.w,c.d,c.h],v);close(Math.hypot(c.x-item.x,c.z-item.z),3,.15);}
 }
 if(!expected.other&&!expected.swap)assert.equal(edits.filter(e=>e.target===other).length,0);
}
(async()=>{
 const phone=process.argv.includes('--phone'), b=await (phone?webkit:chromium).launch(phone?{}:{channel:'chromium',executablePath:process.env.QA_CHROME});let context,token;
 try{
  context=await b.newContext({viewport:phone?{width:390,height:844}:{width:1180,height:820},hasTouch:phone});
  await context.route('**/house3d-api/requests',r=>r.abort());
  const p=await context.newPage();p.setDefaultTimeout(15000);
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  const entry=await p.goto(root,{waitUntil:'domcontentloaded'});const entrySHA=sha(await entry.body());assert.equal(await p.locator('#studio-entry').count(),1);
  let password=fs.readFileSync(0,'utf8').trim();assert.ok(password,'No password supplied via secure stdin');
  const auth=p.waitForResponse(r=>r.url()===api&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor',{timeout:45000});
  // Browser-test runner reads the authorized studio secret only from stdin; no tracing or screenshots until after login.
  try{await p.locator('#studio-entry input').fill(password);}catch{throw Error('Could not fill studio unlock');}finally{password=undefined;}
  const unlock=Date.now();await p.locator('#studio-entry button').click();const authorized=await auth;assert.ok(authorized.ok());const editorSHA=sha((await authorized.json()).html);
  if(process.env.QA_SHA)assert.equal(editorSHA,process.env.QA_SHA);
  await p.locator('#scene-list a').filter({hasText:'Live Oak'}).click();await p.locator('[data-ready=true]').waitFor({timeout:45000});
  token=await p.evaluate(()=>localStorage.getItem('designease-owner-ace-v1'));
  if(!process.env.QA_QUIET)await p.evaluate(()=>sessionStorage.setItem('designease-eval','1'));
  console.log(JSON.stringify({entrySHA,editorSHA,firstUsable:Date.now()-unlock,phone}));
  const chosen=(process.env.QA_CASES||'').split(',').filter(Boolean).map(Number);
  await fixture(p);const savedFixture=await p.evaluate(()=>{const s=JSON.parse(localStorage.getItem('live-oak-design-v1'));for(const d of [s,...s.history.entries.map(e=>e.state.design)])for(const o of d.objects)o.x-=4;return JSON.stringify(s);});const fixtureBase=JSON.parse(savedFixture).objects;
  const navigate=async()=>{const reply=p.waitForResponse(r=>r.url()===api&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor');await p.reload({waitUntil:'domcontentloaded'});assert.equal(sha((await (await reply).json()).html),editorSHA);await p.locator('[data-ready=true]').waitFor({timeout:45000});};
  if(process.env.QA_CONCURRENT){
   const tagged=await context.request.post(api,{headers:{Origin:root.slice(0,-1)},data:{action:'submit',token,lane:'eval',id:crypto.randomUUID(),scene:'900-w-live-oak-st',context:{text:'Plan a compact half bath with carefully spaced toilet, sink and privacy partitions.',selection:[],nearby:[],area:{level:0,polygon:[[2,-10],[13,-10],[13,-1],[2,-1]],rooms:['Entry']}}}});
   assert.equal(tagged.status(),200);const evalId=(await tagged.json()).id;
   p.on('pageerror',e=>console.log(e.message));const marks=[];p.on('response',async r=>{if(r.url()===api&&r.request().method()==='POST'){const body=r.request().postDataJSON();if(body.action==='status'){const j=await r.json().catch(()=>({}));if(j.status==='ready')marks.push(j.id);if(j.status==='ready'||j.status==='failed')console.log(JSON.stringify({status:j.status,id:j.id,plan:j.plan}));}}});
   const first=await p.locator('#ace-submit').isEnabled();assert.ok(first);
   const submit=async(text)=>{await p.locator('#ace-request').fill(text);await p.locator('#ace-submit').click();};
   const start=Date.now();await submit('Paint this cabinet navy (#26364d) and raise it 6 inches.');
   await p.locator('#ace-progress[data-active=true]').waitFor();
   assert.ok(await p.locator('#ace-submit').isEnabled());
   await p.locator('#object-list').selectOption(fixtureBase[1].id,{force:true});
   await submit('Paint the selected Dining Console cream (#f1e8d7) and raise it 4 inches.');
   const active=p.locator('#ace [data-owner-job]');assert.equal(await active.count(),2);
   const firstCard=active.filter({hasText:'navy'});await firstCard.locator('img').waitFor({timeout:20000});const firstPreview=Date.now()-start;assert.ok(firstPreview<=20000);

   for(const word of ['navy','cream']){
    const card=active.filter({hasText:word});await card.locator('img').waitFor({timeout:25000}).catch(async e=>{console.log(await p.locator('#ace').evaluate(e=>({hidden:e.hidden,cards:[...e.querySelectorAll('.ace-preview-card')].map(c=>[c.id,c.hidden,c.dataset.ownerJob,c.innerText]),status:document.querySelector('#ace-result').textContent})));throw e;});
    await card.getByRole('button',{name:'Keep preview'}).click({timeout:45000});
    await card.waitFor({state:'hidden'});
   }
   const after=await state(p);for(const [i,color,dy] of [[0,'#26364d',6],[1,'#f1e8d7',4]]){const edits=after.directEdits.filter(e=>e.target===`object:${fixtureBase[i].id}`);assert.ok(edits.some(e=>e.color===color));assert.ok(edits.some(e=>e.delta?.[1]===dy));}
   assert.equal(new Set(marks).size,2);assert.ok(!marks.includes(evalId));
   await context.request.post(api,{headers:{Origin:root.slice(0,-1)},data:{action:'cancel',token,id:evalId}});
   await p.locator('#plan-toggle').click();await p.locator('#plan-close').click();await paint(p,false);
   const ps=p.locator('#plan-send'), pi=p.locator('#plan-request');
   await pi.fill('Make this a mudroom with a bench and coat hooks.');await ps.click();
   await p.locator('#plan-progress[data-active=true]').waitFor();assert.ok(await ps.isEnabled());
   await pi.fill('Add a pantry here with shelving and a tall cabinet.');await ps.click();
   const cards=p.locator('#plan-panel [data-owner-job]');assert.equal(await cards.count(),2);
   for(const prompt of ['mudroom','pantry'])await cards.filter({hasText:prompt}).getByRole('button',{name:'Discard'}).click();
   await cards.first().waitFor({state:'hidden'});same(await state(p),after);assert.deepEqual(errors,[]);
   console.log(JSON.stringify({firstPreview,parallelOwnerCards:2,independentKeeps:2,parallelPlanCards:2,discarded:2,editorSHA}));return;
  }
  const rows=[];let requestContext,plan,submitted;
  p.on('request',r=>{if(r.url()===api&&r.method()==='POST'&&r.postDataJSON()?.action==='submit'){requestContext=r.postDataJSON().context;submitted=Date.now();}});
  p.on('response',async r=>{if(r.url()===api&&r.request().method()==='POST'&&r.request().postDataJSON()?.action==='status'){const j=await r.json().catch(()=>({}));if(j.plan)plan=j.plan;}});
  for(const [i,[text,expected]] of cases.entries()){
   if(chosen.length&&!chosen.includes(i+1))continue;let preview,final,result;
   const are=!!expected.area,prefix=are?'plan':'ace';requestContext=plan=submitted=null;
   try{
    await p.evaluate(v=>v===null?localStorage.removeItem('live-oak-design-v1'):localStorage.setItem('live-oak-design-v1',v),are?null:savedFixture);
    await navigate();
    if(are)await paint(p,expected.opening);else await tab(p,'ace');
    const before=await state(p), camera=await p.evaluate(()=>designView().camera);const input=p.locator(`#${are?'plan-request':'ace-request'}`);
    await input.fill(text);const t=Date.now();await p.locator(`#${are?'plan-send':'ace-submit'}`).click();
    if(i===24&&await p.locator('#plan-job').count()){
     await p.locator('#plan-apply').waitFor({timeout:15000});preview=Date.now()-t;
     same(await state(p),before);await p.locator('#plan-apply').click();
     const after=await state(p);final=Date.now()-t;
     assert.equal(after.history.cursor,(before?.history.cursor??0)+1);
     const types=new Set(after.surfaceOps.map(o=>o.conceptPiece));for(const type of expected.area)assert.ok(types.has(type),`missing ${type}`);
     (await p.evaluate(()=>designView().camera)).forEach((v,j)=>close(v,camera[j],1e-7));
     await p.locator('#plan-undo').click();assert.equal((await state(p)).surfaceOps.length,before?.surfaceOps.length??0);
     const row={i:i+1,text,pass:true,preview,final,path:'local area designer'};rows.push(row);
     console.log(JSON.stringify(row));if(process.env.QA_OUT)fs.appendFileSync(process.env.QA_OUT,JSON.stringify({editorSHA,...row})+'\n');continue;
    }
    await p.waitForFunction(prefix=>{const i=document.querySelector(`#${prefix}-preview-image`),r=document.querySelector(`#${prefix}-result`);return i&&!i.hidden&&i.complete&&i.naturalWidth>50||/still here|already in the design/i.test(r.textContent);},prefix,{timeout:50000});
    result=await p.locator(`#${prefix}-result`).innerText();assert.match(result,/Preview ready/);assert.ok(requestContext,'did not use the real fallback');preview=Date.now()-t;
    same(await state(p),before);(await p.evaluate(()=>designView().camera)).forEach((v,i)=>close(v,camera[i],1e-7));
    if(process.env.QA_SHOTS&&[1,21,22,23,25].includes(i+1)){const card=p.locator(`#${prefix}-progress`);await card.scrollIntoViewIfNeeded();await p.screenshot({path:`${process.env.QA_SHOTS}/preview-${i+1}${phone?'-phone':''}.png`});}
    if(process.env.QA_DISCARD){await p.locator(`#${prefix}-discard-preview`).click();assert.match(await p.locator(`#${prefix}-result`).innerText(),/Discarded/);same(await state(p),before);assert.equal(await input.inputValue(),text);final=Date.now()-t;}
    else{
     await p.locator(`#${prefix}-keep-preview`).click();await p.waitForFunction(prefix=>/^(Done:)|still here/.test(document.querySelector(`#${prefix}-result`).textContent),prefix,{timeout:18000});
     result=await p.locator(`#${prefix}-result`).innerText();assert.match(result,/^Done:/);final=Date.now()-t;
     const after=await state(p);outcome(expected,before,after,...fixtureBase);(await p.evaluate(()=>designView().camera)).forEach((v,i)=>close(v,camera[i],1e-7));
     if(expected.opening)assert.equal(await p.locator('#plan-map [data-plan-opening=opening]').count(),1);
     assert.equal(await input.inputValue(),'');await p.locator(`#${prefix}-undo`).click();
     const undone=await state(p);if(before)same(undone,before);else assert.deepEqual([undone.objects.length,undone.surfaceOps.length],[0,0]);
    }
    rows.push({i:i+1,text,pass:true,preview,final});
   }catch(e){rows.push({i:i+1,text,pass:false,preview,final,error:String(e.message).slice(0,750),result,context:requestContext&&{...requestContext,nearby:undefined,area:requestContext.area&&{...requestContext.area,obstacles:requestContext.area.obstacles.length}},plan});}
   const row=rows.at(-1);console.log(JSON.stringify(row));if(process.env.QA_OUT)fs.appendFileSync(process.env.QA_OUT,JSON.stringify({editorSHA,...row})+'\n');
  }
  assert.deepEqual(errors,[]);assert.equal(rows.length,chosen.length||25);if(rows.some(r=>!r.pass))process.exitCode=1;
 }finally{if(token)await context.request.post(api,{headers:{Origin:root.slice(0,-1)},data:{action:'revoke',token}}).catch(()=>{});await b.close();}
})().catch(e=>{console.error(e.message);process.exitCode=1;});
