// Catalog fit is a modeled piece-size check, not installer approval.
export function counterFit(p,t){
 return p.kind==='counter'&&t.area>0&&(!p.maxLength||(t.length<=p.maxLength&&t.depth<=p.maxDepth&&t.length>=(p.minLength??0)&&t.depth>=(p.minDepth??0)));
}
export function counterEstimate(p,t){
 const stock=p.unit==='ea';
 return {item:`${p.brand} ${p.name} · ${t.name}`,category:'Countertops',unit:stock?'ea':'sq ft',qty:stock?1:Number(t.area.toFixed(2)),waste:0,price:p.price,url:p.url,source:p.url,date:p.checked_at,laborQty:t.area,...(p.installed?{rate:0,laborSource:'Included in listed countertop price'}:{})};
}
