const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,view,wait,tool}=h;await editor();await tab('materials');await l('#surface').selectOption('floors');
const before=await view();await l('#finish').selectOption('custom');await l('#image-url').fill('https://flooringmarket.com/products/dimensions-porcelain-tile-collection-graphite-12x24');await l('#tile-w').fill('12');await l('#tile-l').fill('24');await click('#material-form button.primary');
await wait(()=>designView().finishes.floors.key==='custom'||!document.getElementById('product-missing').hidden);
const after=await view();assert.deepEqual(after.floorTexture,[12,24],'Real linked tile did not load at 12 × 24 in');assert.deepEqual(after.finishes.counters,before.finishes.counters);
await tab('materials');await click('#scale-check');assert.match(await l('#scale-label').textContent(),/12 × 24 in/);await click('#measure-scale');assert.equal(await l('#measure-result').evaluate(e=>e.value),'2′ 0″');
await tab('history-panel');await l('#history-list button').first().click();assert.deepEqual((await view()).finishes,before.finishes);
return 'Retailer-linked image applied at 12 × 24 in; 2-ft guide matches, other finish unchanged and Undo restored';
});
