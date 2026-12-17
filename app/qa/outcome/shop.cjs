const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {editor,tab,l,click,p}=h;await editor();await tab('shop');const search='Fisher Paykel 36 inch induction range OR36SDI6X1';await l('#shop-query').fill(search);
const result=p.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/search')&&r.url().includes('OR36SDI6X1'),{timeout:15000}).catch(()=>null);await click('#shop-submit');const res=await result;assert(res?.ok(),`Retailer lookup did not return a working result: ${await l('#shop-found').innerText()}`);
await l('#shop-results article').filter({hasText:/OR36SDI6X1/i}).first().waitFor({timeout:10000});
const card=l('#shop-results article').filter({hasText:/OR36SDI6X1/i}).first();assert(await card.locator('a[href^="https:"]').count(),'No retailer link on real product result');
return 'Live non-catalog search returned a rendered, sourced match for the specified model';
});
