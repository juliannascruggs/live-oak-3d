const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const studio=await require('./cabinet-fixture.cjs').drawCabinets(h);const {l,click,download}=h;await l('#ki-section-kind').selectOption('island');const before=(await studio()).sections[0];
if(!await l('#ki-text').isVisible())await click('#ki-ideas > summary');await l('#ki-text').fill('warm moody walnut and steel');await click('#ki-form button[type=submit]');assert.match(await l('#ki-name').innerText(),/Warm stainless/i);await click('#ki-apply');const after=(await studio()).sections[0];assert.equal(after.idea,'warm-stainless');assert.match(after.line,/walnut/);assert.notEqual(after.meshColors[0],before.meshColors[0]);assert.notEqual(after.meshColors.at(-1),before.meshColors.at(-1));
const entries=require('./zip.cjs').zipEntries(await download('#cs-plan'));const csv=[...entries].find(([n])=>n.endsWith('.csv'))?.[1].toString();assert(csv&&/Semihandmade/.test(csv)&&/steel/i.test(csv)&&/Trade application/.test(csv));await click('#ki-undo');assert.deepEqual((await studio()).sections[0],before);
return 'Walnut and steel idea changed both cabinet and top meshes, exported sourced BOM, and undid cleanly';
});
