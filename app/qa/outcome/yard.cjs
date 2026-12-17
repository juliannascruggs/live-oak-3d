const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,click,l,view,reload}=h;await editor();await tab('yard');await click('#yard [data-add=plant]');
const tree=[52,8.6], plant=(await view()).objects.at(-1);assert.equal(plant.type,'plant');
const distance=([x,z])=>Math.hypot(x-tree[0],z-tree[1]);assert.match(await l('#tree-distance').innerText(),new RegExp('^'+distance([plant.x,plant.z]).toFixed(1)+' ft from Bouldin'));
await l('#fence-l').fill('18');await click('#fence-form button');const fence=(await view()).objects.at(-1);assert.equal(fence.type,'fence');assert.equal(fence.w,216);
const check=async o=>{const ux=Math.cos(o.turn*Math.PI/2),uz=-Math.sin(o.turn*Math.PI/2),d=Math.max(-9,Math.min(9,(tree[0]-o.x)*ux+(tree[1]-o.z)*uz));const expected=distance([o.x+ux*d,o.z+uz*d]).toFixed(1), shown=await l('#tree-distance').innerText();assert(shown.startsWith(expected+' ft from Bouldin'),`Expected ${expected} ft after fence orientation ${o.turn}; UI said: ${shown}`);};
await check(fence);await click('#rotate');const after=await view(), state=await h.saved(), rotation=state.directEdits.find(e=>e.kind==='rotate');assert(rotation||after.objects.at(-1).turn!==fence.turn,'Fence did not rotate');await check({...fence,turn:fence.turn+(rotation?-rotation.degrees/90:after.objects.at(-1).turn-fence.turn)});await reload();assert.deepEqual((await h.saved()).directEdits,state.directEdits);assert((await view()).objects.every((o,i)=>Math.hypot(o.x-after.objects[i].x,o.z-after.objects[i].z)<1/12),'Placement shifted by over one inch on reopen');
return 'Plant and 18-ft fence match independently calculated clearance from the existing tree, including after rotation; positions survive reload';
});
