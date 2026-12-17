const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.editor();
for(const domain of ['www.designease.org','www.designease.com']){
 const r=await h.p.goto(`https://${domain}/`,{waitUntil:'domcontentloaded',timeout:12000}).catch(e=>{throw Error(`${domain} did not redirect to the editor (${e.message.split('\n')[0]})`);});
 assert(r?.ok()&&new URL(h.p.url()).origin==='https://designease.org',`${domain} did not redirect to canonical DesignEase`);
}
return 'Cold studio login and editor opened and both requested www aliases actually arrived at canonical site';
});
