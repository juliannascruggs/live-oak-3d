const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,editor,click,l,view}=h;await editor();const canvas=l('#viewport canvas'),camera=(await view()).camera;
// Locator screenshots include controls composited above the canvas. Mask only
// the camera toolbar (including its shadow), not any part of the rendered scene.
await p.addStyleTag({content:'#view-controls{opacity:0!important}'});
const sample=async()=>{await p.waitForTimeout(450);return canvas.screenshot({timeout:10000});};
const before=await sample();await click('#realistic');assert.equal(await l('#realistic').getAttribute('aria-pressed'),'true');const during=await sample();assert(!during.equals(before),'No rendered pixels changed');assert.deepEqual((await view()).camera,camera);
await click('#realistic');assert.equal(await l('#realistic').getAttribute('aria-pressed'),'false');assert((await sample()).equals(before),'Default rendered pixels did not restore exactly');
return 'Realistic changed the canvas pixels, restored the standard image exactly and did not move the camera';
});
