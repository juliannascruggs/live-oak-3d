const {studioLogin,studioRequest}=require('./studio-login.cjs');
const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,editor,go,tab,click,l,view,saved,reload,download,ready}=h;await editor();
await tab('add');await l('#object-type').selectOption('furniture');await l('#object-label').fill('QA portable block');await click('#object-form button.primary');
await tab('files');await click('#save');const backup=await download('#json'),snapshot=JSON.parse(backup);assert.equal(snapshot.objects[0].label,'QA portable block');assert(snapshot.history.entries.length>=2);
await reload();assert.deepEqual((await view()).objects,snapshot.objects);
// Destroy this context's copy using the normal scene controls; a blank model proves the import isn't reusing it.
await go();await click('#scene-list button:text-is("Rename")');await l('#scene-name').fill('QA portable scene');await click('#scene-confirm');assert.equal(await l('#scene-list a').innerText(),'QA portable scene');
await click('#scene-list button:text-is("Delete")');await click('#scene-cancel');assert(await l('#scene-list a').isVisible());
await click('#scene-list button:text-is("Delete")');await click('#scene-confirm');assert.equal(await l('#scene-list a').count(),0);assert.equal(await saved(),null);
const fresh=await p.context().browser().newContext({serviceWorkers:'block'});try{
 await fresh.route('**/*',r=>(studioRequest(r.request())||['GET','HEAD'].includes(r.request().method()))?r.continue():r.abort());
 const q=await fresh.newPage();await q.goto(h.base);await studioLogin(q);await Promise.all([q.waitForNavigation(),q.locator('#scene-list a').click()]);await studioLogin(q);await q.locator('[data-ready=true] canvas').first().waitFor();assert.equal(await q.evaluate(()=>designView().objects.length),0);
 for (const s of ['#tool-toggle','[aria-controls=group-project]','[data-tab=files]']) await q.locator(s).click();
 await q.locator('#json-file').setInputFiles({name:'qa.json',mimeType:'application/json',buffer:backup});await q.waitForFunction(()=>designView().objects.length===1);
 assert.deepEqual(await q.evaluate(()=>designView().objects),snapshot.objects);
 assert.deepEqual(await q.evaluate(()=>JSON.parse(localStorage.getItem('live-oak-design-v1')).history),snapshot.history);
}finally{await fresh.close();}
return 'Browser save/reload, rename, confirm-only deletion, portable JSON import into a clean browser with matching geometry and history';
});
