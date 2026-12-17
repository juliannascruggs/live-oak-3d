const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.editor();await h.click('button[data-tab=ace]');
need(false,'No authorized disposable inbox/executor; unknown instructions can notify the real owner, so no submission was made');
});
