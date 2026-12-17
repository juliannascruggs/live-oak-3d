export function editHistory({list,capture,apply,save}){
 let entries=[],cursor=0;
 function render(){
  list.replaceChildren(...entries.map((r,i)=>{
   const li=document.createElement('li'),b=document.createElement('button');
   b.type='button';b.textContent=r.label;b.dataset.future=String(i>cursor);
   if(i===cursor)b.setAttribute('aria-current','step');
   b.onclick=()=>{jump(i);list.children[i]?.firstChild.focus({preventScroll:true});};li.append(b);return li;
  }));
  list.children[cursor]?.firstChild.scrollIntoView({block:'nearest',container:'nearest'});
 }
 function jump(i){
  if(i===cursor||i<0||i>=entries.length)return false;
  cursor=i;apply(structuredClone(entries[i].state));render();save();return true;
 }
 function start(saved){
  entries=saved?.entries??[{label:'Starting design',state:capture()}];cursor=saved?.cursor??0;render();
 }
 function record(label,write){
  if(!entries.length)return;
  const state=capture();if(JSON.stringify(state)===JSON.stringify(entries[cursor].state))return;
  const future=entries.splice(cursor+1,Infinity,{label,state});cursor++;
  if(write&&!write()){entries.splice(cursor--,1,...future);return false;}
  render();return true;
 }
 window.addEventListener('keydown',e=>{
  if(!(e.metaKey||e.ctrlKey)||e.altKey||e.key.toLowerCase()!=='z'||e.target.closest?.('input,textarea,select,[contenteditable]'))return;
  e.preventDefault();jump(cursor+(e.shiftKey?1:-1));
 });
 return {start,record,jump,token:()=>entries[cursor],json:()=>({entries,cursor})};
}
