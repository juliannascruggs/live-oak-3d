const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,editor,frame,click,l,saved,download,tab,reload}=h;await editor();
const measure=async()=>{await tab('files');const model=glb(await download('#glb')), result={};
 const visit=(i,z=0,s=1)=>{const n=model.nodes[i];z+=(n.translation?.[2]??0)*s;s*=n.scale?.[2]??1;const c=n.extras?.cabinet;
 if(c?.id==='Kitchen/Back base cabinets'&&c.module&&n.mesh!==undefined){assert(!n.rotation||n.rotation.slice(0,3).every(v=>Math.abs(v)<1e-8));const bb=model.meshes[n.mesh].primitives.map(q=>model.accessors[q.attributes.POSITION]);result[c.module+':'+(c.role??'body')]=[z+s*Math.min(...bb.map(b=>b.min[2])),z+s*Math.max(...bb.map(b=>b.max[2]))].map(v=>v/.0254);}
 for(const j of n.children??[])visit(j,z,s);};for(const i of model.scenes[model.scene??0].nodes)visit(i);return result;};
const before=await measure();assert(Object.keys(before).length>=4);
const project=await frame([19,7,-10],[20,2.1,-20]);await p.mouse.click(...await project([18,1.9,-19.199]));assert.match(await l('#selection-label').innerText(),/Back base cabinets/i);
await click('#selected-ace');await l('#ace-request').fill('make it 4 inches shallower');await click('#ace-submit');assert.match(await l('#ace-result').innerText(),/depth|shallower/i);
const changes=(await saved()).cabinets,after=await measure();assert.deepEqual(Object.keys(after),Object.keys(before));
for(const [id,[rear,front]] of Object.entries(before)){assert(Math.abs(after[id][0]-rear)<.125,`${id}: rear moved`);assert(Math.abs(after[id][1]-front+4)<.125,`${id}: front did not retreat 4 inches`);}
await reload();assert.deepEqual((await saved()).cabinets,changes);assert.deepEqual(await measure(),after);
return `All ${Object.keys(after).length} cabinet/counter segments moved four inches at the front only and persisted on reload`;
});
