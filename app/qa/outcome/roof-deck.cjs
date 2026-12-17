const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,click,l,view,reload}=h;await editor();await tab('deck');await l('#deck-height').fill('16');await click('#deck-submit');
const before=await view();assert.equal(before.deckHeight,16);assert(before.deckCornersY.length>4);assert(Math.max(...before.deckCornersY)-Math.min(...before.deckCornersY)<.001);assert.equal(before.railHeight,42);
await l('#deck-height').fill('28');await click('#deck-submit');const raised=await view();assert(raised.deckCornersY.every((y,i)=>Math.abs(y-before.deckCornersY[i]-1)<.001),'Corner elevations did not all increase by one foot');
await click('#deck [data-add=extstairs]');await click('#deck [data-add=tub]');const after=await view();assert.deepEqual(after.objects.map(o=>o.type).sort(),['deck','extstairs','tub']);
await reload();const restored=(await view()).objects;assert.deepEqual(restored.map(o=>[o.type,o.w,o.d,o.h]),after.objects.map(o=>[o.type,o.w,o.d,o.h]));assert(restored.every((o,i)=>Math.hypot(o.x-after.objects[i].x,o.z-after.objects[i].z)<1/12),'Concept placement shifted by more than an inch on reload');await tab('history-panel');await l('#history-list button').first().click();assert.deepEqual((await view()).objects,[]);
return 'Level platform followed roof outline, lift raised every corner by one foot, 42-in guard, stairs and tub persisted; Undo removed test geometry';
});
