const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
const {p,l,editor,click,view,tab}=h;await editor();await click('#cut');await click('#walk');
const start=await view();assert(Math.abs(start.camera[1]-5.5)<.05,'Walk did not spawn on the ground');
await p.keyboard.down('w');try{await p.waitForTimeout(1500);}finally{await p.keyboard.up('w');}
const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));const walked=dist(start.camera,(await view()).camera);assert(walked>=3&&walked<7,`W moved ${walked.toFixed(2)} ft, expected 3–7 ft`);
await click('#reset'); const at=(await view()).camera, box=await l('#joystick').boundingBox();assert(box);
const c=await p.context().newCDPSession(p);await c.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:box.x+box.width/2,y:box.y+box.height*.17}]});
try{await p.waitForTimeout(1500);}finally{await c.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});}
const moved=dist(at,(await view()).camera);assert(moved>2.8&&moved<7,`Touch moved ${moved.toFixed(2)} ft, expected 2.8–7 ft`);
await click('#orbit');await tab('materials');const before=(await view()).camera;await l('#surface').selectOption('floors');await l('#finish').selectOption('walnut');await click('#material-form button.primary');assert.equal((await view()).finishes.floors.key,'walnut');assert.deepEqual((await view()).camera,before);
return `Ground-floor spawn, W moved ${walked.toFixed(2)} ft, joystick ${moved.toFixed(2)} ft; applying walnut left the camera stationary`;
}, {touch:true});
