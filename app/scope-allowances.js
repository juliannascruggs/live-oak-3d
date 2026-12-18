import {proposalPlan} from './proposal-plan.js';
import {plan,litSet} from './bloom.js';
import {PARTS,STYLES} from './bloom-data.js';

export const BLOOM_BOX=Object.freeze({W:3,H:5,D:3});
const length=w=>Math.hypot(w.b[0]-w.a[0],w.b[1]-w.a[1]);
const wallKey=w=>[w.a,w.b].map(p=>p.map(v=>v.toFixed(3)).join(',')).sort().join(':');
const dollars=([a,b])=>[Math.floor(a/10)*10,Math.ceil(b/10)*10];

export function roomAllowances(h,program){
 if(!h.planEdits)return [];
 const baseline=proposalPlan({...h,planEdits:undefined},program),actual=h.plan??proposalPlan(h,program),rows=[];
 for(const [i,edit] of Object.entries(h.planEdits)){
  const before=baseline.levels[i],after=actual.levels[i];if(!before||!after)continue;
  const bedroom=`${i}:added-bedroom`,original=new Set(before.partitions.map(wallKey));
  if(edit.resize){
   const room=after.rooms.find(r=>r.id===edit.resize.id);
   if(room){
    const wall=after.partitions.filter(w=>w.room!==bedroom&&!original.has(wallKey(w))).reduce((s,w)=>s+length(w),0);
    const prior=before.rooms.find(r=>r.id===room.id),fixtures=room.fixtures.filter(f=>!prior?.fixtures.some(p=>p.kind===f.kind&&p.rect.every((v,j)=>Math.abs(v-f.rect[j])<.001)));
    const wet=fixtures.filter(f=>f.kind!=='counter').length, counter=fixtures.some(f=>f.kind==='counter');
    rows.push({id:`room:resize:${i}`,label:`Resize ${room.name}`,range:dollars([wall*24+wet*350+(counter?250:0),wall*52+wet*950+(counter?700:0)]),basis:`${Math.round(wall)} linear ft of changed partitions × $24–$52/ft over the standard layout${wet?`; ${wet} moved bath fixture(s) × $350–$950`:''}${counter?'; $250–$700 counter reconfiguration':''}. No added conditioned area. Planning allowance; verify trade scope.`,source:'partition'});
   }
  }
  if(edit.split&&after.rooms.some(r=>r.id===bedroom)){
   const wall=after.partitions.filter(w=>w.room===bedroom).reduce((s,w)=>s+length(w),0);
   rows.push({id:`room:bedroom:${i}`,label:'Added bedroom',range:dollars([wall*24+1600,wall*52+4200]),basis:`${Math.round(wall)} linear ft of new partitions × $24–$52/ft, plus $1,600–$4,200 allowance for door, closet and egress window. No added conditioned area. Window and code compliance not verified.`,source:'partition'});
  }
  if(edit.names&&Object.keys(edit.names).length)rows.push({id:`room:swap:${i}`,label:'Bedroom labels swapped',range:[0,0],basis:'Names swapped only. No partitions, doors or fixtures moved.'});
 }
 return rows;
}

export function bloomAllowances(b){
 const s=b?.settings;if(!s||!STYLES[s.style]||!Number.isFinite(s.seed)||!s.planter||!s.flowers)return null;
 const {W,H,D}=BLOOM_BOX,P=plan(BLOOM_BOX,s,false),heads=P.blooms.length,lights=litSet(P,s).size;
 if(!Number.isFinite(P.baseH)||!heads)return null;
 const steel=W*D+2*(W+D)*P.baseH,spines=Math.ceil(heads*Math.ceil((H-P.baseH)/2.8)/5);
 const parts=spines*PARTS.spine.each+(lights?Math.ceil(lights/10)*PARTS.pixel.each+Math.ceil(lights*(H/3.28+.35))*PARTS.wire.each+lights*PARTS.plug.each+PARTS.driver.each+(lights<=40?PARTS.supplySmall.each:Math.ceil(lights/110)*PARTS.supplyBig.each):0);
 return [
  {id:'bloom:fabrication',label:'Bloom · fabrication',range:dollars([steel*45+heads*35,steel*90+heads*95]),basis:`3 × 3 ft black steel base, ${Math.round(P.baseH*12)} in tall (${Math.round(steel)} sq ft of shell); ${heads} printed flower and stem assemblies in a 5 ft design. Shop-rate allowance, not a fabrication quote.`},
  {id:'bloom:parts',label:'Bloom · spines & lighting parts',range:dollars([parts*1.08,parts*1.3]),basis:`${heads} stem assemblies, ${lights} lit heads. Allowance from the Bloom parts list (Dec 2026), with 8–30% for tax and incidentals.`,source:'bloomParts'},
  {id:'bloom:install',label:'Bloom · assembly & installation',range:dollars([2*(3+heads*.08+lights*.05)*65,2*(5+heads*.16+lights*.1)*115]),basis:'Two installers; bench assembly and on-site set/anchor allowance. New circuits, trenching, engineered footing and outdoor electrical approval not priced.'},
 ];
}
