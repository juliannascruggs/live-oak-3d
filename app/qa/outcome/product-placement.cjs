const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,download,saved}=h;await editor();await tab('shop');const card=l('#shop-results article').filter({hasText:/Wolf.*36/}).first();await card.locator('button:text-is("Replace range")').click();
assert.match(await l('#shop-action').innerText(),/Installed|Replaced/i);const range=(await saved()).objects.find(o=>o.replaces);assert(range,'Replacement did not appear');assert(Math.abs(range.w-36)<=.5);assert.match(range.productUrl,/subzero-wolf/);
await tab('files');const model=glb(await download('#glb'));assert(model.nodes.some(n=>n.extras?.replaces===range.replaces));assert(!model.nodes.some(n=>n.name==='Range'),'Old range still exported');
await tab('history-panel');await l('#history-list button').first().click();assert(!(await saved()).objects.some(o=>o.replaces));await tab('files');assert(glb(await download('#glb')).nodes.some(n=>n.name==='Range'));
return 'Installed a catalog-linked 36-in Wolf, removed original range from the model export, and Undo put the original back';
});
