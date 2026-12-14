// Product-link and bulk cabinet grammar. Scene-specific edits use ace-edits.js.
const COLORS={white:'#ffffff',black:'#000000',navy:'#000080',blue:'#0000ff',green:'#008000',red:'#ff0000',cream:'#fffdd0',gray:'#808080',grey:'#808080',beige:'#f5f5dc',brown:'#a52a2a',sage:'#9caf88',walnut:'#674736'};
export const colorValue=s=>/^#[\da-f]{6}$/i.test(s)?s:COLORS[s.toLowerCase()];
export function webURL(value,base){if(typeof value!=='string'||!value.trim())return null;try{const u=new URL(value,base);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password&&u.href.length<=4096?u.href:null;}catch{return null;}}
export function parseRequest(raw,palette={}){
 if(/\b(?:don['’]t|do not|never)\b/i.test(raw))return null;
 const urls=raw.match(/https?:\/\/[^\s<>"']+/gi)||[];
 if(urls.length>1)return null;
 const url=urls.length?webURL(urls[0].replace(/[.,;!?]+$/,'')):null;
 const s=raw.replace(urls[0]||'\0','').trim().toLowerCase().replace(/[.!?]+$/,'').trim();
 const cabinet=s.match(/^(?:make |set )?(?:all )?(?:my )?cabinet(?:s| runs)\s+(?:to be )?(?:(\d+(?:\.\d+)?)\s*(?:inches|in\.?|["″])?\s*deep)?(?:\s*(?:,|and)?\s*(\d+(?:\.\d+)?)\s*(?:inches|in\.?|["″])?\s*(?:high|tall))?(?:\s*(?:,|and|in)?\s*(#[\da-f]{6}|[a-z]+))?$/i);
 if(cabinet){const [,d,h,c]=cabinet;const color=c?colorValue(c):null;if((c&&!color)||(d&&(+d<1||+d>600))||(h&&(+h<1||+h>600)))return null;if(d||h||color||url)return {kind:'cabinet',d:d?+d:null,h:h?+h:null,color,url};}
 if(!url){
  const plain=s.replace(/^(?:(?:could|can|would) you )?(?:please )?/,'');
  const finishes=Object.entries(palette).filter(([k])=>k!=='custom');
  const bulk=plain.match(/^(?:(?:apply|replace|change|redo|cover|paint|make|set) )?(?:(?:all|entire|the entire|the|my|all the|all my) )?(flooring|floors?|countertops?|counters?|(?:interior )?walls?|cabinets|cabinet runs)(.*)$/);
  if(!bulk)return null;
  const [,subject,rest]=bulk;
  const withoutStairs=v=>v.replace(/(?:^|\s+)except (?:for )?(?:the )?(?:stairs|staircase|stairway)(?=\s|$)/g,'').trim();
  const match=withoutStairs(rest).match(/^(?:(?:in|on|for) (?:the )?(.+?) )?(?:in|with|to|using) (.+)$/)||rest.match(/^\s+()(.+)$/);
  if(!match)return null;
  const [,where='',material]=match;
  const name=withoutStairs(material);
  const scope=withoutStairs(where).replace(/^(?:in|on|for) (?:the )?/,'');
  const finish=finishes.find(([key,[label]])=>name===key||name===label.toLowerCase());
  if(subject.startsWith('cabinet')){
   if(scope)return null;
   const color=colorValue(name);
   return color?{kind:'cabinet',color}:finish?{kind:'cabinet',finish:finish[0]}:null;
  }
  return finish?{kind:'surface',surface:subject.startsWith('floor')?'floors':subject.includes('wall')?'interior':'counters',where:scope,finish:finish[0]}:null;
 }
 const m=s.match(/^(?:i (?:want|would like) )?(?:apply |replace |change |redo |cover |new )?(?:(?:all (?:my |the )?|the entire |entire |the )?)(flooring|floors?|countertops?|counters?|(?:interior )?walls?)(?:\s+(?:in|on|for)\s+(?:the )?([a-z][a-z0-9 -]*?)(?=\s+(?:except|with|in|to be)\b|$))?(?:\s+except\s+(?:for\s+)?(?:the\s+)?(?:staircase|stairs|stairway))?(?:\s+(?:to be covered in|in|with|using))?(?:\s+this material)?$/);
 if(m)return {kind:'surface',surface:m[1].startsWith('floor')?'floors':m[1].includes('wall')?'interior':'counters',where:m[2]||'',url};
 const object=s.match(/^(?:i want |add |place |replace (?:my |the )?)?(?:this |a |an )?(oven|range|refrigerator|fridge|appliance|fixture|furniture|sofa|chair|table)(?:\s+(?:instead of the one i have|instead of my existing one|with))?$/);
 if(object)return {kind:'object',item:object[1],replace:!/^add |^place /.test(s),url};
 return null;
}

export async function productDetails(url){
 // Prefer an explicitly prepared record. Static hosting needs no fetch proxy.
 if(globalThis.crypto?.subtle){
  const key=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(url))),x=>x.toString(16).padStart(2,'0')).join('');
  try{const r=await fetch(`./data/products/${key}.json`,{signal:AbortSignal.timeout(2500)});if(r.ok){const data=await r.json();if(data.url===url)return data;}}catch{/* Try the page directly. */}
 }
 const r=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(8000)});
 if(!r.ok)throw Error('Could not open the product page.');
 if(r.headers.get('content-type')?.startsWith('image/'))return {url,image:url};
 const html=await r.text();
 if(html.length>4_000_000)throw Error('Product page is too large.');
 const template=document.createElement('template');template.innerHTML=html;
 const doc=template.content, meta=prop=>doc.querySelector(`meta[property="${prop}"]`)?.content;
 const ld=[];
 function walk(x){if(!x||typeof x!=='object')return;if([x['@type']].flat().some(t=>t==='Product'||t?.endsWith?.('/Product')))ld.push(x);Object.values(x).forEach(walk);}
 for(const el of doc.querySelectorAll('script[type="application/ld+json"]'))try{walk(JSON.parse(el.textContent));}catch{/* Ignore malformed metadata. */}
 const p=ld[0]||{}, image=[p.image].flat()[0];
 const base=r.url||url, title=p.name||meta('og:title')||doc.querySelector('title')?.textContent||'';
 const rows=[...doc.querySelectorAll('tr,dt')].map(el=>el.tagName==='DT'?`${el.textContent}: ${el.nextElementSibling?.textContent||''}`:[...el.cells].map(c=>c.textContent).join(': '));
 doc.querySelectorAll('script,style,noscript').forEach(el=>el.remove());
 const visibleText=[...doc.querySelectorAll('p,li,dd,section,main')].map(el=>el.textContent).join('\n');
 const offer=Array.isArray(p.offers)?p.offers.length===1?p.offers[0]:null:p.offers;
 const currency=offer?.priceCurrency??meta('product:price:currency');
 const rawPrice=offer?.price??meta('product:price:amount');
 const price=typeof rawPrice==='number'||typeof rawPrice==='string'&&/^\d+(?:\.\d{1,2})?$/.test(rawPrice)?Number(rawPrice):NaN;
 const unitLabel=offer?.priceSpecification?.unitText||offer?.priceSpecification?.referenceQuantity?.unitText||'';
 const priceUnit=/sq(?:uare)?\.?[ -]*f(?:ee|oo)?t|ft²/i.test(unitLabel)?'sq ft':/box|case|carton/i.test(unitLabel)?'box':!/floor|plank|tile/i.test(`${title} ${url}`)?'ea':null;
 const coverage=Number(visibleText.match(/(\d+(?:\.\d+)?)\s*(?:sq\.?\s*ft\.?|square feet)\s*(?:per|\/)\s*(?:box|case|carton)/i)?.[1])||undefined;
 const quote=currency==='USD'&&priceUnit&&Number.isFinite(price)&&price>=0?{price,priceUnit,priceDate:new Date().toISOString().slice(0,10),...(coverage?{coverage}:{})}:{};
 return {url,title,...quote,image:webURL((typeof image==='string'?image:image?.url||image?.contentUrl)||meta('og:image')||'',base),...readDimensions([rows.join('\n'),visibleText,doc.textContent].join('\n'),p)};
}
const unit='(?:inches|inch|in\\.?|["″]|mm|cm|ft|feet|[\'′])';
const n='(\\d+(?:\\.\\d+)?)';
export function inches(value,u='in'){
 const s=String(u).toLowerCase();
 return Number(value)*(/^(cm|cmt)$/.test(s)?1/2.54:/^(mm|mmt)$/.test(s)?1/25.4:/^(ft|feet|fot|['′])$/.test(s)?12:1);
}
export function readDimensions(text,p={}){
 const dim={};
 for(const [key,label] of Object.entries({w:'width|w',d:'depth|d',h:'height|h',l:'length|l'})){
  const q=p[{w:'width',d:'depth',h:'height',l:'length'}[key]],u=q?.unitCode||q?.unitText;
  const a=q?.value&&/^(INH|CMT|MMT|FOT|inches|inch|in|cm|mm|ft|feet)$/i.test(u)?inches(q.value,u):null;
  const match=[typeof q==='string'?q.match(new RegExp(`^${n}\\s*(${unit})`, 'i')):null,text.match(new RegExp(`\\b(?:${label})\\b[ \\t:=]*${n}\\s*(${unit})`, 'i'))].find(Boolean);
  const v=a||(match?inches(match[1],match[2]):0);if(v>=1&&v<=600)dim[key]=v;
 }
 const pair=text.match(new RegExp(`${n}\\s*(${unit})?\\s*[x×]\\s*${n}\\s*(${unit})?\\s*(?:[x×]\\s*${n}\\s*)?(${unit})`,'i'));
 if(pair){const [,a,au,b,bu,c,u]=pair;dim.w??=inches(a,au||u);if(c){dim.d??=inches(b,bu||u);dim.h??=inches(c,u);}else dim.l??=inches(b,bu||u);}
 return dim;
}
