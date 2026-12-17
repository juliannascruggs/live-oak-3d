const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.editor();await h.tab('files');
assert(await h.p.getByRole('button',{name:/render (a )?walkable/i}).isVisible(),'No public action to generate a walkable render; Open baked model needs a file from elsewhere');
need(false,'Authorized scratch renderer and independent reference artifact required');
});
