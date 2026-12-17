import {floorWaste} from './floor-pattern.js';
import {shopProduct} from './shop-catalog.js';
export const TAX=8.25;
export const RATES={
 cabinet:['RTA cabinet installation','ea',150,187.5,225,'https://handymaninstall.com/cabinet-installation/cost-guide-austin-tx','Austin; $500 minimum excluded'],
 cabinetDemo:['Cabinet removal','lf',15,17.5,20,'https://www.angi.com/articles/cabinet-removal-cost.htm','National benchmark, local quote needed'],
 floor:['Hardwood installation','sq ft',4.5,5,5.5,'https://ccfaustin.com/blog/hardwood-floor-installation-cost-austin-tx-2026','Austin glue-down only'],
 floorDemo:['Floor removal','sq ft',2,2,2,'https://ccfaustin.com/blog/hardwood-floor-installation-cost-austin-tx-2026','Austin; $225 dump fee excluded'],
 range:['Range installation','ea',250,250,250,'https://www.theappliancefamily.com/installation/range-oven','Austin; existing hookups only'],
};
export const RATE_DATE='2026-12-14';
export const money=n=>Math.round((n+Number.EPSILON)*100)/100;
export function calculate(row,tax=TAX){
 const qty=row.qty*(1+row.waste/100),buyQty=row.coverage?Math.max(row.minCases??0,Math.ceil(qty/row.coverage-1e-10)):qty;
 const material=row.price==null?null:money(buyQty*row.price);
 const labor=row.rate==null?null:money(row.laborQty*row.rate);
 const salesTax=material==null?null:money(material*tax/100);
 return {...row,buyQty,material,labor,salesTax,total:money((material??0)+(labor??0)+(salesTax??0)),incomplete:material==null||labor==null};
}
const number=(v,max=1e7)=>typeof v==='number'&&Number.isFinite(v)&&v>=0&&v<=max;
export function cleanEstimate(data){
 const entries=(v,fn)=>Object.fromEntries(Object.entries(v??{}).slice(0,1500).filter(([k,v])=>k.length<=240&&v&&typeof v==='object').map(([k,v])=>[k,fn(v)]));
 return {tax:number(data?.tax,25)?data.tax:TAX,overrides:entries(data?.overrides,v=>Object.fromEntries(['price','rate','waste','coverage'].filter(k=>number(v[k],k==='waste'?100:1e7)||v[k]===null).map(k=>[k,v[k]])))};
}
// Callers may register model-backed edits not represented by the default collectors.
// Keep records in the design itself so history snapshots replay them, not a parallel log.
export function addLine(design,id,line){(design.estimateLines??={})[id]={...line};}
export function updateLine(design,id,patch){if(Object.hasOwn(design.estimateLines??{},id))Object.assign(design.estimateLines[id],patch);}
export function removeLine(design,id){if(design.estimateLines)delete design.estimateLines[id];}
export function cleanLines(data){
 return Object.fromEntries(Object.entries(data??{}).slice(0,1500).flatMap(([id,r])=>{
  if(!r||id.length>240||typeof r.item!=='string'||!number(r.qty)||!['ea','lf','sq ft'].includes(r.unit))return [];
  const fields=Object.fromEntries(['item','category','url','source','date','laborSource','laborDate','laborUnit','benchmark'].filter(k=>typeof r[k]==='string').map(k=>[k,r[k].slice(0,k.toLowerCase().endsWith('url')||k.toLowerCase().endsWith('source')?4096:200)]));
  for(const k of ['qty','price','rate','laborQty','waste','coverage'])if(number(r[k],k==='waste'?100:1e7))fields[k]=r[k];
  return [[id,{...fields,unit:r.unit}]];
 }));
}
export function estimateRows(design,{modules,rooms,floorArea,finishDefaults,finishLabel,cabinetStudio=[]}){
 const settings=design.estimate??cleanEstimate(), rows=new Map();
 const push=(id,r)=>{
  const product=design.productDetails?.[r.url]??{}, benchmark=RATES[r.benchmark], override=settings.overrides[id]??{};
  const acceptedPrice=product.priceUnit===r.unit||r.unit==='sq ft'&&product.priceUnit==='box'&&product.coverage>0;
  const row={id,category:'Other',unit:'ea',qty:1,...r,price:r.price??(acceptedPrice?product.price:null),source:r.source??(acceptedPrice?r.url:''),date:r.date??(acceptedPrice?product.priceDate:''),coverage:r.coverage??(acceptedPrice&&product.priceUnit==='box'?product.coverage:0)??0,waste:r.waste??0,
   laborQty:r.laborQty??r.qty??1,laborUnit:r.laborUnit??benchmark?.[1]??r.unit??'ea',rate:r.rate??benchmark?.[3]??null,laborSource:r.laborSource??benchmark?.[5]??'',laborDate:r.laborDate??(benchmark?RATE_DATE:'')};
  Object.assign(row,override);
  if(Object.hasOwn(override,'price')){row.source='Entered in studio';row.date='';}
  if(Object.hasOwn(override,'rate')){row.laborSource='Entered in studio';row.laborDate='';}
  const total=calculate(row,settings.tax), fixed=(total.material??0)+(total.salesTax??0);
  total.low=money(fixed+(benchmark&&!Object.hasOwn(override,'rate')?row.laborQty*benchmark[2]:total.labor??0));
  total.high=money(fixed+(benchmark&&!Object.hasOwn(override,'rate')?row.laborQty*benchmark[4]:total.labor??0));
  rows.set(id,total);
 };
 const deleted=new Set((design.directEdits??[]).filter(o=>o.kind==='delete').map(o=>o.target));
 for(const m of modules){if(deleted.has(m.target)||deleted.has(m.legacy))push(`demo:${m.target}`,{category:'Demolition',item:`Remove ${m.name}`,qty:m.actual/12,unit:'lf',price:0,benchmark:'cabinetDemo'});}
 for(const o of design.objects){
  if(deleted.has(`object:${o.id}`))continue;
  const type=o.type, cabinet=type==='cabinet', product=shopProduct(o.shopId);
  push(`object:${o.id}`,{category:cabinet?'Cabinets':type==='appliance'?'Appliances':'Objects',item:o.label,url:o.productUrl??o.finish?.productUrl??'',qty:1,unit:'ea',...(product?{price:product.price,source:product.url,date:product.checked_at}:{}),benchmark:cabinet?'cabinet':type==='appliance'&&/range|oven/i.test(o.label)?'range':undefined});
 }
 const same=(a,b)=>a&&b&&a.key===b.key&&a.w===b.w&&a.l===b.l&&a.productUrl===b.productUrl;
 const floors=new Map();
 for(const r of rooms){
  if(/^stairs?\b/i.test(r.name)||deleted.has(`floor:room:${r.level}:${r.id}`)||design.surfaceOps?.some(o=>o.kind==="delete"&&o.target===`floor:room:${r.level}:${r.id}`))continue;
  const local=`floors/room:${r.level}:${r.id}`,story=`floors/floor:${r.level}`,key=design.scoped[local]?local:design.scoped[story]?story:'floors';
  const f=design.scoped[key]??design.finishes.floors;
  if(!same(f,finishDefaults.floors)){const receipt=f.offer?`${f.offer.price}:${f.offer.coverage}:${f.offer.minCases}:${f.offer.checked}`:'';const k=f.shopId?`product:${f.shopId}${floorWaste(f.pattern)===.15?':15':''}${receipt?':'+receipt:''}`:key;const old=floors.get(k);floors.set(k,{f,qty:(old?.qty??0)+floorArea(r),suffix:key===local?` · ${r.name}`:key===story?` · Floor ${r.level+1}`:''});}
 }
 for(const [id,{f,qty,suffix}] of floors){
  const product=shopProduct(f.shopId), offer=f.offer;
  const wood=/hardwood|wood plank|oak|walnut|herringbone/i.test(`${f.key} ${design.productDetails?.[f.productUrl]?.title??''} ${f.productUrl??''}`);
  push(`finish:${id}`,{category:'Flooring',item:product?`${product.brand} ${product.name}`:`${design.productDetails?.[f.productUrl]?.title??finishLabel(f)}${suffix}`,qty,unit:'sq ft',url:f.productUrl??'',...(product?{price:offer?.price??product.casePrice,coverage:offer?.coverage??product.coverage,minCases:offer?.minCases??product.minCases,source:product.url,date:offer?.checked??product.checked_at}:{}),waste:product?100*floorWaste(f.pattern):wood&&/herringbone/i.test(`${f.key} ${f.productUrl}`)?15:10,benchmark:product?.tile?undefined:product||wood?'floor':undefined});
 }
 for(const [g,f] of [...Object.entries(design.finishes),...Object.entries(design.scoped)]){
  if(!g.startsWith('floors')&&!same(f,finishDefaults[g]))push(`finish:${g}`,{category:'Finishes',item:`${finishLabel(f)} · ${g}`,url:f.productUrl??'',qty:1,unit:'ea'});
 }
 for(const [id,value] of Object.entries(design.cabinets)){
  const m=modules.find(m=>m.run===id);
  if(m&&modules.filter(m=>m.run===id).every(m=>deleted.has(m.target)||deleted.has(m.legacy)))continue;
  push(`refit:${id}`,{category:'Cabinets',item:`Modify ${m?.name.replace(/ · Module \d+$/,'')??id.replace(/^\d+:/,'')}`,url:value.finish?.productUrl??'',qty:1,unit:'ea'});
 }
 for(const r of rooms){
  const id=`floor:room:${r.level}:${r.id}`;
  if(deleted.has(id)||design.surfaceOps?.some(o=>o.kind==="delete"&&o.target===id))push(`demo:${id}`,{category:"Demolition",item:`Remove ${r.name} flooring`,qty:floorArea(r),unit:"sq ft",price:0,benchmark:"floorDemo"});
 }
 for(const {id,...row} of cabinetStudio)push(id,row);
 for(const [id,r] of Object.entries(design.estimateLines??{})){
  if(id.startsWith('shop-counter:')&&!design.directEdits?.some(o=>o.counterPart&&id===`shop-counter:${o.target}:${o.counterPart}`&&!deleted.has(o.target)))continue;
  push(id,r);
 }
 return [...rows.values()].sort((a,b)=>a.category.localeCompare(b.category));
}
export function totals(rows){return Object.fromEntries(['material','labor','salesTax','total','low','high','incomplete'].map(k=>[k,money(rows.reduce((sum,r)=>sum+(Number(r[k])||0),0))]));}
export function estimateGrid(rows,tax){
 const header=['Item','Category','Qty','Unit','Waste %','Coverage / box','Buy qty','Product URL','Unit price USD','Price source','Price date','Materials USD','Labor qty','Labor unit','Labor rate USD','Labor source','Labor date','Labor USD','Tax USD','Known total USD','Status','Tax %'];
 return [header,...rows.map(r=>[r.item,r.category,r.qty,r.unit,r.waste,r.coverage||null,r.buyQty,r.url,r.price,r.source,r.date,r.material,r.laborQty,r.laborUnit,r.rate,r.laborSource,r.laborDate,r.labor,r.salesTax,r.total,r.incomplete?'Needs pricing':'Priced',tax])];
}
export function exportCSV(grid){
 return '\ufeff'+grid.map(row=>row.map(v=>{const s=String(v??'');return '"'+(typeof v==='string'&&/^[\s\u0000-\u001f]*[=+@\-]/.test(s)?"'":'')+s.replaceAll('"','""')+'"';}).join(',')).join('\r\n');
}
