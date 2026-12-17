const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const studio=await require('./cabinet-fixture.cjs').drawCabinets(h);const {l,click,download,reload,tab}=h;
await l('#cs-text').fill('make it floor to ceiling pantry slab cabinets');await click('#cs-ask button');const pantry=(await studio()).sections[0];assert.equal(pantry.height,'ceiling');assert(pantry.rowsOut.tall&&pantry.rowsOut.ttop);
await l('#cs-line').selectOption('ikea-enkoping-white-wood-effect');await l('#cs-len').fill('96');await l('#cs-len').press('Tab');const updated=(await studio()).sections[0];assert.equal(updated.len,96);assert(updated.bom.total>0);
await reload();assert.deepEqual((await studio()).sections[0].rowsOut,updated.rowsOut);await tab('cabinets');await l('#cs-list button').first().click();const entries=require('./zip.cjs').zipEntries(await download('#cs-plan'));const csv=[...entries].find(([n])=>n.endsWith('.csv'))?.[1].toString();const json=[...entries].find(([n])=>n.endsWith('.json'))?.[1];assert(csv&&json);assert(csv.includes('SKU'));assert(JSON.parse(json).length);
return 'Drew fitted pantry, set 96-in SKU-backed layout, reopened exact module widths and decoded plan CSV/JSON';
});
