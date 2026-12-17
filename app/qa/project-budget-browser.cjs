// Whole-project budget journey: two parcels, desktop Chromium, iPhone 13 WebKit, 375x667 WebKit.
// QA_URL = page under test. QA_STAGE = serve this HTML at https://designease.org/ (staged bytes on the real origin).
// QA_FIXTURES = dir with 1208.json/1805.json recorded lookups (omit for a REAL live lookup). QA_SHOTS = screenshot dir.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const {chromium,webkit,devices}=require(process.env.QA_PLAYWRIGHT||'playwright');
const url=process.env.QA_URL||'https://designease.org/';
const money=s=>(s.match(/\$[\d,]+/g)||[]).map(v=>Number(v.replace(/\D/g,'')));
(async()=>{
 const cases=[['desktop',chromium,{viewport:{width:1440,height:900}},'301 W 2nd St'],['phone',webkit,devices['iPhone 13'],'1805 Barbara St'],['small-phone',webkit,{...devices['iPhone SE'],viewport:{width:375,height:667}},'301 W 2nd St']];
 const only=process.env.QA_ONLY;let ran=0;
 for(const [name,engine,opts,addr0] of cases){
  if(only&&!only.split(',').includes(name))continue;
  for(const address of process.env.QA_BOTH?['301 W 2nd St','1805 Barbara St']:[addr0]){
  const b=await engine.launch(engine===chromium?{channel:'chromium'}:{});
  try{
   const p=await b.newPage(opts),errors=[];p.on('pageerror',e=>errors.push(e.message));
   const tap=(s)=>p.locator(s).click({timeout:8000});
   if(process.env.QA_STAGE)await p.route(url,r=>r.fulfill({path:process.env.QA_STAGE,contentType:'text/html'}));
   if(process.env.QA_FIXTURES){const id=address==='301 W 2nd St'?1208:1805;const ready=JSON.parse(fs.readFileSync(`${process.env.QA_FIXTURES}/${id}.json`));
    await p.route('https://api.designease.org/house3d-api/scene**',r=>{const headers={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'GET,POST,OPTIONS'};const m=r.request().method();return r.fulfill(m==='OPTIONS'?{status:204,headers}:m==='POST'?{status:202,headers,json:{lookup:'a'.repeat(32)}}:{headers,json:ready});});}
   const t0=Date.now();
   await p.goto(url,{waitUntil:'domcontentloaded'});
   assert.equal(await p.locator('#password').count(),0,'password screen');
   await p.locator('#scene-address').fill(address);await tap('#scene-form button[type=submit]');
   await p.waitForFunction(()=>document.querySelector('#lot-preview')?.dataset.ready==='true'||/unavailable|couldn|not find|outside/i.test(document.querySelector('#scene-status')?.innerText||''),null,{timeout:120000});
   assert.ok(await p.locator('#lot-preview').isVisible(),'lookup failed: '+await p.locator('#scene-status').innerText());
   const lookupMs=Date.now()-t0;
   assert.equal(await p.locator('#lot-project').isVisible(),false,'no project budget before a house exists');
   await tap('#lot-propose');
   const bar=p.locator('#lot-budget');
   // Phones show the estimate as one tappable line; open it to read the full card.
   const fold=p.locator('#lot-budget-toggle');await fold.waitFor({state:'attached'});if(await fold.isVisible()){assert.match(await fold.innerText(),/^House \$[\d.]+[KM]–\$[\d.]+[KM] · Project \$[\d.]+[KM]–\$[\d.]+[KM]$/);await fold.click();}
   await p.locator('#lot-budget-project').waitFor();
   const firstBar=await bar.innerText();assert.match(firstBar,/House-only estimate \$[\d,]+–\$[\d,]+[\s\S]*Priced project estimate \$[\d,]+–\$[\d,]+/);
   const tall=await p.evaluate(()=>innerHeight>700);assert.equal(await p.locator('#lot-budget-excludes').isVisible(),tall,'exclusion note shown unless the screen is short');if(tall)assert.match(firstBar,/Not counting land, power and gas hookups, survey · See breakdown/);
   const [hl,hh,pl,ph]=money(firstBar);assert.ok(pl>hl&&ph>hh,'whole project must exceed house only');
   // Compare: one Whole project cell per concept, each > its house-only cell.
   const table=p.getByRole('table',{name:'House concepts'});
   const est=await table.getByRole('row',{name:/House-only estimate/}).getByRole('cell').allTextContents();
   const whole=await table.getByRole('row',{name:/Whole project/}).getByRole('cell').allTextContents();
   assert.equal(whole.length,est.length);assert.ok(whole.length>=2);
   whole.forEach((w,i)=>{const [a,b2]=money(w),[c,d]=money(est[i]);assert.ok(a>c&&b2>d,`${w} vs ${est[i]}`);assert.match(w,/House, site work, permits, design and contingency/);});
   // Breakdown panel: every required line, ranges or "Not priced", never $0 for unknowns.
   const panel=p.locator('#lot-project');assert.ok(await panel.isVisible());
   if(await p.locator('#lot-budget-see').isVisible())await p.locator('#lot-budget-see').click();else await p.locator('#lot-project summary').click();assert.equal(await panel.evaluate(d=>d.open),true,'See breakdown must open the breakdown');assert.equal(await p.locator('#lot-budget-see').textContent(),'Hide breakdown');
   await p.waitForTimeout(400);const top=await p.evaluate(()=>[document.getElementById('lot-project').getBoundingClientRect().top,document.getElementById('lot-budget-bar').getBoundingClientRect().bottom]);assert.ok(top[0]>=top[1]-1,`breakdown lands under the pinned card ${top}`);
   const rows=await p.locator('#lot-project-table tbody tr[data-line]').evaluateAll(rs=>rs.map(r=>({id:r.dataset.line,label:r.querySelector('th').firstChild.textContent,value:r.querySelector('td').innerText,basis:r.querySelector('small').innerText,src:r.querySelector('small a')?.href||''})));
   for(const id of ['house','changes','grading','retaining','driveway','utilities','permits','tap','design','contingency'])assert.ok(rows.some(r=>r.id===id),`missing line ${id}`);
   for(const r of rows){assert.ok(r.basis.length>12,r.id);assert.ok(r.value==='Not priced'||r.value==='No change'||/\$[\d,]+/.test(r.value),`${r.id}: ${r.value}`);assert.ok(!/^\$0$/.test(r.value),`${r.id} shows bare $0`);if(r.value!=='Not priced')assert.match(r.src,/^https:\/\//,`${r.id} source link`);}
   const drive=rows.find(r=>r.id==='driveway');assert.match(drive.basis,/ft from the mapped street (edge|centerline)/);
   const total=await p.locator('#lot-project-total').innerText();assert.deepEqual(money(total),[pl,ph]);
   assert.match(await p.locator('#lot-project-excluded').innerText(),/Not included: Land/);
   if(process.env.QA_SHOTS){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${process.env.QA_SHOTS}/budget-${name}-${address==='301 W 2nd St'?1208:1805}-open.png`,fullPage:false});}
   // Change: preview shows a separate whole-project preview and leaves committed total alone; apply moves it; undo restores exactly.
   const committed=async()=>[await bar.innerText(),await p.locator('#lot-project-total').innerText(),(await table.getByRole('row',{name:/Whole project/}).allTextContents()).join('|')];
   const before=await committed();
   const stack=table.getByRole('button',{name:'Stack House',exact:true});
   if(await stack.count()){await tap('#lot-compare-link');await stack.click();await tap('#lot-return');await p.evaluate(()=>scrollTo(0,0));}
   const base=await committed();
   await tap('#lot-refine-open');await p.locator('#lot-refine-text').fill('make it a flat roof');await tap('#lot-refine-preview');
   const prev=await p.locator('#lot-refine-status').innerText();assert.match(prev,/Preview: Flat roof[\s\S]*Whole project would be \$[\d,]+–\$[\d,]+ \(now \$[\d,]+–\$[\d,]+\)[\s\S]*Not applied/);
   assert.deepEqual(await committed(),base,'preview must not change the committed total');
   assert.match(await p.locator('#lot-project-preview').innerText(),/^Preview, not applied: whole project \$/);
   if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/budget-${name}-${address==='301 W 2nd St'?1208:1805}-preview.png`});
   await tap('#lot-refine-apply');
   const after=await committed();assert.notDeepEqual(after[1],base[1],'apply must move the whole-project total');
   assert.match(await p.locator('#lot-refine-status').innerText(),/Applied: Flat roof[\s\S]*Whole project \$/);
   const ch=await p.locator('#lot-project-table tr[data-line=changes]').innerText();assert.match(ch,/Flat roof/);assert.doesNotMatch(ch,/No change/);
   assert.equal(await p.locator('#lot-project-preview').isVisible(),false);
   if(process.env.QA_SHOTS){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${process.env.QA_SHOTS}/budget-${name}-${address==='301 W 2nd St'?1208:1805}-applied.png`});}
   await tap('#lot-refine-undo');
   assert.deepEqual(await committed(),base,'undo must restore the whole-project total, panel and Compare row exactly');
   // Shop this: a floor pick previews as its own line, Apply adds exactly that line, Undo restores to the cent.
   await tap('#lot-shop-open');await p.locator('#lot-shop-panel').waitFor();
   const pick=p.locator('#lot-shop-list li',{hasText:'Lyon Valley'});const quoted=money(await pick.locator('small').innerText());assert.equal(quoted.length,2,'shop row shows a low–high');
   await pick.getByRole('button',{name:/^Preview/}).click();
   const sprev=await p.locator('#lot-refine-status').innerText();
   assert.match(sprev,/Not applied yet[\s\S]*\nAdds \+\$[\d,]+ at low end · \+\$[\d,]+ at high end after standard floor credit\nProject total if added \$[\d,]+–\$[\d,]+/);
   const [dl,dh,nl,nh]=money(sprev),[cl,ch2]=money(base[1]);
   assert.deepEqual([dl,dh],quoted);
   assert.deepEqual(await committed(),base,'shop preview must not change the committed total');
   assert.match(await p.locator('#lot-project-preview').innerText(),/^Not applied yet\nAdds .*\nProject total if added \$/);
   const baseTotal=money(base[1]);assert.deepEqual([cl,ch2],baseTotal);assert.deepEqual([nl-cl,nh-ch2],quoted,'preview total moves by exactly the shop line');
   if(process.env.QA_SHOTS)await p.screenshot({path:`${process.env.QA_SHOTS}/shop-budget-${name}-${address==='301 W 2nd St'?1208:1805}-preview.png`});
   assert.equal(await p.locator('#lot-refine-apply').innerText(),'Add to estimate');
   await tap('#lot-refine-apply');
   const shopped=await committed();assert.deepEqual(money(shopped[1]),[nl,nh],'apply moves the whole-project total to the previewed total');
   const chRow=await p.locator('#lot-project-table tr[data-line=changes]').innerText();assert.doesNotMatch(chRow,/None applied yet/);assert.match(chRow,/Applied from Shop this: MSI XL Lyon Valley White Oak/);
   const sl=await p.locator('#lot-project-table tr[data-line="shop:floor"]').innerText();assert.match(sl,/Floor from Shop this: MSI XL Lyon Valley White Oak · added to estimate/);assert.equal(await p.locator('#lot-refine-undo').innerText(),'Undo MSI XL Lyon Valley White Oak');assert.match(await p.locator('#lot-refine-status').innerText(),/^Added to estimate:[\s\S]*\nAdds \+.*\nNew project total \$/);assert.deepEqual(money(sl).slice(-2),quoted);assert.match(sl,/Builder-standard flooring credit/);
   const order=await p.locator('#lot-project-table tbody tr[data-line]').evaluateAll(rs=>rs.map(r=>r.dataset.line));assert.equal(order[order.indexOf('changes')+1],'shop:floor');
   const adj=(arr)=>arr.some((v,i)=>v===nl&&arr[i+1]===nh);
   assert.ok(adj(money(shopped[2])),'Compare Whole project row reflects the pick: '+shopped[2]);
   assert.ok(adj(money(shopped[0])),'pinned whole-project total includes the pick: '+shopped[0]);
   if(process.env.QA_SHOTS){await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:`${process.env.QA_SHOTS}/shop-budget-${name}-${address==='301 W 2nd St'?1208:1805}-applied-top.png`});
    await p.evaluate(()=>{const s=document.getElementById('lot-refine');scrollBy(0,s.getBoundingClientRect().top-document.getElementById('lot-budget-bar').getBoundingClientRect().bottom-8);});
    await p.screenshot({path:`${process.env.QA_SHOTS}/shop-budget-${name}-${address==='301 W 2nd St'?1208:1805}-applied.png`});
    await p.locator('#lot-project-table tr[data-line="shop:floor"]').scrollIntoViewIfNeeded();await p.screenshot({path:`${process.env.QA_SHOTS}/shop-budget-${name}-${address==='301 W 2nd St'?1208:1805}-applied-line.png`});}
   await tap('#lot-refine-undo');
   assert.deepEqual(await committed(),base,'undo after Shop this restores the whole-project total, panel and Compare row exactly');
   assert.match(await p.locator('#lot-refine-status').innerText(),/^Undid:.*\nNew project total \$/);
   assert.doesNotMatch(await p.locator('#lot-refine-status').innerText(),/Adds /);
   console.log(`SHOP ${name} ${address}: before ${base[1]} · preview ${nl}-${nh} · applied ${shopped[1]} · undo ${(await committed())[1]} · line ${quoted.join('-')}`);
   if(process.env.QA_SHOTS){await p.locator('#lot-refine-status').scrollIntoViewIfNeeded();await p.screenshot({path:`${process.env.QA_SHOTS}/shop-budget-${name}-${address==='301 W 2nd St'?1208:1805}-undone.png`});}
   // A range goes through the same receipt, but adds one appliance rather than floor coverage.
   await tap('#lot-shop-open');
   const range=p.locator('#lot-shop-list li',{hasText:'Range ·'}).first();
   await range.getByRole('button',{name:/^Preview/}).click();
   const rangeText=await p.locator('#lot-refine-status').innerText();
   assert.match(rangeText,/Not applied yet[^\n]*\nAdds \+\$[\d,]+(?: at low end · \+\$[\d,]+ at high end)?\nProject total if added \$[\d,]+–\$[\d,]+/);
   const ranges=money(rangeText), [rangeLo,rangeHi]=ranges.slice(-2);
   assert.deepEqual([rangeLo-cl,rangeHi-ch2],ranges.length===3?[ranges[0],ranges[0]]:ranges.slice(0,2));
   assert.deepEqual(await committed(),base);
   await tap('#lot-refine-apply');
   assert.deepEqual(money((await committed())[1]),[rangeLo,rangeHi]);
   assert.match(await p.locator('#lot-refine-status').innerText(),/\nAdds \+.*\nNew project total \$/);
   await tap('#lot-refine-undo');
   assert.deepEqual(await committed(),base);
   assert.match(await p.locator('#lot-refine-status').innerText(),/^Undid:.*\nNew project total \$/);
   // Sticky bar never covers the decision buttons or the canvas top on this viewport.
   {const wide=await p.evaluate(()=>[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.right>innerWidth+1||e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflowX==='visible'}).slice(0,8).map(e=>(e.id||e.tagName+'.'+e.className)+':'+Math.round(e.getBoundingClientRect().right)));assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,'sideways scroll '+wide.join(' ')+' '+JSON.stringify(await p.evaluate(()=>({sw:document.documentElement.scrollWidth,bw:document.body.scrollWidth,iw:innerWidth,sx:scrollX,vv:visualViewport.width,scale:visualViewport.scale}))));}
   assert.deepEqual(errors,[]);ran++;
   console.log(`PASS ${name} ${address}: lookup ${lookupMs} ms · ${firstBar.replace(/\s+/g,' ')} · total ${total} · apply ${after[1]} · undo ${base[1]}`);
  }finally{await b.close();}
  }
 }
 if(!ran)throw Error('no cases ran');
})().catch(e=>{console.error(e);process.exitCode=1;});
