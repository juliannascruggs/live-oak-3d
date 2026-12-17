import {zipSync,strToU8} from 'three/addons/libs/fflate.module.js';
import {cleanEstimate,estimateGrid,exportCSV,totals,RATES,RATE_DATE} from './estimate.js';
import {webURL} from './design-request.js';

const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const fmt=n=>n==null?'—':usd.format(n);
const number=n=>Number(n.toFixed(3));
const xml=s=>String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const declaration='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const main='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const relationships='http://schemas.openxmlformats.org/package/2006/relationships';
export function exportXLSX(grid){
 const end=grid.length;
 const rows=[...grid, ['Known subtotal']];
 const names='ABCDEFGHIJKLMNOPQRSTUV';
 const sum=c=>grid.slice(1).reduce((acc,row)=>acc+(row[names.indexOf(c)]??0),0);
 const sheet=rows.map((row,i)=>{
  const n=i+1, cells=names.split('').map((c,j)=>{
   const v=row[j],addr=c+n;
   const formula=i===0?null:n>end&&'LRTS'.includes(c)&&end>1?[`ROUND(SUM(${c}2:${c}${end}),2)`,Math.round(sum(c)*100)/100]:n<=end?{
    G:[`IF(F${n}>0,ROUNDUP(ROUND(C${n}*(1+E${n}/100)/F${n},10),0),C${n}*(1+E${n}/100))`,v],
    L:[`IF(ISNUMBER(I${n}),ROUND(G${n}*I${n},2),"")`,v],R:[`IF(ISNUMBER(O${n}),ROUND(M${n}*O${n},2),"")`,v],S:[`IF(ISNUMBER(L${n}),ROUND(L${n}*V${n}/100,2),"")`,v],T:[`ROUND(SUM(L${n},R${n},S${n}),2)`,v],
    U:[`IF(AND(ISNUMBER(I${n}),ISNUMBER(O${n})),"Priced","Needs pricing")`,v],
   }[c]:null;
   if(formula){
    const cached=formula[1], text=cached==null||typeof cached==='string';
    return `<c r="${addr}"${text?' t="str"':''}><f>${xml(formula[0])}</f><v>${xml(cached??'')}</v></c>`;
   }
   if(v==null)return '';
   return typeof v==='number'?`<c r="${addr}"><v>${v}</v></c>`:`<c r="${addr}" t="inlineStr"><is><t xml:space="preserve">${xml(v)}</t></is></c>`;
  }).join('');return `<row r="${n}">${cells}</row>`;
 }).join('');
 const files={
  '[Content_Types].xml':'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
  '_rels/.rels':`<Relationships xmlns="${relationships}"><Relationship Id="rId1" Type="${rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
  'xl/workbook.xml':`<workbook xmlns="${main}" xmlns:r="${rel}"><sheets><sheet name="Estimate" sheetId="1" r:id="rId1"/></sheets><calcPr calcMode="auto" fullCalcOnLoad="1"/></workbook>`,
  'xl/_rels/workbook.xml.rels':`<Relationships xmlns="${relationships}"><Relationship Id="rId1" Type="${rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`,
  'xl/worksheets/sheet1.xml':`<worksheet xmlns="${main}"><sheetViews><sheetView workbookViewId="0"><pane xSplit="1" topLeftCell="B1" activePane="topRight" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="42" customWidth="1"/><col min="2" max="22" width="17" customWidth="1"/></cols><sheetData>${sheet}</sheetData>${end>1?`<autoFilter ref="A1:V${end}"/>`:''}</worksheet>`
 };
 return zipSync(Object.fromEntries(Object.entries(files).map(([k,v])=>[k,strToU8(declaration+v)])));
}

export function wireEstimate({$,design,collect,previousTotal,persist,download}){
 const panel=$('estimate'),table=$('estimate-table'),tax=$('estimate-tax'), tbody=table.tBodies[0];
 const cols=['Item','Qty','Waste %','Box coverage','Buy qty','Unit price','Materials','Labor rate','Labor','Tax','Known total','Status'];
 function el(tag,text){const n=document.createElement(tag);if(text!=null)n.textContent=text;return n;}
 const head=table.tHead.insertRow();for(const c of cols){const th=el('th',c);th.scope='col';head.append(th);}
 const link=(parent,url,text)=>{const href=webURL(url);if(!href)return;const a=el('a',text);Object.assign(a,{href,target:'_blank',rel:'noopener noreferrer'});parent.append(a);};
 for(const [label,unit,low,mid,high,source,note] of Object.values(RATES)){
  const li=el('li',`${label}: ${fmt(mid)}/${unit}${low===high?'':` (${fmt(low)}–${fmt(high)})`}. ${note}. `);
  link(li,source,`Source ↗ · ${RATE_DATE}`);$('estimate-rates').append(li);
 }
 function change(id,field,value){
  const s=design().estimate??=cleanEstimate();
  if(id)(s.overrides[id]??={})[field]=value;else s.tax=value;
  persist(id?'Updated estimate pricing':'Updated materials tax');render();
 }
 function render(){
  const rows=collect(),sum=totals(rows);
  const set=(id,value)=>{const node=$(id);if(node.textContent!==value)node.textContent=value;node.hidden=!value;};
  // This is the priced subtotal, not a quote for the items still missing prices.
  const hasSubtotal=sum.total!==0||!sum.incomplete;
  set('budget-label',hasSubtotal?'Priced subtotal:':'');
  $('budget-summary').classList.toggle('zero-subtotal',sum.total===0&&!sum.incomplete);
  set('budget-total',hasSubtotal?(sum.total===0?'$0':fmt(sum.total)):'');
  set('budget-unpriced',sum.incomplete?`${sum.incomplete} ${sum.incomplete===1?'item':'items'} not priced yet`:'');
  const before=previousTotal();
  const delta=before==null?0:Math.round((sum.total-before)*100)/100;
  set('budget-delta',delta?`${delta>0?'+':'−'}${fmt(Math.abs(delta))} last edit`:'');
  if(panel.hidden)return;
  const settings=design().estimate??cleanEstimate();
  tax.value=settings.tax;
  $('estimate-totals').textContent=rows.length?`Materials ${fmt(sum.material)} · Labor ${fmt(sum.labor)} · Tax ${fmt(sum.salesTax)}. Known subtotal ${fmt(sum.total)}${sum.low!==sum.high?` (${fmt(sum.low)}–${fmt(sum.high)} labor range applied)` :''}.${sum.incomplete?` ${sum.incomplete} ${sum.incomplete===1?'line needs':'lines need'} pricing.`:''}`:'No changes to price yet.';
  tbody.replaceChildren();let group='';
  for(const r of rows){
   if(r.category!==group){group=r.category;const tr=tbody.insertRow();tr.className='estimate-group';tr.append(el('th',group));tr.insertCell().colSpan=cols.length-1;}
   const tr=tbody.insertRow();tr.dataset.line=r.id;const item=el('th',r.item);item.scope='row';link(item,r.url,'Product ↗');tr.append(item);
   const cell=(text)=>{const td=tr.insertCell();if(text!=null)td.textContent=text;return td;};
   const input=(field,max,suffix='',source='',date='')=>{
    const td=cell(),inp=el('input');Object.assign(inp,{type:'number',min:0,max,step:'any',value:r[field]??'',placeholder:'—'});inp.dataset.cost=field;
    inp.setAttribute('aria-label',`${cols[td.cellIndex]} for ${r.item}${suffix?' ('+suffix+')':''}`);
    inp.onchange=()=>{if(inp.reportValidity())change(r.id,field,inp.value===''?null:Number(inp.value));};
    td.append(inp);if(suffix)td.append(el('small',suffix));
    if(source){if(webURL(source))link(td,source,`Source ↗${date?' · '+date:''}`);else td.append(el('small',source));}
   };
   cell(`${number(r.qty)} ${r.unit}`);if(r.unit==='sq ft'){input('waste',100);input('coverage',1e7,'sq ft / box');}else{cell('—');cell('—');}
   cell(`${number(r.buyQty)} ${r.coverage?'boxes':r.unit}`);input('price',1e7,r.coverage?'USD / box':`USD / ${r.unit}`,r.source,r.date);cell(fmt(r.material));
   input('rate',1e7,`USD / ${r.laborUnit}`,r.laborSource,r.laborDate);cell(fmt(r.labor));cell(fmt(r.salesTax));cell(fmt(r.total));cell(r.incomplete?'Needs pricing':'Priced');
  }
  $('estimate-csv').disabled=$('estimate-xlsx').disabled=!rows.length;
 }
 tax.onchange=()=>{if(tax.value!==''&&tax.reportValidity())change(null,'tax',Number(tax.value));else render();};
 const grid=()=>estimateGrid(collect(),(design().estimate??cleanEstimate()).tax);
 $('estimate-xlsx').onclick=()=>download(new Blob([exportXLSX(grid())],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}),'design-estimate.xlsx');
 $('estimate-csv').onclick=()=>download(new Blob([exportCSV(grid())],{type:'text/csv;charset=utf-8'}),'design-estimate.csv');
 return render;
}
