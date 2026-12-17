const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,frame,tab,click,l,p,wait,download}=h;await editor();const project=await frame([10,25,5],[18,0,-15]);await tab('bloom');await click('#bl-draw');
const a=await project([12,0,-11]),b=await project([17,0,-14]);await p.mouse.move(...a);await p.mouse.down();await p.mouse.move(...b,{steps:10});await p.mouse.up();await click('#bl-go');await p.waitForFunction(()=>qaBloom().ideas?.some(x=>x.state==='ready')||qaBloomPiece(),null,{timeout:45000}).catch(async()=>{throw Error('No fabrication-ready Bloom: '+await l('#bl-step').innerText());});assert(!await l('#bl-made').isVisible());
await l('#bl-planter-h').fill('24');await l('#bl-planter-h').press('Tab');assert.equal(await p.evaluate(()=>qaBloom().ideas[qaBloom().cur].s.planter.heightIn),24);
const entries=require('./zip.cjs').zipEntries(await download('#bl-generate'));assert(entries.has('build-sheet.html')&&entries.has('steel-base.txt'));assert([...entries.keys()].some(n=>n.startsWith('pieces/stem'))&&[...entries.keys()].some(n=>n.startsWith('pieces/flower')));
for(const [n,b] of entries){if(!n.endsWith('.stl'))continue;const tri=b.readUInt32LE(80);assert.equal(b.length,84+tri*50);const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];for(let i=0;i<tri;i++)for(let j=0;j<3;j++)for(let k=0;k<3;k++){const v=b.readFloatLE(96+50*i+12*j+4*k);min[k]=Math.min(min[k],v);max[k]=Math.max(max[k],v);}assert(max.every((v,k)=>v-min[k]<=240.1),`${n} exceeds 240mm envelope`);}
assert.match(entries.get('build-sheet.html').toString(),/PolyJet/);return 'Downloaded real fabrication ZIP with steel base, build sheet and decoded printable stem/flower pieces within 240 mm';
});
