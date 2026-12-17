const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,editor,tab,click,l,view,saved,reload,point}=h;await editor();
const labels=()=>l('#history-list button').allTextContents();const active=()=>l('#history-list [aria-current=step]').innerText();
await tab('add');await l('#object-type').selectOption('furniture');await l('#object-label').fill('QA history block');await click('#object-form button[type=submit], #object-form button.primary');
const original=(await view()).objects[0];assert.equal(original.label,'QA history block');
await tab('materials');await l('#surface').selectOption('floors');await l('#finish').selectOption('walnut');await click('#material-form button.primary');assert.equal((await view()).finishes.floors.key,'walnut');
await tab('yard');await click('#yard [data-add=plant]');assert.equal((await view()).objects.length,2);
await tab('history-panel');const before=await labels();const last=await active();
await click('#tool-close');const [x,y]=await point(.25,.35);const camera=(await view()).camera;await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+90,y+20,{steps:8});await p.mouse.up();assert.notDeepEqual((await view()).camera,camera);
await tab('files');await click('#save');await tab('history-panel');assert.deepEqual(await labels(),before);
await l('#history-list button').first().click();assert.equal((await view()).objects.length,0);assert.notEqual((await view()).finishes.floors.key,'walnut');
await l('#history-list button').last().click();assert.equal(await active(),last);assert.deepEqual((await view()).objects[0],original);assert.equal((await view()).objects.length,2);assert.equal((await view()).finishes.floors.key,'walnut');
await reload();await tab('history-panel');assert.equal(await active(),last);assert.equal((await view()).objects.length,2);
await l('#history-list button').first().click();await tab('yard');await click('#yard [data-add=tree]');await tab('history-panel');assert.equal(await l('#history-list button[data-future=true]').count(),0);assert.equal((await view()).objects[0].type,'tree');
return 'Three mixed edits undo/redo together; camera and Save create no rows; reload restores cursor; alternate edit drops redo tail';
});
