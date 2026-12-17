const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.editor();await h.tab('files');
assert(await h.p.getByRole('button',{name:/share (this )?(render|revision)/i}).isVisible(),'No public action to share an exact rendered revision');
need(false,'Authorized scratch render with known artifact digest required for a real shared-link round trip');
});
