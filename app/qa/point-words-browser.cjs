const assert=require('node:assert/strict');
const {withStudio}=require('./gate/harness.cjs');
(async()=>{
 const {site}=await import('./point-words-fixture.mjs');
 for(const device of ['desktop','phone']){
 if(process.env.QA_ONLY&&device!==process.env.QA_ONLY)continue;
 await withStudio(device,async({page,url,press,point,shot})=>{
  const api='https://api.designease.org/house3d-api/scene';
  await page.route(`${api}**`,r=>{const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'POST,GET,OPTIONS'},method=r.request().method();return r.fulfill(method==='OPTIONS'?{status:204,headers}:{status:method==='POST'?202:200,headers,json:method==='POST'?{lookup:'a'.repeat(32)}:{state:'ready',bundle:{site,house:null}}});});
  if(process.env.QA_STAGE_EDITOR)await page.route('**/index.html?*',r=>r.fulfill({path:process.env.QA_STAGE_EDITOR,contentType:'text/html'}));
  await page.goto(url('?qa-lot'));const g=id=>page.locator('#lot-'+id),cv=g('viewport').locator('canvas');
  await page.locator('#scene-address').fill('123 Test Study St');await press('#scene-form button[type=submit]');await page.locator('#lot-preview[data-ready=true]').waitFor();await press('#lot-propose');
  await g('choices').getByRole('button',{name:'Stack House',exact:true}).click();await press('#lot-return');
  const read=()=>cv.evaluate(c=>c.qaPointWords());const amount=()=>g('project-total').textContent();const compare=()=>g('choices').getByRole('row',{name:/Priced project estimate/}).textContent();
  const field=g('refine-text');const submit=async value=>{await field.fill(value);await press('#lot-refine-preview');};
  const tap=async uv=>{await cv.scrollIntoViewIfNeeded();const r=await cv.boundingBox();const [x,y]=[r.x+r.width*uv[0],r.y+r.height*uv[1]];assert.ok(await page.evaluate(([x,y])=>document.elementFromPoint(x,y)?.matches('#lot-viewport canvas'),[x,y]),'Tap occluded');await point([x,y]);};
  const baseline=await amount(),row=await compare();
  const open=async()=>{if(await g('refine-open').isVisible())await press('#lot-refine-open');};
  // Use the visible surroundings view for land edits, then actual ray hits on the canvas.
  await press('#lot-context-view');await open();await tap((await read()).points[0]);assert.match(await g('refine-target').innerText(),/Lot spot/);
  await submit('make this amazing');assert.match(await g('refine-status').innerText(),/I can change/);assert.equal(await field.inputValue(),'make this amazing');assert.equal(await g('refine-apply').isVisible(),false);const before=await read();await submit('put a pool here');assert.match(await g('refine-status').innerText(),/Preview: 12 × 24 ft pool.*Not applied/);assert.equal(await amount(),baseline);assert.equal(await compare(),row);assert.match(await g('budget-decision').innerText(),/Preview \$/);
  const fits=await page.evaluate(()=>['lot-refine-apply','lot-refine-discard'].every(id=>{const r=document.getElementById(id).getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight;}));assert.ok(fits,'Both preview decisions must fit on screen');
  const preview=await read();assert.deepEqual(preview.camera,before.camera);assert.equal(Object.keys(preview.features).length,1);assert.ok(Object.values(preview.features)[0].some(f=>f.water));await shot('pool-preview');
  await press('#lot-refine-discard');assert.deepEqual((await read()).features,{});assert.equal(await amount(),baseline);
  await press('#lot-refine-preview');await press('#lot-refine-apply');assert.notEqual(await amount(),baseline);assert.notEqual(await compare(),row);assert.deepEqual(Object.keys((await read()).features),Object.keys(preview.features));await shot('pool-applied');
  await press('#lot-refine-undo');assert.equal(await amount(),baseline);assert.equal(await compare(),row);assert.deepEqual((await read()).features,{});
  for(const [sentence,role,index] of [['add a patio here','patio',0],['build a deck here','deck',1]]){
   await open();await tap((await read()).points[index]);await submit(sentence);assert.match(await g('refine-status').innerText(),new RegExp('Preview:.*'+role));await shot(role+'-preview');await press('#lot-refine-apply');assert.notEqual(await amount(),baseline);const added=await read();const item=Object.values(added.features)[0].find(f=>f.role===role);assert.ok(item);await shot(role+'-applied');
   await open();await tap(Object.values((await read()).features)[0][0].screen);assert.match(await g('refine-target').innerText(),new RegExp(role,'i'));await submit('remove this');assert.match(await g('refine-status').innerText(),/Preview: Remove/);assert.deepEqual((await read()).features,{});await shot(role+'-remove-preview');await press('#lot-refine-apply');assert.equal(await amount(),baseline);assert.ok(await page.evaluate(()=>['lot-refine-undo','lot-keep'].every(id=>{const e=document.getElementById(id),r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight&&r.height>=44&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));})),'Undo and browser-local Keep must fit after removing '+role);await shot(role+'-removed');await press('#lot-refine-undo');assert.notEqual(await amount(),baseline);await press('#lot-refine-undo');assert.equal(await amount(),baseline);
  }
  await open();await tap((await read()).points[3]);await submit('put a 40 x 50 pool here');assert.match(await g('fit-message').innerText(),/No (pool fit|modeled pool fit)/);assert.equal(await field.inputValue(),'put a 40 x 50 pool here');assert.equal(await g('refine-apply').isVisible(),false);await shot('fit-refusal');await submit('put a pool here');assert.match(await g('refine-status').innerText(),/Moved .* to fit/);assert.equal(await amount(),baseline);await shot('pool-auto-fit');await press('#lot-refine-discard');
  await press('#lot-refine-close');await press('#lot-reset');await open();
  let picked=false;for(const w of Object.values((await read()).windows).filter(w=>w.maxWidth>w.width*1.05&&w.screen.every(v=>v>.05&&v<.95))){try{await tap(w.screen);}catch{continue;}if(/Window ·/.test(await g('refine-target').innerText())){picked=true;break;}}
  assert.ok(picked,'No individual window selected');const prior=await read();await submit('make this window bigger');assert.match(await g('refine-status').innerText(),/Preview: Window/);const changed=await read();assert.deepEqual(changed.camera,prior.camera);const changedIds=Object.keys(prior.windows).filter(id=>prior.windows[id].width!==changed.windows[id].width);assert.equal(changedIds.length,1);assert.equal(await amount(),baseline);await shot('window-preview');await press('#lot-refine-apply');assert.notEqual(await amount(),baseline);await shot('window-applied');
  await press('#lot-keep');await page.goto(page.url()+'&qa-lot');await page.locator('#lot-preview[data-ready=true]').waitFor();await g('refine-undo').waitFor();assert.equal((await read()).windows[changedIds[0]].width,changed.windows[changedIds[0]].width);await press('#lot-refine-undo');assert.equal(await amount(),baseline);assert.equal(await compare(),row);assert.equal((await read()).windows[changedIds[0]].width,prior.windows[changedIds[0]].width);
  console.log(`PASS ${device}: five operations, checked auto-fit and no-fit, visible pending price, apply/discard, exact budget and geometry undo, saved reopen`);
 });}
})().catch(e=>{console.error(e);process.exitCode=1;});