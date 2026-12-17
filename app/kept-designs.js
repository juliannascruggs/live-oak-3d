const prefix='designease-kept-v1:';
const idPattern=/^[0-9a-f-]{36}$/;
export function readKept(id){
 if(!idPattern.test(id??''))return null;
 try{
  const d=JSON.parse(localStorage.getItem(prefix+id));
  return d?.version===1&&typeof d.bundle?.site?.address==='string'&&Array.isArray(d.houses)&&d.houses[d.active]&&Array.isArray(d.history)?d:null;
 }catch{return null;}
}
export function keptDesigns(){
 try{return Object.keys(localStorage).filter(k=>k.startsWith(prefix)).map(k=>k.slice(prefix.length)).map(id=>({id,design:readKept(id)})).filter(d=>d.design);}catch{return [];}
}
export function keepDesign(id,state){
 id=id||crypto.randomUUID();
 localStorage.setItem(prefix+id,JSON.stringify({version:1,...state}));
 return id;
}
export function keptURL(id){const u=new URL(location.href);u.search='';u.hash='';u.searchParams.set('design',id);return u.href;}
