const {assert,need,glb,single}=require('./harness.cjs');
module.exports=single(module,async h=>{
await h.editor();await h.tab('files');const button=h.p.getByRole('button',{name:/generate (a )?(video )?tour|download.*mp4/i});assert(await button.isVisible(),'No public video tour export action in Files');
const [file]=await Promise.all([h.p.waitForEvent('download',{timeout:120000}),button.click()]);const bytes=await require('node:fs/promises').readFile(await file.path());assert.equal(bytes.toString('ascii',4,8),'ftyp');assert(bytes.includes('moov')&&bytes.includes('mdat'));
return 'Generated a downloadable MP4 containing movie metadata and media';
});
