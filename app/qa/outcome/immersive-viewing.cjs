const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.editor();
const xl=h.p.getByRole('button',{name:/enter (vr|ar|immersive)|view.*(headset|augmented reality)/i});
if(!await xl.isVisible()){await h.click('#tool-toggle');assert(await xl.isVisible(),'Public editor exposed no immersive-view entry on this browser');}
need(false,'Life-size verification needs a compatible physical AR/VR device and scale reference');
});
