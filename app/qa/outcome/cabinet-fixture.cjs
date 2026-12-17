const assert=require('node:assert/strict');
async function drawCabinets(h){await h.editor();const project=await h.frame([10,25,5],[18,0,-15]);await h.tab('cabinets');await h.wait(()=>document.querySelector('#cs-line option'));await h.click('#cs-draw');
const a=await project([12,0,-11]),b=await project([20,0,-11]);await h.p.mouse.move(...a);await h.p.mouse.down();await h.p.mouse.move(...b,{steps:16});await h.p.mouse.up();const studio=()=>h.p.evaluate(()=>qaCabStudio());
await h.wait(()=>qaCabStudio().sections.length===1);assert((await studio()).sections[0].len>=30);return studio;}
module.exports={drawCabinets};
