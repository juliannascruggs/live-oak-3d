const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.go();need(false,'Learning has no public trigger or observable score; needs a frozen, publishable held-out cohort and a paired before/after public model');
});
