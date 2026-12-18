const api='https://api.designease.org/house3d-api/photo';
export const fields={cladding:['limestone','stucco','cedar','brick','fiber cement'],roof:['metal','shingle','tile'],frames:['black','bronze','white'],trim:['cedar','painted','metal'],mood:['warm-minimal','bright-airy','dark-dramatic','rustic-calm','classic-crisp'],roofCharacter:['low shed','gable','flat','hip','mixed'],landscape:['native grasses','formal planting','woodland','desert planting','minimal planting']};
const labels={cladding:'Cladding',roof:'Roof finish',frames:'Window frames',trim:'Trim',mood:'Mood',roofCharacter:'Roof shape cue',landscape:'Landscape cue'};
const colorLabels=['Wall','Accent','Trim','Extra 1','Extra 2'];
const money=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});
const rates={cladding:{limestone:[10,17],stucco:[0,0],cedar:[8,14],brick:[6,12],'fiber cement':[2,7]},roof:{metal:[4,8],shingle:[0,0],tile:[10,18]},frames:{black:[0,0],bronze:[1,3],white:[0,0]},trim:{cedar:[2,5],painted:[0,0],metal:[3,6]}};
export function lookAllowance(h){
 const charge=[0,0];if(!h.look)return charge;
 // Allowances per conditioned sq ft, explicitly not a measured facade takeoff.
 for(const [key,values] of Object.entries(rates)){const cost=values[h.look[key]];if(cost)cost.forEach((v,i)=>charge[i]+=v*h.sqft);}
 return charge;
}
export function lookNote(h){
 if(!h.look)return '';
 const [low,high]=lookAllowance(h); const missing=['cladding','roof','frames','trim'].filter(k=>!h.look[k]);
 return `Finish allowance: ${money.format(low)}–${money.format(high)} over standard finishes (${h.sqft.toLocaleString('en-US')} conditioned sq ft; not a quote).${missing.length?' No separate price for: '+missing.map(k=>labels[k].toLowerCase()).join(', ')+'.':''}`;
}
export function lookPhotoStyle(h){
 const style=h.kind==='hill'?'court':h.kind;
 if(!h.look)return style;
 const k=h.look;return [style,k.cladding,k.roof,k.frames,k.trim,...[0,1,2].map(i=>k.palette[i]?.hex.slice(1)),k.mood,k.roofCharacter,k.landscape].join('~');
}
const by=s=>document.getElementById('lot-look-'+s);
const make=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
const readable=v=>v.replaceAll('-',' ').replace(/^./,c=>c.toUpperCase());
const isHeif=file=>['image/heic','image/heif'].includes(file.type)||((!file.type||file.type==='application/octet-stream')&&/\.(heic|heif)$/i.test(file.name));
const allowed=file=>file.size<=8_000_000&&(['image/jpeg','image/png','image/webp'].includes(file.type)||isHeif(file));
async function packet(file){
 if(!allowed(file))throw Error('Use JPEG, PNG, WebP or HEIC photos under 8 MB each.');
 // Native iPhone photos may not decode in browser canvas. The reader also
 // accepts HEIF and sanitizes its pixels before sending them to the AI.
 if(isHeif(file))return {image:await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=reject;reader.readAsDataURL(file);})};
 const src=URL.createObjectURL(file);const im=new Image();im.src=src;
 try{await im.decode();if(Math.min(im.width,im.height)<64||im.width*im.height>24_000_000)throw Error('Use a photo at least 64 pixels wide and tall, up to 24 megapixels.');
 const scale=Math.min(1,1024/Math.max(im.width,im.height)),canvas=make('canvas');canvas.width=Math.round(im.width*scale);canvas.height=Math.round(im.height*scale);
 const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(im,0,0,canvas.width,canvas.height);
 return {image:canvas.toDataURL('image/jpeg',.83).split(',')[1]};
 }finally{URL.revokeObjectURL(src);}
}
export function matchLook(open,preview){
 const panel=by('panel'),toggle=by('open'),source=by('file'),url=by('url'),read=by('read'),list=by('list'),chips=by('chips'),status=by('status'),review=by('review'),apply=by('preview'),cancel=by('cancel'),drop=by('drop');
 let items=[],look=null,request=null,from='';
 const heading=by('heading');
 by('replace').onclick=()=>{look=null;from='';draw();source.focus();};
 by('close').onclick=()=>{hide(false);toggle.focus();};
 // Measure the actual sticky budget before bringing the review into view.
 function showPanel(){const bar=document.getElementById('lot-budget-bar');if(bar)panel.style.scrollMarginTop=`${Math.ceil(bar.getBoundingClientRect().height)+12}px`;panel.scrollIntoView({block:'start',behavior:'instant'});}
 function draw(){
  list.replaceChildren();items.forEach((item,i)=>{const li=make('li'),b=make('button','Remove');b.type='button';b.setAttribute('aria-label',`Remove reference ${i+1}: ${item.name}`);b.disabled=!!request;b.onclick=()=>{items.splice(i,1);look=null;draw();(list.querySelector('button')||source).focus();};li.append(make('span',item.name),b);list.append(li);});
  read.disabled=!items.length||!!request;cancel.hidden=!request;review.hidden=!look;by('inputs').hidden=!!look;by('receipt').textContent=from;chips.replaceChildren();
  if(!look)return;
  for(const [key,opts] of Object.entries(fields)){
   const label=make('label',labels[key]);const sel=make('select');for(const [value,text] of [['','Skip'],...opts.map(v=>[v,readable(v)])]){const op=make('option',text);op.value=value;sel.append(op);}
   sel.value=look[key]||'';sel.onchange=()=>{look[key]=sel.value||null;};label.append(sel);chips.append(label);
  }
  look.palette.forEach((swatch,i)=>{if(!swatch)return;const chip=make('div'),label=make('label',`${colorLabels[i]} · ${swatch.name}`),input=make('input');input.type='color';input.value=swatch.hex;input.oninput=()=>{swatch.hex=input.value;};label.append(input);
   const b=make('button','×');b.type='button';b.setAttribute('aria-label',`Remove ${colorLabels[i].toLowerCase()} color`);b.onclick=()=>{look.palette[i]=null;draw();(chips.querySelector('input[type=color]')||apply).focus();};chip.append(label,b);chips.append(chip);
  });
 }
 function add(files){if(request)return;const next=Array.from(files);if(next.length+items.length>3){status.textContent='Choose up to three reference photos.';return;}
 if(next.some(f=>!allowed(f))){status.textContent='Use JPEG, PNG, WebP or HEIC photos under 8 MB each.';return;}
 items.push(...next.map(file=>({file,name:file.name})));look=null;status.textContent='';draw();}
 toggle.onclick=()=>{if(panel.hidden){open();panel.hidden=false;toggle.setAttribute('aria-expanded','true');showPanel();source.focus({preventScroll:true});}else hide(false);};
 source.onchange=()=>{add(source.files);source.value='';};
 panel.onpaste=e=>{const files=Array.from(e.clipboardData?.files||[]);if(files.length){e.preventDefault();add(files);}};
 drop.ondragover=e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault();};drop.ondrop=e=>{e.preventDefault();add(e.dataTransfer.files);};
 by('add-link').onclick=()=>{if(request)return;try{const u=new URL(url.value.trim());if(u.protocol!=='https:'||u.username||u.password)throw Error();if(items.length===3){status.textContent='Choose up to three reference photos.';return;}items.push({url:u.href,name:u.hostname});url.value='';look=null;status.textContent='';draw();}catch{status.textContent='Enter a direct HTTPS image link.';}};
 cancel.onclick=()=>{request?.abort();request=null;status.textContent='Reading canceled. Your house is unchanged.';draw();read.focus();};
 function hide(reset){request?.abort();request=null;panel.hidden=true;toggle.setAttribute('aria-expanded','false');if(reset){items=[];look=null;url.value='';status.textContent='';}draw();}
 read.onclick=async()=>{if(request||!items.length)return;
  const task=new AbortController(),{signal}=task;request=task;look=null;draw();status.textContent='Reading your references…';
  const timeout=setTimeout(()=>task.abort(),65000);
  try{const payload=await Promise.all(items.map(item=>item.file?packet(item.file):{url:item.url}));
   const body=JSON.stringify(payload);
   if(body.length>12_000_000)throw Error('Use smaller photos or read fewer at a time (12 MB total encoded upload).');
   const reply=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body,signal});
   if(reply.status===429)throw Error('The reader is busy. Try again later.');
   if(!reply.ok)throw Error();const {id}=await reply.json();if(!/^[0-9a-f]{32}$/.test(id))throw Error();
   while(!signal.aborted){await new Promise(r=>setTimeout(r,1250));const poll=await fetch(`${api}/${id}`,{signal});if(!poll.ok)throw Error();const data=await poll.json();if(data.status==='reading')continue;
    if(data.status!=='reference'||!Array.isArray(data.look?.palette))throw Error();if(request!==task)return;
    look=data.look;from=`Read from ${items.map(item=>item.name).join(', ')}`;items=[];request=null;status.textContent='';draw();showPanel();heading.focus({preventScroll:true});return;
   }
  }catch(err){if(request===task){request=null;status.textContent=err.message.startsWith('The reader is busy')||err.message.startsWith('Use a')?err.message:'Couldn’t read the photos. Try a direct image link or upload a different photo. Your house is unchanged.';draw();read.focus();}}
  finally{clearTimeout(timeout);}
 };
 apply.onclick=()=>{if(!look)return;const choice=structuredClone(look);if(!Object.keys(fields).some(k=>choice[k])&&!choice.palette.some(Boolean)){status.textContent='Keep at least one style cue before previewing.';return;}hide(false);preview(choice);};
 return {hide};
}
