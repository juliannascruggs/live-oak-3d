const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,p,point,download,reload,view}=h;await editor();await tab('cabinets');await click('#cabinets [data-tab=island-sculpt]');await click('#is-draw');
const [cx,cy]=await point(.5,.48), b=await l('#viewport canvas').boundingBox();const xy=Array.from({length:61},(_,i)=>{const t=i*Math.PI/30,k=1+.035*Math.sin(t*7);return [cx+b.width*.16*Math.cos(t)*k,cy+b.width*.064*Math.sin(t)*k];});
await p.mouse.move(...xy[0]);await p.mouse.down();for(const a of xy.slice(1))await p.mouse.move(...a);await p.mouse.up();assert.match(await l('#is-choice').innerText(),/1 \/ [234]/);
await click('#is-3d');await l('#is-text').fill('stadium island, 10 feet long, 3 inch thick top');await click('#is-words button[type=submit]');assert.match(await l('#is-parts').innerText(),/120 ×/);assert.match(await l('#is-checks').innerText(),/42 in target|modeled obstacle/);
const report=JSON.parse(await download('#is-export'));assert.equal(report.spec.family,'stadium');assert.equal(report.spec.w,3048);assert.equal(report.spec.thickness,76.2);await click('#is-apply');const added=(await view()).objects.find(o=>o.sculpt);assert.equal(added.w,120);await reload();const restored=(await view()).objects.find(o=>o.sculpt);assert(restored,'Sculpted island missing on reopen');assert.deepEqual(JSON.parse(JSON.stringify(restored.sculpt)),JSON.parse(JSON.stringify(added.sculpt)),'Sculpt specification changed on reopen');assert(Math.hypot(restored.x-added.x,restored.z-added.z)<1/12,'Island shifted by an inch or more on reopen');
return 'Traced an oval, applied 10-ft stadium with 3-in top, checks visible, decoded report dimensions and exact geometry settings replay';
});
