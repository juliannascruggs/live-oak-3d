// Her exact Dec 17 15:08 action: island moved in 3D, then Plan > paint over the island > her sentence > Tell Ace.
const {assert,single}=require('./harness.cjs');
const TEXT="Put the kitchen island in it's original position from the original floorplan";
module.exports=single(module,async h=>{
 const {p,l,click,frame,editor,saved}=h;await editor();
 const xy=await frame([19.2,8,-7],[19.2,2.5,-14]);
 await p.mouse.click(...await xy([18.7,3.045,-13.4]));
 assert.match(await l('#selection-label').innerText(),/Kitchen island/);
 await p.keyboard.press('Shift+ArrowRight');await click('#rotate');
 const isl=d=>d.directEdits.filter(o=>o.target==='0:cabinet:island'&&['move','rotate'].includes(o.kind));
 const before=await saved();assert.ok(isl(before).length>=2,'island not moved');
 await click('#ground');await click('#plan-toggle');
 const map=l('#plan-map');
 // Paint a stroke along the island, as in her screenshot.
 const pts=await map.evaluate((s,p)=>p.map(([x,z])=>new DOMPoint(x,z).matrixTransform(s.getScreenCTM()).toJSON()),[[15.5,-14.6],[18,-14.6],[21,-14.6],[23,-14.6],[23,-13.6],[15.5,-13.6]]);
 await p.mouse.move(pts[0].x,pts[0].y);await p.mouse.down();for(const q of pts.slice(1))await p.mouse.move(q.x,q.y,{steps:8});await p.mouse.up();
 const scope=(await l('#plan-selection').textContent()).trim();
 assert.match(scope,/Island/i,'paint did not touch the island: '+scope);
 await l('#plan-request').fill(TEXT);
 const t0=Date.now();await click('#plan-send');
 await p.waitForFunction(()=>/\S/.test(document.querySelector('#plan-result').textContent),null,{timeout:20000});
 const ms=Date.now()-t0,msg=(await l('#plan-result').textContent()).trim();
 assert.match(msg,/Restored the kitchen island to its original position/,msg);
 assert.ok(ms<1500,`${ms} ms`);
 const after=await saved();assert.equal(isl(after).length,0,'island still moved');
 assert.equal(after.history.cursor,before.history.cursor+1);
 assert.equal(await l('#plan-request').inputValue(),'');
 await click('#plan-undo');assert.equal(isl(await saved()).length,isl(before).length,'Undo did not bring the move back');
 return `Painted the island in Plan, typed her exact sentence: "${msg}" in ${ms} ms; one History step; Undo restores the move.`;
});
