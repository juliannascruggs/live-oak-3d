const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,go,l,click}=h;await go();const address=process.env.QA_RECONSTRUCTION_ADDRESS;
need(address,'No approved new address with independently documented, publishable source plans provided');
await l('#scene-address').fill(address);await click('#scene-form button[type=submit]');
await p.waitForFunction(()=>!document.querySelector('main').hidden||!document.getElementById('lot-preview').hidden,null,{timeout:90000});
assert(await l('main #viewport canvas').isVisible(),'Public lookup returned a lot, not the existing editable house');await click('#both');assert(await l('#both').getAttribute('aria-pressed')==='true');
return 'Existing two-story house opened from new address (plan-to-model registration not covered)';
}, {lot:true});
