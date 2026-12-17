const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,frame,tab,l,click,p,saved,reload,download}=h;await editor();const project=await frame([14,5.5,-6],[30,5,-6]);
await click('#tool-toggle');await click('[aria-controls=group-design]');assert(await l('[data-tab=edit-surfaces]').isVisible(),'Edit surfaces is hidden from the public Design menu');await tab('edit-surfaces');await p.mouse.click(...await project([26,5,-6]));assert(await l('#selected-surfaces li').count(),'No model surface selected');await click('#edit-surfaces summary');await l('#surface-add [name=w]').fill('60');await click('#surface-add button');
await l('#surface-text').fill('This is a kitchen island');await click('#surface-command button');assert.match(await l('#selected-surfaces').innerText(),/kitchen island/i);
await tab('files');const model=glb(await download('#glb'));assert(model.nodes.some(n=>n.extras?.semanticLabel==='kitchen island'));assert(model.nodes.some(n=>n.name==='Stone island top'));
const operations=(await saved()).surfaceOps;await reload();assert.deepEqual((await saved()).surfaceOps,operations);
return 'Surface selection produced a 60-in labeled island with stone top in GLB; edits persisted';
});
