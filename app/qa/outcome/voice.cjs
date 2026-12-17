const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,p,view}=h;await editor();
// Real permission denial, not injected recognition or a fake transcript.
const c=await p.context().newCDPSession(p);await c.send('Browser.setPermission',{origin:new URL(h.base).origin,permission:{name:'microphone'},setting:'denied'});
await tab('cabinets');await click('#cabinets [data-tab=island-sculpt]');await click('#is-mic');await p.waitForFunction(()=>/microphone|unsupported|type|permission|record/i.test(document.querySelector('#is-status').textContent));
assert(await l('#is-text').isEditable(),'Type fallback must stay editable');await l('#is-text').fill('This is a kitchen island');assert.equal(await l('#is-text').inputValue(),'This is a kitchen island');
return 'Microphone denial left an editable typed-command fallback (no speech-to-edit claim)';
});
