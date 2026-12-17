const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,saved,reload,wait}=h;await editor();await tab('floor-studio');
const opts=await l('#floor-room-list option').evaluateAll(es=>es.map(e=>e.value).filter(Boolean));assert(opts.length>=2);
await l('#floor-room-list').selectOption(opts[0]);await l('#floor-room-list').selectOption(opts[1]);assert.match(await l('#floor-selection').innerText(),/2 rooms/);
await l('#floor-query').fill('show me light white oak 7-in plank under $8/sq ft');await click('#floor-send');await l('#floor-pattern').selectOption('herringbone');
const card=l('#floor-results article').first();assert.match(await card.innerText(),/Lyon Valley/);const text=await card.innerText();assert.match(text,/15% waste/);
await card.locator('button').click();await wait(()=>/Applied|could not|unavailable|failed/i.test(document.querySelector('#floor-reply').textContent)).catch(async()=>{throw Error('Floor application did not complete: '+await l('#floor-reply').innerText());});const result=await l('#floor-reply').innerText();assert(/Applied/i.test(result),`Floor application: ${result}`);const data=await saved();assert.equal(Object.keys(data.scoped).length,2);assert(Object.values(data.scoped).every(f=>f.pattern==='herringbone'&&Math.abs(f.w-7.48)<.05));
await reload();assert.deepEqual((await saved()).scoped,data.scoped);await tab('history-panel');await l('#history-list button').first().click();assert.deepEqual((await saved()).scoped,{});
return 'Two rooms got 7.48-in herringbone planks with 15% waste quote; finishes survived reload and cleared on undo';
});
