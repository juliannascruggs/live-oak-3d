const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,frame,p,see,l,click,view,wait}=h;await editor();const project=await frame([14,5.5,-6],[30,5,-6]);
for (const pt of [[26,5,-6],[25,4,-3],[25,4,-8],[26,5,-10],[26,5,-2],[24,5,-4]]) {await p.mouse.dblclick(...await project(pt));if(await l('#wf-chat').isVisible())break;}assert(await l('#wf-chat').isVisible(),'Interior wall double-click did not open Wall finishes at the fixture points');const before=await view();await l('#wf-text').fill('venetian plaster in warm white under $3000');await click('#wf-form button[type=submit]');await wait(()=>qaWall().options?.length>0);let result=await p.evaluate(()=>qaWall());assert(result.faces[0].area>5);assert.equal(result.options[0].cat,'specialty_plaster');assert(result.preview>0);
await l('#wf-text').fill('I want this wall to be a line of steel rods');await click('#wf-form button[type=submit]');await wait(()=>qaWall().options?.[0]?.cat==='metal');result=await p.evaluate(()=>qaWall());assert.match(result.options[0].id,/round-bar/);await p.keyboard.press('Escape');assert(!await l('#wf-chat').isVisible());assert.deepEqual((await view()).finishes,before.finishes);
return 'Scoped wall preview applied plaster then steel-rod alternative to a measured face; Escape left committed finishes alone';
});
