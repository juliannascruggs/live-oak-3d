const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFile} = require('node:fs/promises');
const path = require('node:path');
const {PNG} = require('pngjs');
const {withStudio,uxAuditPath} = require('./harness.cjs');
const scene = '?scene=900-w-live-oak-st&qa';
const available = ['ace','materials','add','floor-studio','shop','estimate','deck','yard','files','bloom','cabinets','history-panel'];
const text = (page, s) => s==='#budget-total'?page.locator(s).textContent():page.locator(s).innerText();
const waitText = (page,s,part) => page.waitForFunction(([sel,w])=>document.querySelector(sel)?.innerText.includes(w),[s,part]);
const previewCopy = 'Bloom preview · not priced · not in total';
async function checkPreviewCopy(page) {
  assert(await page.locator('#budget-preview').isVisible(), 'Bloom preview disclosure is not visible');
  assert.equal(await text(page,'#budget-preview'), previewCopy, 'Bloom preview must say that it is not in the total');
}

for (const device of ['desktop','ipad','phone']) {
  test(`entry and tools: ${device}`, {timeout:150_000}, () => withStudio(device, async ({page,url,press,shown,ready,checkText,shot,simulated}) => {
    await page.goto(url());
    await shown('#scene-selector');
    assert.match(await text(page,'#scene-selector'),/Design on an Austin lot[\s\S]*Saved scenes[\s\S]*Example/);
    if(device==='desktop') {
      await page.locator('#scene-address').fill('No street number');
      await press('#scene-form button[type=submit]');
      await waitText(page,'#scene-status','Enter an Austin street number');
      await page.locator('#scene-address').fill('999999 Gate Fixture Way');
      await press('#scene-form button[type=submit]');
      await waitText(page,'#scene-status','Lot data is temporarily unavailable.');
      assert.equal(await page.locator('#scene-address').inputValue(),'999999 Gate Fixture Way');
      assert.equal(simulated.filter(x=>x==='scene service offline').length,1);
    }
    const start=performance.now();
    await press('#scene-list a[href*="scene=900-w-live-oak-st"]');
    await ready();
    assert.match(await text(page,'h1'),/Live Oak/);
    const elapsed=performance.now()-start;
    // Measure actual frame delivery with continuous orbit during the sample.
    if (device==='desktop') {
      const r=await page.locator('#viewport canvas').boundingBox();
      await page.mouse.move(r.x+r.width*.45,r.y+r.height*.5); await page.mouse.down();
    }
    const sample=page.evaluate(() => new Promise(resolve=>{
      const start=performance.now(); let frames=0;
      const next=now=>{if(now-start>=1200)resolve(frames*1000/(now-start));else{frames++;requestAnimationFrame(next);}};
      requestAnimationFrame(next);
    }));
    if(device==='desktop') {
      const r=await page.locator('#viewport canvas').boundingBox();
      await page.mouse.move(r.x+r.width*.55,r.y+r.height*.52,{steps:16});await page.mouse.up();
    }
    const fps=await sample;
    console.log(`${device}: click to ready ${Math.round(elapsed)} ms, ${fps.toFixed(1)} browser frames/s`);
    // Headless software GPU frame rates are diagnostic, not an iPad FPS claim.
    assert(fps>0,'No browser frames delivered');
    await press('#ground'); assert.equal(await page.locator('#ground').getAttribute('aria-pressed'),'true');
    await press('#walk'); assert.equal(await page.locator('#walk').getAttribute('aria-pressed'),'true');
    if(device!=='desktop') for(const s of ['#walk-look','#joystick']) await shown(s);
    await press('#orbit');
    const tabs=await page.locator('nav [data-tab]:not([hidden])').evaluateAll(xs=>xs.map(x=>x.dataset.tab));
    for(const tab of available) assert(tabs.includes(tab),`Lost tool: ${tab}`);
    for(const tab of tabs) {
      await press(`nav [data-tab="${tab}"]`); await shown(`#${tab}`); await checkText();
      const label=await text(page,`#${tab}`);
      assert(label.trim() && !/could not load|failed to load/i.test(label),`Empty or broken ${tab} panel`);
    }
    await press('[data-tab=materials]');
    await checkBudgetEdge(page);
    await shot('editor');
    const src=await readFile(uxAuditPath,'utf8');
    const script=src.split('AUDIT_JS = r"""')[1]?.split('"""')[0];
    assert(script,'Could not load the shared ux_audit.py measurements');
    // The general auditor does not clip rectangles to the inner scrollport.
    // Measure the house-first layout at its scroll origin; checkBudgetEdge
    // separately exercises the budget with the workspace scrolled.
    if(device==='phone')await page.locator('.workspace').evaluate(e=>{e.scrollTop=0;});
    const ux=await page.evaluate(script);
    console.log(`${device} ux_audit: ${JSON.stringify({tapBelow44:ux.tap.length,textBelow16:ux.small.length,textBelow12:ux.tiny.length,contrast:ux.contrast.length,overlap:ux.overlap.length,filled:ux.primaries.length,width:ux.docW,viewport:ux.vw,tapExamples:ux.tap,tiny:ux.tiny,filledExamples:ux.primaries,contrastExamples:ux.contrast.slice(0,3)})}`);
    const issues=[];
    if(elapsed>12000)issues.push('click-to-ready exceeded 12 s');
    if(device!=='desktop'&&fps<30)issues.push('WebKit frame sample below 30 fps');
    if(device!=='desktop'&&ux.tap.length)issues.push(`${ux.tap.length} targets below 44px`);
    if(device!=='desktop'&&ux.tiny.length)issues.push(`${ux.tiny.length} text runs below 12px`);
    if(ux.contrast.length)issues.push(`${ux.contrast.length} contrast flags`);
    if(ux.overlap.length)issues.push(`${ux.overlap.length} overlaps: ${JSON.stringify(ux.overlap)}`);
    // The generic fill heuristic also counts the approved camera/floor state
    // indicators. They aren't calls to action; keep them in every other audit.
    const viewStates=await page.locator('.viewtop .seg button[aria-pressed=true]:visible').allInnerTexts();
    const filledActions=[...ux.primaries];
    for(const label of viewStates){
      const i=filledActions.indexOf(label.trim());
      if(i!==-1)filledActions.splice(i,1);
    }
    if(filledActions.length>2)issues.push(`${filledActions.length} filled actions: ${filledActions.join(', ')}`);
    if(ux.docW>ux.vw+1)issues.push('sideways overflow');
    assert.deepEqual(issues,[],'UI measurements failed (review heuristic flags against screenshot)');
  }));
}

async function open(h, deep=scene) { await h.page.goto(h.url(deep)); await h.ready(); }

test('Desktop journeys use native WebGL on Apple Silicon', {timeout:60_000, skip:process.platform!=='darwin'||process.arch!=='arm64'}, ()=>withStudio('desktop',async h=>{
  await open(h);
  const cdp=await h.page.context().browser().newBrowserCDPSession();
  try {
    const {gpu}=await cdp.send('SystemInfo.getInfo');
    assert.match(gpu.auxAttributes.glRenderer,/ANGLE Metal Renderer: Apple/i,'Desktop journeys must not run through CPU SwiftShader on Apple Silicon');
  } finally {await cdp.detach();}
}));

// Only foreground UI participates. A scrollable table/idea rail is allowed to
// extend its contents; check its visible wrapper or a specifically revealed item.
async function checkLayout(page, required = []) {
  const issues = await page.evaluate(required => {
    const budget = document.querySelector('.budget-bar');
    if (document.querySelector('#pt-bloom-unplaced').hidden) required.unshift('#running-budget','#budget-summary');
    const bar = budget.getBoundingClientRect();
    const visible = e => e.getClientRects().length>0 && getComputedStyle(e).visibility==='visible';
    const overlaps = (a,b) => Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 &&
      Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1;
    const name = e => e.id || e.dataset.tab || e.getAttribute('aria-label') || e.textContent.trim().slice(0,40);
    const results = [];
    for (const e of document.querySelectorAll('header, #view, aside, button, input, select, textarea, a[href], summary, footer')) {
      if (budget.contains(e) || !visible(e)) continue;
      const r=e.getBoundingClientRect();
      // The phone workspace deliberately scrolls behind its own clipped edge,
      // not under the budget. Ignore items outside that scrollport.
      const workspace=e.closest('.workspace');
      const w=workspace?.getBoundingClientRect();
      const box=w ? {left:Math.max(r.left,w.left),right:Math.min(r.right,w.right),top:Math.max(r.top,w.top),bottom:Math.min(r.bottom,w.bottom)} : r;
      if (overlaps(bar,box)) results.push(`Budget overlap: ${name(e)}`);
    }
    for (const selector of required) {
      const e = document.querySelector(selector);
      if (!e || !visible(e)) { results.push(`Missing: ${selector}`); continue; }
      const r = e.getBoundingClientRect();
      const fits = (a,b) => a.left>=b.left-1 && a.top>=b.top-1 && a.right<=b.right+1 && a.bottom<=b.bottom+1;
      const viewport = {left:0,top:0,right:innerWidth,bottom:innerHeight};
      let clip = !fits(r,viewport) || r.width<=0 || r.height<=0;
      for (let p=e.parentElement; p && !clip; p=p.parentElement) {
        const s=getComputedStyle(p), b=p.getBoundingClientRect();
        const x=b.left+p.clientLeft,y=b.top+p.clientTop;
        if (s.overflowX!=='visible' && (r.left<x-1 || r.right>x+p.clientWidth+1)) clip=true;
        if (s.overflowY!=='visible' && (r.top<y-1 || r.bottom>y+p.clientHeight+1)) clip=true;
      }
      if (clip || e.scrollWidth>e.clientWidth+1 || e.scrollHeight>e.clientHeight+1) results.push(`Clipped: ${selector}`);
      if (selector==='#running-budget' && (r.height<44 || !e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))) results.push('Budget is covered or too small');
    }
    return results;
  }, required);
  assert.deepEqual(issues, [], 'Budget or editor layout failed (foreground bounds)');
}

async function checkPhoneCameraHud(page) {
  const viewport = page.viewportSize();
  try {
    for (const size of [viewport,{width:375,height:667}]) {
      await page.setViewportSize(size);
      await checkLayout(page,['#reset','#view-hint']);
      assert(await page.locator('#reset').evaluate(e=>{
        const r=e.getBoundingClientRect();
        return r.height>=44&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
      }),`Reset view must be tappable at ${size.width}×${size.height}`);
    }
  } finally { await page.setViewportSize(viewport); }
}

async function checkBudgetEdge(page) {
  const issues = await page.evaluate(() => {
    const bar = document.querySelector('.budget-bar');
    const budget = bar.getBoundingClientRect();
    const visible = [];
    for (const element of document.querySelectorAll('main *')) {
      if (bar.contains(element) || element.contains(bar) || !element.checkVisibility() || getComputedStyle(element).visibility !== 'visible') continue;
      const box = element.getBoundingClientRect();
      if (box.width === 0 || box.height === 0) continue;
      let {left, right, top, bottom} = box;
      for (let parent = element.parentElement; parent; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        const bounds = parent.getBoundingClientRect();
        const x = bounds.left + parent.clientLeft, y = bounds.top + parent.clientTop;
        if (style.overflowX !== 'visible') { left = Math.max(left, x); right = Math.min(right, x + parent.clientWidth); }
        if (style.overflowY !== 'visible') { top = Math.max(top, y); bottom = Math.min(bottom, y + parent.clientHeight); }
      }
      if (right <= left || bottom <= top) continue;
      const across = Math.min(right, budget.right) - Math.max(left, budget.left) > 0.5;
      const overlap = Math.min(bottom, budget.bottom) - Math.max(top, budget.top) > 0.5;
      // A scrollport clips its children correctly but can still leave a
      // fragment of the colored Bloom tip touching the bottom of the bar.
      const tipFragment = element.id === 'bl-step' && box.top < budget.bottom - 0.5 && top <= budget.bottom + 0.5;
      if (across && (overlap || tipFragment)) visible.push(`${element.id || element.tagName}: ${box.top.toFixed(1)}–${box.bottom.toFixed(1)} (budget ends at ${budget.bottom.toFixed(1)})`);
    }
    return visible;
  });
  assert.deepEqual(issues, [], 'Visible editor content crosses the budget edge');
}

async function checkMoney(page, expected) {
  const amount = page.locator('#budget-total');
  assert(await amount.isVisible(), 'Running dollar subtotal is not visible');
  const value = await amount.innerText();
  assert.match(value, /^\$[\d,]+(?:\.\d{2})?(?: so far)?$/, 'Running subtotal must be a dollar figure, not status text');
  assert.equal(value,expected);
}
async function floorPoint(page) {
  const canvas=page.locator('#viewport canvas'); await canvas.scrollIntoViewIfNeeded();
  return page.evaluate(()=>{
    const c=document.querySelector('#viewport canvas'),r=c.getBoundingClientRect();
    for(let fy=.4;fy<.82;fy+=.03) for(let fx=.22;fx<.77;fx+=.03){
      const x=r.x+r.width*fx,y=r.y+r.height*fy;
      if(document.elementFromPoint(x,y)!==c)continue;
      const h=qaHit(x,y);if(h?.normal[1]>.9&&h.name==='Floor slab')return [x,y];
    }return null;
  });
}

for (const device of ['desktop','ipad','phone']) {
  test(`Bloom first gesture and ideas: ${device}`,{timeout:100_000},()=>withStudio(device,async h=>{
    const {page,press,shown,point,shot}=h;
    await open(h); await press('#ground'); await press('[data-tab=bloom]');
    await page.evaluate(()=>qaEditView([10,25,5],[18,0,-15]));
    const hit=await floorPoint(page);assert(hit,'No uncovered floor target available for first gesture');
    await point(hit); await shown('#bl-go');
    assert.equal(await page.evaluate(()=>qaBloom().step),'ready');
    await press('#bl-go');
    await shown('#bl-strip').catch(()=>assert.fail('Bloom it did not open the Ideas strip after the first tap'));
    await page.waitForFunction(()=>qaBloom().ideas.length===3&&qaBloom().ideas.every(x=>x.state==='done'),null,{timeout:45000});
    await shown('#budget-preview');
    if (device==='phone') await page.locator('#bloom').evaluate(e=>e.scrollIntoView({block:'start'}));
    await checkLayout(page,['#budget-preview','#bl-prev','#bl-title','#bl-next',...(device==='phone'?['#bl-style']:[])]);
    await shot('bloom-preview');
    await press('#bl-tell-ace');await shot('point-bloom-whole');await press('#pt-close');
    const previewChecks = await Promise.allSettled([
      checkBudgetEdge(page),
      checkPreviewCopy(page),
    ]);
    assert.deepEqual(previewChecks.flatMap(r=>r.status==='rejected'?[r.reason.message]:[]),[],'Bloom preview budget checks');
    await press('#bl-strip > :nth-child(2)');
    await waitText(page,'#bl-title','Idea 2');
    await checkMoney(page,'$0');
    await checkPreviewCopy(page);
    if(device==='phone') {
      assert(await page.evaluate(()=>{
        const piece=qaBloomPiece();const r=document.querySelector('#viewport canvas').getBoundingClientRect();
        const bar=document.querySelector('#running-budget').getBoundingClientRect();
        const x=r.x+r.width/2,y=r.y+r.height/2;
        return piece?.visible&&piece.parent?.visible&&y>=bar.bottom&&y<innerHeight&&document.elementFromPoint(x,y)?.matches('canvas');
      }),'In-room Bloom still offscreen after picking an idea');
      await press('#bl-see-room');
    }
    await shot('bloom');
    console.log(`${device}: first surface gesture → Bloom it → picked Idea 2`);
  }));
}

for (const device of ['desktop','ipad','phone']) {
  test(`Running budget: ${device}`, {timeout:100_000},()=>withStudio(device,async h=>{
    const {page,press,shown,shot}=h;
    const budget=page.locator('#running-budget');
    async function check(part) {
      assert(await budget.isVisible(),'Running budget missing or hidden');
      await waitText(page,'#running-budget',part);
      await checkLayout(page);
    }
    await open(h);
    // Report independent defects in the same run instead of masking layout with the money failure.
    const initial = await Promise.allSettled([checkMoney(page,'$0'),checkLayout(page,['#orbit','#reset','#tool-toggle'])]);
    assert.deepEqual(initial.flatMap(r=>r.status==='rejected'?[r.reason.message]:[]),[]);
    await shot('budget-load');
    for (const tab of ['bloom','shop','floor-studio','add']) {
      await press(`[data-tab=${tab}]`);await checkMoney(page,'$0');await checkLayout(page);
    }
    await page.locator('#object-type').selectOption('furniture');
    await page.locator('#object-label').fill('Gate fixture chair');await press('#object-form button');
    await check('1 item not priced yet');
    assert.equal(await page.locator('#budget-total').isVisible(),false,'No misleading $0 when all items are unpriced');
    await press('#running-budget');assert.equal(await page.evaluate(()=>document.activeElement.id),'estimate-heading');
    await shown('#estimate-totals');
    const row=page.locator('#estimate-table tr').filter({hasText:'Gate fixture chair'});
    const quote=async (field,v)=>{const input=row.locator(`[data-cost=${field}]`);await input.fill(v);await input.press('Tab');};
    await quote('price','80');await checkMoney(page,'$86.60');await check('1 item not priced yet');
    await quote('rate','25');await checkMoney(page,'$111.60');await check('+$25.00'); // 80 + 8.25% materials tax + 25 labor
    assert.match(await text(page,'#estimate-totals'),/Known subtotal \$111\.60/);
    await page.locator('#estimate-heading').evaluate(e=>e.scrollIntoView({block:'start'}));
    await checkLayout(page,['#estimate-heading','#estimate-totals','#budget-delta']);
    await shot('budget-estimate');
    await press('[data-tab=history-panel]');
    await press('#history-list button:has-text("Updated estimate pricing") >> nth=0');
    await check('$86.60');await check('1 item not priced yet');
    await press('#history-list button:has-text("Updated estimate pricing") >> nth=1');
    await check('$111.60');
    await page.reload();await h.ready();await check('$111.60');await check('+$25.00');
    await press('[data-tab=history-panel]');await press('#history-list button:has-text("Starting design")');
    await checkMoney(page,'$0');
  }));
}

async function footerCollisions(page){
 return page.evaluate(()=>{
  const footer=document.getElementById('status'), f=footer.getBoundingClientRect();
  if(!f.height||f.top>=innerHeight||f.bottom<=0)return [];
  return [...document.querySelectorAll('aside :is(button,select,input,textarea,a[href],summary,[tabindex])')]
   .filter(e=>!footer.contains(e)&&e.getClientRects().length&&getComputedStyle(e).visibility==='visible')
   .filter(e=>{const r=e.getBoundingClientRect();return r.left<f.right&&r.right>f.left&&r.top<f.bottom&&r.bottom>f.top;})
   .map(e=>e.id||e.textContent.trim());
 });
}

test('Point + talk sidebar footer clearance', {timeout:100_000},()=>withStudio('desktop',async h=>{
 const {page}=h;
 await open(h);
 const failures=[];
 for(const [width,height] of [[1440,900],[1280,800]]){
  await page.setViewportSize({width,height});
  await page.locator('.panels').evaluate(e=>e.scrollTop=0);
  failures.push(...await footerCollisions(page));
  // Reproduce the reviewed scroll position: the placed-object dropdown is
  // visible with the top of Rotate/Delete at the lower edge of the scrollport.
  await page.locator('.panels').evaluate(p=>{
   p.scrollTop+=document.getElementById('rotate').getBoundingClientRect().top-p.getBoundingClientRect().bottom+8;
  });
  failures.push(...await footerCollisions(page));
  await page.locator('#status').evaluate(e=>e.scrollIntoView({block:'end',behavior:'instant'}));
  failures.push(...await footerCollisions(page));
  assert(await page.locator('#status').evaluate(e=>{const r=e.getBoundingClientRect();return r.height>0&&r.top>=0&&r.bottom<=innerHeight+1;}),'Footer must be reachable');
 }
 assert.deepEqual(failures,[],'Sidebar controls must not extend behind the visible footer');
}));

for (const device of ['desktop','ipad','phone']) {
 test(`Point + talk finish: ${device}`, {timeout:100_000},()=>withStudio(device,async h=>{
  const {page,press,point,shown,shot}=h;
  await page.context().addInitScript(()=>{
   window.SpeechRecognition=class {
    start(){window.deliverTestTranscript=text=>this.onresult?.({results:[[{transcript:text}]]});}
    stop(){this.onend?.();} abort(){}
   };
  });
  await open(h); await press('#ground');
  await page.evaluate(()=>qaEditView([19.2,9,-4],[19.2,2.5,-14]));
  const hit=await page.evaluate(()=>qaProject(18.7,3.045,-13.4));
  assert.equal(await page.evaluate(p=>qaHit(...p)?.name,hit),'Island counter');
  await point(hit); await waitText(page,'#selection-label','Kitchen island');
  await press('#point-talk-open'); await waitText(page,'#pt-targets','Kitchen island');
  await shot('point-selected');
  const pose=await page.evaluate(()=>qaCamera());
  const model=await page.evaluate(()=>qaDesign());
  const material=()=>page.evaluate(()=>qaScene.getObjectByName('Island counter').material.name);
  const originalMaterial=await material();
  await page.locator('#pt-input').fill('make this walnut'); await press('#pt-preview');
  await waitText(page,'#pt-summary','Walnut');
  assert.deepEqual(await page.evaluate(()=>qaDesign()),model,'Preview changed committed model');
  const review=await page.evaluate(()=>{
   const panel=document.querySelector('#point-talk'), input=document.querySelector('#pt-input');
   const t=document.querySelector('#selected-panel').getBoundingClientRect(),
    c=document.querySelector('#viewport canvas').getBoundingClientRect();
   return {draft:input.value,editable:!!input.getClientRects().length&&!input.readOnly&&panel.contains(input),
    visibleEntries:[...document.querySelectorAll('button')].filter(b=>b.textContent.trim()==='Tell Ace'&&!b.disabled&&b.checkVisibility({visibilityProperty:true})).length,
    overlap:t.left<c.right&&t.right>c.left&&t.top<c.bottom&&t.bottom>c.top,
    cost:document.querySelector('#pt-cost').textContent};
  });
  const failures=await page.evaluate(()=>{
   const $=id=>document.getElementById(id), visible=id=>!!$(id)?.getClientRects().length;
   const failures=[];
   if(!visible('pt-view-state')||$('pt-view-state').textContent!=='Unapplied preview'||!visible('pt-compare'))failures.push('Scene must explicitly show unapplied preview and allow comparison');
   if($('pt-preview').textContent!=='Update preview')failures.push('Composer still says Preview during review');
   const cost=$('pt-cost'),apply=$('pt-apply'),a=apply.getBoundingClientRect(),c=cost.getBoundingClientRect();
   if(!/^Price unknown — you can apply this edit; unpriced items aren’t in the estimate\.$/.test(cost.textContent)||apply.textContent!=='Apply change')failures.push('Unknown price and subtotal exclusion must be explicit next to Apply');
   if(visible('pt-close')||visible('pt-clear')||$('pt-cancel').textContent!=='Discard preview')failures.push('Preview must have one clear discard action');
   if(!visible('pt-sidebar')||visible('surface-scope')||document.querySelector('nav [aria-pressed=true]:not([data-tab=ace])'))failures.push('Tell Ace summary must replace Materials and be the only active sidebar tool');
   if(![...document.querySelectorAll('#selected-panel button:not([hidden])')].filter(b=>b.getClientRects().length).every(b=>b.disabled))failures.push('Selection tools must be disabled during preview');
   return failures;
  });
  if(!review.editable||review.draft!=='make this walnut') failures.push('Request must stay visible and editable');
  if(!/price unknown/i.test(review.cost)||review.cost.includes('$0.00')) failures.push('Unpriced edit must not read as $0.00');
  if(review.visibleEntries!==1) failures.push('Only one enabled Tell Ace entry');
  if(review.overlap) failures.push('Fallback toolbar must clear the canvas and therefore the projected selection');
  failures.push(...await page.evaluate(()=>{
   const $=id=>document.getElementById(id), r=id=>$(id).getBoundingClientRect(), errors=[];
   const badge=r('pt-view-state'), panel=r('point-talk');
   if(!$('point-talk').contains($('pt-view-state'))||!badge.width||badge.left<panel.left||badge.right>Math.min(panel.right,innerWidth)||badge.top<Math.max(0,panel.top)||badge.bottom>Math.min(panel.bottom,innerHeight))errors.push('Preview status must be fully visible inside the review panel');
   const [discard,cost,apply]=['pt-cancel','pt-cost','pt-apply'].map(r);
   if(cost.bottom>discard.top||discard.right>apply.left||Math.abs(discard.top-apply.top)>4)errors.push('Decision actions must stay together with price beside them or immediately above on phone');
   return errors;
  }));
  if(await material()===originalMaterial||await material()!=='Walnut')failures.push('Preview must change the island counter material to Walnut before Apply');
  if(device==='phone'){
   const visibleCounter=await page.evaluate(()=>{
    const c=document.querySelector('#viewport canvas').getBoundingClientRect();
    const w=document.querySelector('.workspace').getBoundingClientRect();
    const bottom=Math.min(c.bottom,w.bottom,innerHeight);
    let count=0;
    for(let y=Math.max(c.top,w.top,0)+4;y<bottom;y+=8)for(let x=c.left+4;x<c.right;x+=8){
     if(document.elementFromPoint(x,y)?.tagName==='CANVAS'&&qaHit(x,y)?.name==='Island counter')count++;
    }
    return count;
   });
   if(visibleCounter<8)failures.push(`Walnut counter needs visible, unobstructed surface area on phone (got ${visibleCounter} samples)`);
  }
  assert.deepEqual(failures,[]);
  await checkLayout(page,['#pt-input','#pt-view-state','#pt-cost','#pt-apply','#pt-cancel','#pt-targets']);
  assert.equal(await page.locator('#selected-panel').isVisible(),false,'Pending preview must leave room for the canvas');
  assert(await page.locator('#pt-preview').isVisible(),'Update preview must be visible when the request is unchanged');
  assert(await page.locator('#pt-preview').isDisabled(),'Unchanged request must not regenerate the preview');
  await waitText(page,'#pt-draft-hint','Edit the request to update');
  await waitText(page,'.pt-remove','Deselect & clear request');
  await waitText(page,'#pt-summary','Kitchen island countertop and base');
  assert.equal(await page.locator('#budget-total').isVisible(),false,'Do not show a $0 subtotal beside an unpriced preview');
  await checkLayout(page,['#pt-preview','#pt-compare']);
  if(device==='phone') await checkPhoneCameraHud(page);
  await shot('point-preview');
  await page.locator('#pt-input').fill('make this sage');
  assert(await page.locator('#pt-preview').isVisible()&&await page.locator('#pt-preview').isEnabled());
  assert(await page.locator('#pt-apply').isDisabled(),'Editing the request must prevent applying the old preview');
   await press('#pt-preview');await waitText(page,'#pt-summary','Sage');
   await press('#pt-before');assert.equal(await page.locator('#pt-before').getAttribute('aria-pressed'),'true');
   await press('#pt-compare');assert.equal(await page.locator('#pt-compare').getAttribute('aria-pressed'),'true');
  await page.locator('#pt-input').fill('make this walnut'); await press('#pt-preview');
  await press('#pt-cancel'); assert.deepEqual(await page.evaluate(()=>qaDesign()),model);
  assert.equal(await page.locator('#pt-input').inputValue(),'make this walnut');
  await waitText(page,'#pt-targets','Kitchen island');
  await page.locator('#pt-input').fill('make it bigger and better'); await press('#pt-preview');
  await waitText(page,'#pt-message','Try'); assert.deepEqual(await page.evaluate(()=>qaDesign()),model);
  await press('#pt-mic'); await waitText(page,'#pt-message','Listening');
  await page.evaluate(()=>deliverTestTranscript('make this walnut'));
  await press('#pt-mic'); await waitText(page,'#pt-message','Review what we heard');
  assert.equal(await page.locator('#pt-input').inputValue(),'make this walnut');
  assert.deepEqual(await page.evaluate(()=>qaDesign()),model,'Dictation applied an edit without confirmation');
  await press('#pt-preview'); await press('#pt-apply');
  await waitText(page,'#pt-status','Applied'); await waitText(page,'#budget-unpriced','1 item');
  const appliedIssues=await page.evaluate(()=>{
   const $=id=>document.getElementById(id), issues=[];
   if($('running-budget').innerText.includes('$0')||!$('budget-summary').innerText.startsWith('1 item not priced yet'))issues.push('Lead with missing pricing and do not display a zero subtotal for unpriced edits');
   if(!$('point-talk').firstElementChild.contains($('pt-status'))||$('pt-status').getBoundingClientRect().bottom>$('pt-input').getBoundingClientRect().top)issues.push('Applied receipt must be the top line above the composer');
   if($('pt-input').value||!$('pt-preview').disabled||$('pt-status').textContent!=='Applied: Kitchen island → Walnut'||$('pt-undo').textContent!=='Undo this change'||$('pt-close').textContent!=='Close panel')issues.push('Applied state must confirm the change and require a new request');
   const outlines=qaScene.getObjectByName('Selection highlight').children.filter(x=>x.userData.target);
   if(outlines.length!==1||outlines[0].isMesh)issues.push('Island must show one mesh-following edge highlight, not a tinted plane');
   if($('objects').getClientRects().length)issues.push('Tell Ace must not show the conflicting placed-object editor');
   return issues;
  });
  assert.deepEqual(appliedIssues,[]);
  await checkLayout(page,['#pt-status','#pt-undo','#pt-close']);
  await page.locator('#pt-input').fill('make this sage');
  assert(await page.locator('#pt-preview').isEnabled(),'New text must enable preview after Apply');
  await page.locator('#pt-input').fill('');
  assert(await page.locator('#pt-preview').isDisabled(),'Clearing a new draft must disable preview again');
  assert.deepEqual(await page.evaluate(()=>qaCamera()),pose,'Edit moved camera');
  assert.equal(await material(),'Walnut'); await shot('point-applied');
  await press('#pt-undo'); await waitText(page,'#pt-message','Undid');
  assert.notEqual(await material(),'Walnut'); assert.deepEqual(await page.evaluate(()=>qaDesign()),model);
  await shot('point-undone');
 }));
 test(`Point + talk Bloom: ${device}`, {timeout:100_000},()=>withStudio(device,async h=>{
  const {page,press,point,shown,shot}=h;
  await open(h); await press('#ground'); await press('[data-tab=bloom]');
  await page.locator('#viewport canvas').scrollIntoViewIfNeeded();
  await page.evaluate(()=>qaEditView([10,25,5],[18,0,-15]));
  const hit=await page.evaluate(()=>{const b=document.querySelector('canvas').getBoundingClientRect();for(let y=.45;y<.85;y+=.035)for(let x=.25;x<.75;x+=.035){const p=[b.x+b.width*x,b.y+b.height*y];if(qaHit(...p)?.name==='Floor slab'&&document.elementFromPoint(...p)?.tagName==='CANVAS')return p;}});
  assert(hit,'No clickable floor'); await point(hit);
  await press('#bl-go'); await page.waitForFunction(()=>qaBloom().ideas.length===3&&qaBloom().ideas.every(x=>x.state==='done'),null,{timeout:45000});
  const original=await page.evaluate(()=>qaBloom().ideas.map(i=>i.s));
  const roomBefore=await page.evaluate(()=>qaDesign());
  await shown('#bl-tray');
  const readable = async selectors => {
   const metrics = await page.evaluate(selectors=>selectors.map(sel=>{
    const e=document.querySelector(sel), style=getComputedStyle(e);
    const rgb=s=>s.match(/[\d.]+/g).map(Number);
    let bg=e;
    while(bg && getComputedStyle(bg).backgroundColor==='rgba(0, 0, 0, 0)') bg=bg.parentElement;
    const lum=s=>rgb(s).slice(0,3).reduce((n,v,i)=>{v/=255;return n+[.2126,.7152,.0722][i]*(v<=.04045?v/12.92:((v+.055)/1.055)**2.4);},0);
    const a=lum(style.color), b=lum(bg ? getComputedStyle(bg).backgroundColor : 'rgb(255,255,255)');
    return [sel,parseFloat(style.fontSize),(Math.max(a,b)+.05)/(Math.min(a,b)+.05)];
   }),selectors);
   for(const [sel,size,contrast] of metrics) assert(size>=13&&contrast>=4.5, `${sel}: ${size}px / ${contrast.toFixed(2)}:1`);
   console.log('Bloom text (px / contrast):',JSON.stringify(metrics));
  };
  await readable(['.bl-hint','#bl-strip-count','#bl-fine-tune','#bloom .hint']);
  await press('#bl-tell-ace');
  await readable(['#pt-draft-hint','#pt-form label','#pt-sidebar-empty']);
  const checkUnplaced=async()=>{
   await page.waitForFunction(()=>!!document.querySelector('#pt-bloom-unplaced').style.top);
   assert.equal(await text(page,'#pt-bloom-unplaced'),'Bloom preview only');
   assert.equal(await page.evaluate(()=>qaScene.getObjectByName('Bloom box').visible),false);
   await checkLayout(page,['#pt-bloom-unplaced']);
   const clear=await page.evaluate(()=>{
    const r=s=>document.querySelector(s).getBoundingClientRect();
    return r('.viewtop').height===0&&r('.viewbottom').height===0&&r('#view').bottom-r('#pt-bloom-unplaced').bottom>=60;
   });
   assert(clear,'Leave unobstructed canvas room for the whole palette preview');
  };
  await checkUnplaced();
  await waitText(page,'#pt-targets','Floral arrangement');
  assert.equal(await page.locator('#bl-tray').isVisible(),false,'Bloom paint toolbar must clear the selection during review');
  await page.locator('#pt-input').fill('make it coral and cream'); await press('#pt-preview');
  await waitText(page,'#pt-summary','coral and cream');
  await readable(['#pt-summary li','#pt-cost','#pt-discard-detail']);
  assert.equal(await page.locator('#pt-input:visible').inputValue(),'make it coral and cream');
  assert.equal(await text(page,'#pt-cost'),'Only this variation changes. Not included in the estimate.');
  assert.equal(await text(page,'#pt-apply'),'Apply to Bloom');
  const originalVisible=()=>page.evaluate(()=>qaBloomPiece().visible);
  assert.equal(await originalVisible(),false,'Proposed Bloom colors are not displayed');
  await press('#pt-before'); assert.equal(await originalVisible(),true,'Before must display the original Bloom');
  // Background generation may append ideas; compare only those that already existed.
  assert.deepEqual(await page.evaluate(n=>qaBloom().ideas.slice(0,n).map(i=>i.s),original.length),original);
  await press('#pt-compare'); assert.equal(await originalVisible(),false,'After must display the preview again');
  await checkUnplaced();
  await checkLayout(page,['#pt-compare','#pt-apply','#pt-cancel']);
  await shot('point-bloom-preview');
  await press('#pt-apply');
  assert.equal(await text(page,'#pt-status'),'Bloom change applied.');
  assert.equal(await text(page,'#pt-status-detail'),'Saved to this variation only. The house and estimate are unchanged.');
  assert.match(await text(page,'#pt-status-next'),/Back to Bloom keeps this change/);
  await readable(['#pt-status-detail','#pt-status-next']);
  assert.equal(await page.locator('#pt-input').inputValue(),'');
  assert(await page.locator('#pt-review').isHidden());
  assert(await page.locator('#pt-form').isHidden());
  assert.equal(await page.locator('#objects').isVisible(),false);
  assert(await page.locator('#running-budget').isHidden());
  // Placed Bloom recipes are part of the design since 3b8d741; the edit must
  // change only the current variation, not its placement or the house.
  const roomAfter=await page.evaluate(()=>qaDesign());
  assert.deepEqual({...roomAfter,bloom:null},{...roomBefore,bloom:null});
  assert.deepEqual({...roomAfter.bloom,ideas:null},{...roomBefore.bloom,ideas:null});
  assert.notDeepEqual(roomAfter.bloom.ideas[0],roomBefore.bloom.ideas[0]);
  assert.deepEqual(roomAfter.bloom.ideas.slice(1),roomBefore.bloom.ideas.slice(1));
  await checkLayout(page,['#pt-status','#pt-status-detail','#pt-undo','#pt-back']);
  assert.equal(await text(page,'#pt-back'),'Back to Bloom');
  assert(await page.locator('.pt-receipt-actions #pt-back.primary').isVisible());
  await checkUnplaced();
  const after=await page.evaluate(()=>qaBloom().ideas.map(i=>i.s));
  assert.notDeepEqual(after[0], original[0]); assert.deepEqual(after[1], original[1]);
  await shot('point-bloom-applied'); await press('#pt-undo');
  assert.deepEqual(await page.evaluate(()=>qaBloom().ideas.slice(0,2).map(i=>i.s)),original.slice(0,2));
  const draft=page.locator('#pt-input');
  const model=()=>page.evaluate(()=>{const p=qaBloomPiece(), f=p.children.find(x=>x.name.startsWith('Flower ')).children[0], c=f.geometry.attributes.color, a=f.geometry.attributes.petalT;let lo=0,hi=0;for(let i=0;i<a.count;i++){if(a.getX(i)<a.getX(lo))lo=i;if(a.getX(i)>a.getX(hi))hi=i;}return {base:p.children.find(x=>x.name==='Black steel base').geometry.parameters.height,colors:c?[lo,hi].map(i=>[c.getX(i),c.getY(i),c.getZ(i)]):null};});
  const before=await model();
  const persisted=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('live-oak-design-v1')).bloom.ideas.map(x=>x.s));
  await draft.fill('warmer lights and do a cartwheel');await press('#pt-preview');await waitText(page,'#pt-message','couldn’t understand');
  assert.deepEqual(await persisted(),original);
  await draft.fill('blush pink fading to ivory, warmer lights, base 24 inches');await press('#pt-preview');await waitText(page,'#pt-summary','Base height: 24 in');
  assert.deepEqual(await persisted(),original,'Preview must not write browser storage');
  assert.deepEqual(await page.locator('#pt-summary li').allTextContents(),['petals: blush pink fading to ivory (base to tip)','lights: warmer','Base height: 24 in']);
  await shot('point-bloom-compound');await press('#pt-apply');await waitText(page,'#pt-status','Bloom change applied');
  assert.equal(await page.locator('#bl-planter-h').inputValue(),'24');
  const applied=await model();assert.equal(applied.base,2);assert(applied.colors&&applied.colors[0][1]<applied.colors[1][1]-.2,'Rendered petal geometry must contain both gradient stops');
  assert.deepEqual((await persisted())[0].flowers[0].colorFade,['#e8a7b6','#fffff0']);
  await press('#pt-undo');assert.deepEqual(await model(),before);assert.deepEqual(await persisted(),original);
  assert.deepEqual(await page.evaluate(()=>qaDesign()),roomBefore,'Undo must restore the placed recipe and house');

 }));
}

for(const device of ['desktop','ipad','phone']) test(`Point + talk wall and multi-selection: ${device}`, {timeout:100_000},()=>withStudio(device,async h=>{
 const {page,point,press,shot}=h;
 await open(h);await press('#ground');await page.evaluate(()=>qaEditView([14,5.5,-6],[30,5,-6]));
 const find=()=>page.evaluate(()=>{
  const b=document.querySelector('#viewport canvas').getBoundingClientRect(), hits={};
  for(let y=.38;y<.81;y+=.065)for(let x=.13;x<.9;x+=.05){const p=[b.x+b.width*x,b.y+b.height*y];if(!document.elementFromPoint(...p)?.matches('canvas'))continue;const hit=qaHit(...p);if(hit&&/Partition/.test(hit.name))hits[hit.name]??=p;}
  return Object.entries(hits);
 });
 const [a,b]=await find();assert(a&&b,'Need two visible partitions');await point(a[1]);await press('#point-talk-open');assert.match(await text(page,'#pt-targets'), /(?:north|south|east|west|interior) wall/i); assert(!/Partition/i.test(await text(page,'#pt-targets')),'Wall chip shows an internal partition ID');
 const [a2,b2]=[a,b].map(([name])=>name);
  const aLabel=(await page.evaluate(()=>qaPointTargets()))[0].name;
 // Opening review can frame the first wall; orbit back to both targets to add another.
 await page.evaluate(()=>qaEditView([14,5.5,-6],[30,5,-6]));
 const again=Object.fromEntries(await find());assert(again[b2],'Second partition must be reachable after reframing');
 await point(again[b2]);const bLabel=(await page.evaluate(()=>qaPointTargets()))[0].name;
  assert.match(bLabel,/(?:north|south|east|west|interior) wall/i);assert(!/Partition/i.test(bLabel));
  assert(await page.locator('.pt-chip[title]').evaluate(e=>e.title)===b2);
  await waitText(page,'#pt-targets',bLabel);
 await press('#pt-add');await point(Object.fromEntries(await find())[a2]);await waitText(page,'#pt-targets',aLabel);
  const locator=page.locator('.pt-locate').first();
  const markState=()=>page.evaluate(()=>qaScene.getObjectByName('Selection highlight').children.filter(m=>m.userData.target).map(m=>m.material.opacity));
  await press('.pt-locate:first-child >> nth=0');
  assert.deepEqual(await markState(),[1,.2]);
  assert.equal(await page.locator('#pt-object-label').count(),0,'No floating object label');
  assert(await locator.isVisible());
 assert.equal(await page.locator('#pt-targets .pt-chip').count(),2);
 assert(await page.locator('#pt-targets').evaluate(e=>e.scrollWidth<=e.clientWidth+1),'Selected target names are clipped sideways');
 const pose=await page.evaluate(()=>qaCamera());const before=await page.evaluate(()=>qaDesign());
 await page.locator('#pt-input').fill('paint these sage');await press('#pt-preview');await waitText(page,'#pt-summary','Sage');
 await waitText(page,'#pt-cost','2 items');await checkLayout(page,['#pt-apply','#pt-cancel']);await shot('point-wall-preview');
 await press('#pt-apply');await waitText(page,'#budget-unpriced','2 items');
 const afterPose=await page.evaluate(()=>qaCamera());
 assert.equal(afterPose[6],pose[6]);
 assert(afterPose.slice(0,6).every((v,i)=>Math.abs(v-pose[i])<1e-8),'Apply moved the camera');
 assert.equal(await page.evaluate(()=>qaDesign().directEdits.filter(x=>x.color==='#9caf88').length),2);
 for(const name of [a2,b2])assert(await page.evaluate(name=>{let found=false;qaScene.traverse(o=>{if(o.isMesh&&o.name===name&&[o.material].flat().some(x=>x?.name==='#9caf88'))found=true;});return found;},name),`Selected wall finish missing: ${name}`);
 await press('#pt-undo');assert.deepEqual(await page.evaluate(()=>qaDesign()),before);
 const chipRemovers=page.locator('#pt-targets .pt-remove');
 assert.equal(await chipRemovers.count(),await page.locator('#pt-targets .pt-chip').count(),'Each chip needs its own remove button');
 const keep=(await page.evaluate(()=>qaPointTargets()))[0];
 await press('#pt-targets .pt-chip:last-child .pt-remove');
 assert.deepEqual(await page.evaluate(()=>qaPointTargets()),[keep],'Removing a chip must not clear other selected targets');
 await press('#pt-targets .pt-chip:last-child .pt-remove');await waitText(page,'#pt-message','Select something');await press('#pt-close');
 assert(await page.locator('#point-talk').isHidden(),'Close restores the editor');
 assert(await page.locator('#surface-scope').isHidden(),'Close restores the house-first state');
}));

test('Walk, pointing plus words, History and local save', {timeout:100_000},()=>withStudio('desktop',async h=>{
  const {page,press,point,shown,shot}=h;
  await open(h);await press('#walk');
  await page.locator('#viewport canvas').focus();
  const before=await page.evaluate(()=>qaWalkPose());
  await page.keyboard.down('w');await new Promise(r=>setTimeout(r,1250));await page.keyboard.up('w');
  const after=await page.evaluate(()=>qaWalkPose());
  assert(Math.hypot(after[2]-before[2],after[4]-before[4])>=3,'First W press moved less than 3 ft');
  await press('#orbit');await press('#ground');
  await press('[data-tab=ace]');
  await page.locator('#viewport canvas').scrollIntoViewIfNeeded();
  await page.evaluate(()=>qaEditView([19.2,8,-7],[19.2,2.5,-14]));
  const hit=await page.evaluate(()=>qaProject(18.7,3.045,-13.4));
  assert.equal(await page.evaluate(p=>qaHit(...p)?.name,hit),'Island counter');
  await point(hit);await waitText(page,'#selection-label','Kitchen island');
  const camera=await page.evaluate(()=>qaCamera());
  await page.locator('#ace-request').fill('delete this');await press('#ace-submit');
  await waitText(page,'#ace-result','Done: Removed');
  await page.waitForFunction(()=>!qaScene.getObjectByName('Island counter').visible);
  assert.equal(await page.locator('#ace-request').inputValue(),'');
  assert.deepEqual(await page.evaluate(()=>qaCamera()),camera,'Edit moved the camera');
  await press('[data-tab=history-panel]'); await waitText(page,'#history-list','Kitchen island');
  await press('#history-list button:has-text("Starting design")');
  await page.waitForFunction(()=>qaScene.getObjectByName('Island counter').visible);
  await press('[data-tab=ace]'); await page.locator('#ace-request').fill('delete this');
  // History resets selection; point at the island again before the second edit.
  await page.locator('#viewport canvas').scrollIntoViewIfNeeded();await point(hit);
  await press('#ace-submit');await waitText(page,'#ace-result','Done: Removed');
  await page.waitForFunction(()=>!qaScene.getObjectByName('Island counter').visible);
  await press('[data-tab=files]');await press('#save');await page.reload();await h.ready();
  assert.equal(await page.evaluate(()=>qaScene.getObjectByName('Island counter').visible),false,'Saved edit was lost on reload');
  await shot('history-save');
}));

test('Shopping and floor options without sending a request outside', {timeout:80_000},()=>withStudio('desktop',async h=>{
  const {page,press,shown}=h;
  await open(h);
  await press('[data-tab=shop]'); await press('#shop-examples button:has-text("Wolf ranges")');
  await shown('#shop-results article:first-child');
  assert.match(await text(page,'#shop-results'),/Wolf/);
  await press('[data-tab=floor-studio]');
  await page.locator('#floor-room-list').selectOption({index:1});
  await waitText(page,'#floor-selection','1 room');
  await page.locator('#floor-query').fill('light white oak 7-in plank under $8/sq ft');await press('#floor-send');
  await shown('#floor-results article:first-child'); assert.match(await text(page,'#floor-results'),/Lyon Valley/i);
  await press('[data-tab=cabinets]');await press('#cs-draw');assert.equal(await page.locator('#cs-draw').getAttribute('aria-pressed'),'true');
  await press('[data-tab=estimate]');await shown('#estimate-totals');
  assert.match(await text(page,'#estimate'),/design changes only/);
  assert(await page.locator('#estimate-csv').isDisabled(),'Empty estimate offered a download');
  await press('[data-tab=add]');await page.locator('#object-type').selectOption('furniture');
  await page.locator('#object-label').fill('Gate fixture chair');await press('#object-form button');
  await press('[data-tab=estimate]');await waitText(page,'#estimate-totals','Materials');
  const [csv]=await Promise.all([page.waitForEvent('download',{timeout:20000}),press('#estimate-csv')]);
  assert.match(csv.suggestedFilename(),/\.csv$/);
  assert.match(await readFile(await csv.path(),'utf8'),/Gate fixture chair/);
}));

for(const size of [{width:390,height:844},{width:375,height:667}]) test(`Bloom drawing keeps the phone canvas clear: ${size.width}`, {timeout:60_000},()=>withStudio('phone',async h=>{
 const {page,press}=h;
 await page.setViewportSize(size);await open(h);await press('[data-tab=bloom]');
 const clear=async()=>assert.deepEqual(await page.evaluate(()=>{
  const canvas=document.querySelector('#viewport canvas').getBoundingClientRect();
  return [...document.querySelectorAll('#view-controls button,.viewbottom button')].filter(e=>{
   const r=e.getBoundingClientRect();return r.width&&r.height&&r.right>canvas.left+.2*canvas.width&&r.left<canvas.right-.2*canvas.width&&r.bottom>canvas.top+.2*canvas.height&&r.top<canvas.bottom-.2*canvas.height;
  }).map(e=>e.id);
 }),[],'Camera and floor controls overlap the drawing target');
 await clear();
 assert(await page.locator('#view-options').isVisible(),'Drawing keeps camera and floor settings accessible');
 await press('#view-options');await clear();await press('#ground');
 assert.equal(await page.locator('#ground').getAttribute('aria-pressed'),'true');
 await press('#view-options');await clear();
}));

test('Approved exterior screenshot has not changed', {timeout:60_000},()=>withStudio('desktop',async h=>{
  const dir=process.env.QA_BASELINE;
  assert(dir,'BLOCKED: supply QA_BASELINE with an independently approved default-canvas.png; never accept the candidate as its own baseline');
  const approved=PNG.sync.read(await readFile(path.join(dir,'default-canvas.png')));
  await open(h);
  const canvas=h.page.locator('#viewport canvas');
  const {width,height}=await canvas.boundingBox();
  const viewport=h.page.viewportSize();
  // Keep the budget row and overlays visible. Give Chromium enough space to
  // render natively at the approved DPR-1 canvas size, never scale a PNG.
  await h.page.setViewportSize({width:viewport.width+approved.width-width,height:viewport.height+approved.height-height});
  await h.page.waitForFunction(({width,height})=>{
    const canvas=document.querySelector('#viewport canvas');
    const rect=canvas.getBoundingClientRect();
    return rect.width===width && rect.height===height && canvas.width===width && canvas.height===height;
  },{width:approved.width,height:approved.height});
  await h.page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  assert.equal(await h.page.evaluate(()=>designView().realistic),true,'Owner requested realistic lighting by default');
  // The full-size SwiftShader render is CPU-bound. Locator screenshots add a
  // second animation-frame stability wait after size and render are established.
  // Capture the same unscaled on-screen rectangle directly instead.
  const clip=await canvas.boundingBox();
  assert.deepEqual([clip.width,clip.height],[approved.width,approved.height]);
  const viewportNow=h.page.viewportSize();
  assert(clip.x>=0&&clip.y>=0&&clip.x+clip.width<=viewportNow.width&&clip.y+clip.height<=viewportNow.height,'Exterior canvas must be fully on screen');
  const pixels=await h.page.screenshot({clip,animations:'disabled',timeout:15000});
  assert.deepEqual(await canvas.boundingBox(),clip,'Canvas moved during capture');
  if(process.env.QA_SHOTS){await require('node:fs/promises').mkdir(process.env.QA_SHOTS,{recursive:true});await require('node:fs/promises').writeFile(path.join(process.env.QA_SHOTS,'desktop-default-canvas.png'),pixels);}
  const current=PNG.sync.read(pixels);
  assert.equal(current.width,approved.width);assert.equal(current.height,approved.height);
  assert(current.data.equals(approved.data),'Default exterior pixels changed; inspect compared views, never silently re-baseline');
},{pixelBaseline:true}));

for(const issue of ['outline','cost','phone controls']) test(`Shop review: ${issue}`,{timeout:100_000},()=>withStudio(issue==='phone controls'?'phone':'desktop',async h=>{
 const {page,press,point}=h;
 if(issue==='phone controls')await page.setViewportSize({width:375,height:667});
 await open(h);await press('#ground');await page.locator('#viewport canvas').scrollIntoViewIfNeeded();
 await page.evaluate(()=>qaEditView([28,88,-10.9],[28,0,-11]));
 const [hit]=await page.evaluate(()=>qaFloorPoints());assert(hit,'No floor to select');await point(hit.slice(1));
 await press('#shop-this-open');await waitText(page,'#shop-this-target','floor');
 const canvas=page.locator('#viewport canvas');
 const rooms=(await import('../../legacy-rooms.js')).default;
 const room=rooms.floors[0].rooms.find(r=>`room:0:${r.id}`===hit[0]);assert(room);
 const outline=async()=>{
  const image=PNG.sync.read(await canvas.screenshot());
  let bright=0;
  for(let i=0;i<image.data.length;i+=4){const [r,g,b]=image.data.subarray(i,i+3);if(r>245&&g>210&&g<240&&b<100)bright++;}
  assert(bright>70,`Selected floor must have a visible outline in rendered pixels (${bright})`);
 };
 const controls=async()=>{
  const overlap=await page.evaluate(()=>{
   const c=document.querySelector('#viewport canvas').getBoundingClientRect();
   return [...document.querySelectorAll('.viewtop button,.viewbottom button')].filter(e=>{
    const b=e.getBoundingClientRect();return Math.min(c.right,b.right)>Math.max(c.left,b.left)&&Math.min(c.bottom,b.bottom)>Math.max(c.top,b.top);
   }).map(e=>e.id);
  });
  assert.deepEqual(overlap,[],'Phone view controls must stay outside the canvas');
  assert(await page.evaluate(poly=>{
   let a=0,x=0,z=0;
   poly.forEach(([u,v],i)=>{const [s,t]=poly[(i+1)%poly.length],c=u*t-s*v;a+=c;x+=(u+s)*c;z+=(v+t)*c;});
   const point=qaProject(x/(3*a),0,z/(3*a));
   return document.elementFromPoint(...point)===document.querySelector('#viewport canvas');
  },room.poly),'Projected floor center must be visible and tappable');
 };
 if(issue==='outline'){
  await outline();
  const edges=await page.evaluate(()=>qaScene.getObjectByName('Shop floor boundary').children.map(line=>Array.from({length:line.geometry.attributes.instanceStart.count},(_,i)=>{
   const p=line.geometry.attributes.instanceStart;return [p.getX(i),p.getZ(i)];
  })));
  assert.equal(edges.length,2);
  assert.deepEqual(edges,[room.poly,room.poly].map(poly=>poly.map(p=>p.map(Math.fround))),'Outline must trace only the selected room polygon');
 }
 if(issue==='phone controls')await controls();
 await press('#shop-this-results button >> nth=0');
 if(issue==='outline'){
  await outline();await press('#shop-this-apply');await waitText(page,'#shop-this-status','Applied');await outline();
  await press('#shop-this-close');const image=PNG.sync.read(await canvas.screenshot());
  let bright=0;for(let i=0;i<image.data.length;i+=4){const [r,g,b]=image.data.subarray(i,i+3);if(r>245&&g>210&&g<240&&b<100)bright++;}assert(bright<70,'Closing must remove the outline');
 }
 if(issue==='cost'){
  assert.deepEqual((await text(page,'#budget-shop-preview')).split('\n'),['Adds +$6,994.52','New total of priced changes $6,994.52']);
  assert.match(await text(page,'#shop-this-view-state'),/Not applied yet/);
  assert.match(await text(page,'#shop-this-breakdown'),/\$3,527\.20 materials.*labor.*tax/s);
  assert.equal(await page.locator('.budget-bar #budget-shop-preview').count(),0,'Do not repeat preview quote in the budget strip');
  await checkLayout(page,['#shop-this-apply','#budget-shop-preview','#shop-this-breakdown']);
 }
 if(issue==='phone controls'){await controls();await press('#shop-view-controls');await controls();assert(await page.locator('#ground').isVisible());await press('#shop-view-controls');await press('#shop-this-apply');await waitText(page,'#shop-this-status','Applied');}
}));

for(const device of ['desktop','ipad','phone']) test(`Shop this single floor: ${device}`,{timeout:100_000},()=>withStudio(device,async h=>{
 const {page,press,point,shot}=h;
 await open(h);await press('#ground');await page.locator('#viewport canvas').scrollIntoViewIfNeeded();
 await page.evaluate(()=>qaEditView([28,88,-10.9],[28,0,-11]));
 const [hit]=await page.evaluate(()=>qaFloorPoints());assert(hit,'No floor to select');
 await point(hit.slice(1));
 assert.equal(await page.locator('#shop-this-open:visible').count(),1,'Selected room floor offers Shop this');
 const snapshot=()=>page.evaluate(()=>({design:qaDesign(),camera:qaCamera(),storage:localStorage.getItem('live-oak-design-v1')}));
 const before=await snapshot(), oldBudget=await text(page,'#budget-total');
 await press('#shop-this-open');await waitText(page,'#shop-this-target','floor');await shot('shop-catalog');
 const pixels=PNG.sync.read(await page.locator('#viewport canvas').screenshot({timeout:15000}));
 const colors=new Set();for(let i=0;i<pixels.data.length;i+=40)colors.add(pixels.data.readUInt32BE(i));
 assert(colors.size>200,'Catalog must show model pixels, not a blank canvas');
 await press('#shop-this-results button:first-of-type >> nth=0');
 await waitText(page,'#budget-shop-preview','New total of priced changes');
 if(device==='phone') {
  const visible=await page.evaluate(()=>{const [x,y]=qaProject(16.398,0,-10.626);return document.elementFromPoint(x,y)===document.querySelector('#viewport canvas');});
  assert(visible,'Kitchen floor center remains visible in phone preview');
 }
 assert.match(await text(page,'#shop-this-cost'),/cases?.*\$/s);
 assert.deepEqual(await snapshot(),before,'Preview must not persist or move camera');
 await checkLayout(page,['#shop-this-close','#shop-this-apply','#budget-shop-preview']);
 assert(await page.locator('#viewport canvas').evaluate(e=>e.getBoundingClientRect().height>=220));
 await shot('shop-preview');await press('#shop-this-current');await press('#shop-this-preview');
 await press('#shop-this-apply'); await waitText(page,'#shop-this-status','Applied');
 assert.match(await text(page,'#shop-this-status'),/Adds \+\$[\d,.]+\nNew total of priced changes \$[\d,.]+/);
 const after=await snapshot();assert.deepEqual(Object.keys(after.design.scoped),['floors/'+hit[0]]);
 assert.deepEqual(after.camera,before.camera);assert(await page.evaluate(()=>qaFloorFinishCheck()));
 assert.notEqual(await text(page,'#budget-total'),oldBudget);await shot('shop-applied');
 if(device==='desktop'){
  const beforeHistory=JSON.parse(before.storage).history, afterHistory=JSON.parse(after.storage).history;
  assert.equal(afterHistory.cursor,beforeHistory.cursor+1);
  const projected=await text(page,'#budget-total');
  await page.reload();await h.ready();await waitText(page,'#budget-total',projected);
  assert(await page.evaluate(()=>qaFloorFinishCheck()));await press('#ground');await page.evaluate(()=>qaEditView([28,88,-10.9],[28,0,-11]));await shot('shop-reopened');
  await press('#running-budget');await waitText(page,'#estimate-totals',projected);
  for(const [format,sel] of [['csv','#estimate-csv'],['xlsx','#estimate-xlsx']]){
   const download=page.waitForEvent('download');await press(sel);const file=await download;
   assert.equal(file.suggestedFilename(),`design-estimate.${format}`);
   const bytes=await readFile(await file.path());assert(bytes.length>100);
   if(format==='csv')assert.match(bytes.toString(),/Lyon Valley/);
  }
  await press('[data-tab=history-panel]');await press('#history-list button >> nth='+beforeHistory.cursor);
  await waitText(page,'#budget-total',oldBudget);
  await press('#history-list button >> nth='+afterHistory.cursor);await waitText(page,'#budget-total',projected);
  await press('#history-list button >> nth='+beforeHistory.cursor);await waitText(page,'#budget-total',oldBudget);
  await press('#selected-ace');await page.locator('#ace-request').fill('Find white oak flooring under $6/sq ft');await press('#ace-submit');
  assert.equal(await page.locator('#shop-this-results button').count(),2);
  assert(!h.simulated.includes('Ace receipt fixture'));
  await page.locator('#shop-this-query').fill('walnut');await waitText(page,'#shop-this-status','No catalog matches');
  await page.locator('#shop-this-query').fill('porcelain');await press('#shop-this-results button >> nth=0');
  await waitText(page,'#shop-this-apply','Apply with price unknown');await press('#shop-this-discard');
  assert(await page.locator('#budget-shop-preview').isHidden());await press('#shop-this-close');return;
 }
 await press('#shop-this-undo');await waitText(page,'#shop-this-status','Undid');
 assert.deepEqual((await snapshot()).design,before.design);assert.equal(await text(page,'#budget-total'),oldBudget);
 assert.equal(await text(page,'#shop-this-status'),'Undid the floor change.\nNew total of priced changes $0.00');
 await shot('shop-undone');await press('#shop-this-close');
}));

// Regression: mobile Plan composer must remain entirely visible independently
// of the scrolling plan, and a wide brush must report all intersected rooms.
for(const device of ['phone','desktop']) test(`Plan paint scope and composer: ${device}`,{timeout:100_000},()=>withStudio(device,async h=>{
 const {page,press,shot}=h;await open(h);await press('#plan-toggle');
 const map=page.locator('#plan-map');
 const check=async()=>{
  const sizes=await page.evaluate(()=>{
   const select=document.querySelector('#plan-brush'),input=document.querySelector('#plan-request'),send=document.querySelector('#plan-send');
   const c=getComputedStyle(select),ctx=document.createElement('canvas').getContext('2d');ctx.font=`${c.fontSize} ${c.fontFamily}`;
   const r=input.getBoundingClientRect(),v=visualViewport,workspace=document.querySelector('.workspace').getBoundingClientRect();
   return {clearance:select.clientWidth-parseFloat(c.paddingLeft)-ctx.measureText('Medium').width, reserve:parseFloat(c.paddingRight),custom:c.appearance==='none',inputVisible:r.top>=v.offsetTop&&r.bottom<=v.offsetTop+v.height&&[r.top+5,r.bottom-5].every(y=>input.contains(document.elementFromPoint(r.x+r.width/2,y))),sendVisible:send.getBoundingClientRect().bottom<=v.offsetTop+v.height};
  });
  if(device==='phone'){assert(sizes.clearance>=28&&sizes.reserve>=28,`Brush label overlaps arrow: ${JSON.stringify(sizes)}`);assert(sizes.inputVisible&&sizes.sendVisible,`Composer clipped: ${JSON.stringify(sizes)}`);}
 };
 await check();await shot('plan-entry');
 // Find the Powder polygon and a brush center just outside an edge, but
 // within the room's brush radius. The original vertex/center test misses it.
 const hit=await map.evaluate(svg=>{
  const label=[...svg.querySelectorAll('.plan-label')].find(e=>e.textContent==='Powder');if(!label)return null;
  const xy=[+label.getAttribute('x'),+label.getAttribute('y')];
  const inside=(p,poly)=>{let hit=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const a=poly[i],b=poly[j];if((a.y>p[1])!==(b.y>p[1])&&p[0]<(b.x-a.x)*(p[1]-a.y)/(b.y-a.y)+a.x)hit=!hit;}return hit;};
  const polys=[...svg.querySelectorAll('.plan-room')].map(e=>Array.from(e.points));const poly=polys.find(p=>inside(xy,p));const floor=Array.from(svg.querySelector('.plan-floor').points);if(!poly)return null;
  for(let i=0;i<poly.length;i++){const a=poly[i],b=poly[(i+1)%poly.length],len=Math.hypot(b.x-a.x,b.y-a.y);if(len<2)continue;
   for(const side of [-1,1]){const p=[(a.x+b.x)/2+side*(b.y-a.y)/len*1.5,(a.y+b.y)/2-side*(b.x-a.x)/len*1.5];if(inside(p,poly)||!inside(p,floor)||poly.some(q=>Math.hypot(q.x-p[0],q.y-p[1])<=2.1))continue;
    const m=svg.getScreenCTM(),q=new DOMPoint(...p).matrixTransform(m);if(q.x>4&&q.y>4&&q.x<innerWidth-4&&q.y<innerHeight-4)return {x:q.x,y:q.y};
   }
  }return null;
 });
 assert(hit,'Need a brush crossing Powder edge without enclosing its vertices');
 // Mouse drag produces a paint stroke even on touch-capable WebKit.
 await page.mouse.move(hit.x-2,hit.y);await page.mouse.down();await page.mouse.move(hit.x+2,hit.y,{steps:5});await page.mouse.up();
 assert.match(await text(page,'#plan-selection'),/Touches .*Powder/,'Paint crosses Powder but summary omits it');
 await check();await shot('plan-selection');await press('#plan-close');
 assert(await page.locator('#plan-request').isHidden());
}));
