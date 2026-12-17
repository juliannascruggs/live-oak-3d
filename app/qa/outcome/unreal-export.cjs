const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,download}=h;await editor();await tab('add');await l('#object-type').selectOption('furniture');await l('#object-label').fill('QA export block');await l('#object-w').fill('48');await click('#object-form button.primary');
await tab('files');const model=glb(await download('#glb'));const node=model.nodes.find(n=>n.name==='QA export block');assert(node,'Edited block not in GLB');assert(model.nodes.some(n=>n.scale?.every(v=>Math.abs(v-.3048)<1e-7)),'GLB did not declare ft-to-m scale');
const zip=await download('#unreal');assert.equal(zip.readUInt32LE(),0x04034b50);assert(zip.includes('design.glb')&&zip.includes('build_level.py'));
return 'Edited geometry appeared in decoded metric GLB and browser downloaded Unreal import package (not an Unreal import test)';
});
