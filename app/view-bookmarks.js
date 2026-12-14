export function viewBookmarks($,key,{capture,open,status}){
 const form=$('view-bookmark-form'), input=$('view-bookmark-name'), list=$('view-bookmarks');
 const read=()=>{try{const v=JSON.parse(localStorage.getItem(`${key}:views`));return Array.isArray(v)?v:[];}catch{return [];}};
 function save(rows){try{localStorage.setItem(`${key}:views`,JSON.stringify(rows));render();return true;}catch{status('This browser could not save camera bookmarks.');return false;}}
 function button(label,fn){const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=fn;return b;}
 function render(){const rows=read();list.replaceChildren(...rows.map((row,i)=>{
  const li=document.createElement('li');const remove=button('Remove',()=>save(read().filter((_,j)=>i!==j)));
  remove.setAttribute('aria-label',`Remove bookmark ${row.name}`);li.append(button(row.name,()=>open(row.view)),remove);return li;
 }));}
 form.onsubmit=e=>{e.preventDefault();const name=input.value.trim();if(!name)return;
  const rows=read();if(rows.length>=30){status('Remove a camera bookmark before saving another.');return;}
  if(save([...rows,{name,view:capture()}]))input.value='';
 };render();
}
