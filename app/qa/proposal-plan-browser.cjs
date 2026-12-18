const assert=require('node:assert/strict');
const {withStudio}=require('./gate/harness.cjs');
(async()=>{
 const fixture=require('./budget-fixtures/1208.json'); const {site}=fixture.bundle;
 for(const device of ['desktop','phone'])await withStudio(device,async({page,url,press,shot})=>{
  await page.route('https://api.designease.org/house3d-api/scene**',r=>{const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'POST,GET,OPTIONS'},method=r.request().method();return r.fulfill(method==='OPTIONS'?{status:204,headers}:{status:method==='POST'?202:200,headers,json:method==='POST'?{lookup:'a'.repeat(32)}:{state:'ready',bundle:{site,house:null}}});});
  if(process.env.QA_STAGE_EDITOR)await page.route('**/index.html?*',r=>r.fulfill({path:process.env.QA_STAGE_EDITOR,contentType:'text/html'}));
  await page.goto(url('?qa-lot'));const g=id=>page.locator('#lot-'+id);
  await page.locator('#scene-address').fill('123 Test Study St');await press('#scene-form button[type=submit]');await page.locator('#lot-preview[data-ready=true]').waitFor();await press('#lot-propose');
  await g('choices').getByRole('button',{name:'Stack House',exact:true}).click();await press('#lot-return');
  await press('#lot-plan-open');const svg=g('plan-svg');await svg.waitFor();
  const kitchen=()=>svg.locator('[data-room]').filter({has:page.locator('title',{hasText:'Kitchen'})});
  const rect=()=>kitchen().locator('rect').first().getAttribute('height');
  const hit=async id=>assert.ok(await g(id).evaluate(e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=Math.min(innerHeight,visualViewport.height)&&r.height>=44&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));}),id+' is not fully tappable');
  const headline=async(phase=false)=>{
   if(device!=='phone')return;
   for(const [width,height] of phase?[[390,844]]:[[375,667],[390,844]]){
    if(page.viewportSize().width!==width||page.viewportSize().height!==height)await page.setViewportSize({width,height});
    const b=g('budget-toggle');await b.scrollIntoViewIfNeeded();
    const fit=await b.evaluate(e=>{const r=document.createRange();r.selectNodeContents(e);const b=e.getBoundingClientRect();return [...r.getClientRects()].every(x=>x.left>=b.left&&x.right<=Math.min(b.right,innerWidth)-14);});
    assert.ok(fit,`Estimate headline clips at ${width}x${height}`);
    assert.match(await b.innerText(),/^House: .*\nProject estimate: /);
   }
  };
  const original=await rect(),budget=await g('project-total').textContent();await headline();await shot('plan');
  await kitchen()[device==='phone'?'tap':'click']();assert.match(await g('refine-target').innerText(),/Kitchen/);await g('refine-text').fill('make this bigger');await press('#lot-refine-preview');assert.match(await g('refine-status').innerText(),/Preview: Resize Kitchen/);assert.notEqual(await rect(),original);assert.equal(await g('project-total').textContent(),budget);await headline(true);await hit('refine-apply');await hit('refine-discard');await shot('plan-preview');
  await press('#lot-refine-discard');assert.equal(await rect(),original);await g('refine-text').fill('make this incredible');await press('#lot-refine-preview');assert.match(await g('refine-status').innerText(),/Try/);assert.equal(await g('refine-text').inputValue(),'make this incredible');
  await g('refine-text').fill('make this bigger');await press('#lot-refine-preview');await press('#lot-refine-apply');assert.notEqual(await rect(),original);await headline(true);await shot('plan-applied');
  await press('#lot-keep');await page.goto(page.url()+'&qa-lot');await page.locator('#lot-preview[data-ready=true]').waitFor();await press('#lot-plan-open');assert.notEqual(await rect(),original);await press('#lot-refine-undo');assert.equal(await rect(),original);assert.equal(await g('project-total').textContent(),budget);await press('#lot-plan-level-next');assert.match(await svg.textContent(),/Family room/);await press('#lot-photo-model');assert.ok(await g('viewport').locator('canvas').isVisible());
  console.log('PASS '+device+' proposal plan edit/preview/discard/keep/reopen/undo/level');
 });
})().catch(e=>{console.error(e);process.exitCode=1;});
