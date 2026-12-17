const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tool,click,l}=h;await editor();await tool('#measure');await click('#front-view');
await click('button[aria-label="Front wall west corner"]');assert.equal(await l('#measure-result').evaluate(e=>e.value),'Pick the second point');
await click('button[aria-label="Front wall east corner"]');const val=await l('#measure-result').evaluate(e=>e.value);assert.equal(val,'59′ 9″','Surveyed front wall is 59.75 ft');
await click('#clear-measure');assert.equal(await l('#measure-result').evaluate(e=>e.value),'Pick the first point');
return 'Two front wall corner taps measured 59 ft 9 in against the plan reference; clearing resets the measurement';
}, {touch:true});
