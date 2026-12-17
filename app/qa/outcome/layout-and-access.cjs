const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,editor,l,tab,tool,click,see,point}=h;
await editor();await see('#tool-toggle');await see('button[data-tab=ace]');
const names=await l('#tool-directory .tool-items button[data-tab]:not([hidden])').evaluateAll(es=>es.map(e=>e.dataset.tab));assert(names.length>=12,'Grouped tools missing');
for(const id of names) {if(id==='island-sculpt')continue;await tab(id);assert(await l('#'+id).isVisible(),id);}
await tool('#measure');await see('#measure-panel');await click('#tool-close');await point(.5,.5);
assert.equal(await l('#view #selected-panel').count(),0);assert.equal(await l('input[type=password]').count(),0);
return `${names.length} grouped editor tabs inventoried; each direct tab and Measure opened; canvas unobstructed and no password prompt`;
});
