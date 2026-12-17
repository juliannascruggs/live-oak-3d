const {execFileSync}=require('node:child_process');
const {homedir}=require('node:os');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const origin='https://designease.org';
const endpoint='https://api.designease.org/house3d-api/owner-ace';
const key='designease-owner-ace-v1';
const sha=body=>createHash('sha256').update(body).digest('hex');
let session;
function studioRequest(r){
 if(r.url()!==endpoint)return false;
 if(r.method()==='OPTIONS')return true;
 if(r.method()!=='POST')return false;
 try{return ['unlock','editor'].includes(r.postDataJSON().action);}catch{return false;}
}
// No auth material is printed, put on disk, or accepted from the caller.
async function studioLogin(page,{fresh=false}={}){
 if(new URL(page.url()).origin!==origin||!await page.locator('#studio-entry').count())return null;
 const response=page.waitForResponse(r=>r.url()===endpoint&&r.request().method()==='POST'&&r.request().postDataJSON().action==='editor',{timeout:60000});
 // Suppress an unhandled rejection if the form or the vault fails first.
 response.catch(()=>{});
 if(session&&!fresh){
  await page.evaluate(([key,token])=>localStorage.setItem(key,token),[key,session]);
  await page.reload({waitUntil:'domcontentloaded'});
 }else if(await page.locator('input[type=password]').isVisible()){
  let secret;
  try{secret=execFileSync(join(homedir(),'.hermes/bin/op-cli'),['read','op://Ace/kktnubehmvicov7zefnndug2n4/password'],{encoding:'utf8',timeout:20000,stdio:['ignore','pipe','ignore']}).trim();}catch{throw Error('Could not read the DesignEase studio password from 1Password');}
  assert(secret,'The DesignEase studio password is empty');
  try{await page.locator('input[type=password]').fill(secret);}catch{throw Error('Could not fill the studio password form');}finally{secret=undefined;}
  await page.getByRole('button',{name:'Open studio',exact:true}).click();
 }
 const result=await response;assert(result.ok(),`Studio editor returned HTTP ${result.status()}`);
 const {html}=await result.json();assert(typeof html==='string'&&html.startsWith('<!doctype html>'),'Invalid studio payload');
 await page.locator('#scene-address:visible, body[data-ready=true] #viewport canvas:visible').first().waitFor({state:'visible',timeout:45000});
 session=await page.evaluate(key=>localStorage.getItem(key),key);
 return sha(html);
}
module.exports={studioLogin,studioRequest};
