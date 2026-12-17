import {areaSummary,inside,openingIntent,openingFor,openingLine,touchedWall,touches} from './plan-area.js';
const ns='http://www.w3.org/2000/svg';
const el=(type,attrs={})=>{const e=document.createElementNS(ns,type);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);return e;};
const line=(a,b,attrs)=>el('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],...attrs});
const polygon=p=>p.map(v=>v.join(',')).join(' ');
const title=s=>s[0].toUpperCase()+s.slice(1);
export function wirePlan({$,outlines,rooms,geometry,ops,commit,openTab,canEdit}){
 const view=$('plan-view'), map=$('plan-map'), levelPick=$('plan-level'), selection=$('plan-selection'), clear=$('plan-clear'), unpaint=$('plan-unpaint'), input=$('plan-request'), send=$('plan-send'), result=$('plan-result'), undo=$('plan-undo');
 const names=outlines.map((_,i)=>i===0?'Ground floor':i===1?'Upstairs':`Level ${i+1}`);
 const areas=names.map(()=>({strokes:[],rooms:[],anchor:null})), past=names.map(()=>[]);
 let level=0, stroke, prev, pending=0;
 const area=()=>areas[level], data=()=>geometry[level], open=()=>!view.hidden;
 levelPick.replaceChildren(...names.map((n,i)=>new Option(n,String(i))));
 function drawInk(){const clip=$('plan-ink');if(!clip)return;clip.replaceChildren();for(const r of area().rooms)clip.append(el('polygon',{points:polygon(r.poly)}));for(const s of [...area().strokes,...(stroke?[stroke]:[])]){
  if(s.points.length===1){const [[cx,cy]]=s.points;clip.append(el('circle',{cx,cy,r:s.radius}));}
  else clip.append(el('polyline',{points:polygon(s.points),'stroke-width':s.radius*2,fill:'none'}));
 }}
 function scope(){const a=area(), usable=!!a.anchor;let text=usable?`Painted area · ${names[level]} · ~${areaSummary(a,outlines[level])} sq ft`:`Paint an area on the ${names[level].toLowerCase()}.`;
  if(usable){const near=[...new Set([...rooms.filter(r=>r.level===level&&(a.rooms.includes(r)||r.poly.some(p=>touches(a,p))||a.strokes.some(s=>s.points.some(p=>inside(p,r.poly))))).map(r=>title(r.name)),...data().features.filter(f=>f.active()&&touches(a,[(f.bounds[0]+f.bounds[2])/2,(f.bounds[1]+f.bounds[3])/2])).map(f=>f.name),...data().walls.filter(w=>w.cuttable&&w.active()&&touchedWall(a,w)).map(()=> 'Interior wall')])];if(near.length)text+=` · Touches ${near.slice(0,5).join(', ')}`;}
  selection.textContent=text;clear.disabled=!usable;unpaint.disabled=!past[level].length;send.disabled=!usable||!!pending;
 }
 function draw(){if(!open())return;const p=outlines[level], xs=p.map(q=>q[0]),ys=p.map(q=>q[1]), x=Math.min(...xs)-1.5,y=Math.min(...ys)-1.5, w=Math.max(...xs)-x+1.5,h=Math.max(...ys)-y+1.5;
  map.setAttribute('viewBox',`${x} ${y} ${w} ${h}`);map.dataset.level=level;
  const defs=el('defs'),cp=el('clipPath',{id:'plan-clip'});cp.append(el('polygon',{points:polygon(p)}));defs.append(cp);map.replaceChildren(defs,el('polygon',{class:'plan-floor',points:polygon(p)}));
  const group=el('g',{'clip-path':'url(#plan-clip)'}),rr=rooms.filter(r=>r.level===level);
  for(const r of rr){group.append(el('polygon',{class:'plan-room',points:polygon(r.poly)}));}
  for(const f of data().features.filter(f=>f.active())){const [x,y,X,Y]=f.bounds;group.append(el('rect',{class:f.opening?'plan-existing-opening':'plan-fixture',x,y,width:X-x,height:Y-y}));}
  group.append(el('g',{id:'plan-ink'}));map.append(group);
  for(const wall of data().walls.filter(w=>w.active())){
   const edits=ops().filter(o=>o.target===wall.id&&o.kind==='opening'), attrs={class:'plan-wall','stroke-width':Math.max(wall.depth,.12)};
   let point=wall.a;
   for(const e of edits.sort((a,b)=>a.station-b.station)){const [a,b]=openingLine(wall,e);map.append(line(point,a,attrs),line(a,b,{class:'plan-opening','data-plan-opening':e.openingType??'opening','stroke-width':Math.max(.15,wall.depth*.6)}));point=b;
    if(e.openingType==='door'){const tip=[a[0]-(b[1]-a[1]),a[1]+(b[0]-a[0])];map.append(line(a,tip,{class:'plan-swing'}),el('path',{class:'plan-swing',d:`M ${b.join(' ')} A ${e.w/12} ${e.w/12} 0 0 1 ${tip.join(' ')}`}));}
   }
   map.append(line(point,wall.b,wall.cuttable?{...attrs,'data-cuttable':'','data-length':wall.length}:attrs));
  }
  for(const r of rr.filter(r=>r.name!=='other')){const xx=r.poly.map(p=>p[0]),zz=r.poly.map(p=>p[1]);const l=el('text',{class:'plan-label',x:(Math.min(...xx)+Math.max(...xx))/2,y:(Math.min(...zz)+Math.max(...zz))/2});l.textContent=title(r.name==='stair'?'stairs':r.name);map.append(l);}
  drawInk();scope();
 }
 function remember(){past[level].push({strokes:[...area().strokes],rooms:[...area().rooms],anchor:area().anchor});if(past[level].length>24)past[level].shift();}
 function locate(e){const matrix=map.getScreenCTM();if(!matrix)return null; const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());return [p.x,p.y];}
 map.addEventListener('pointerdown',e=>{if(stroke||e.button!==0)return;const p=locate(e);if(!p||!inside(p,outlines[level]))return;e.preventDefault();map.setPointerCapture(e.pointerId);prev=[e.clientX,e.clientY];stroke={id:e.pointerId,radius:+$('plan-brush').value/2,points:[p],drag:false};drawInk();});
 map.addEventListener('pointermove',e=>{if(stroke?.id!==e.pointerId)return;if(Math.hypot(e.clientX-prev[0],e.clientY-prev[1])>3)stroke.drag=true;const p=locate(e),last=stroke.points.at(-1);if(!p)return;const n=Math.min(150,Math.ceil(Math.hypot(p[0]-last[0],p[1]-last[1])/.24));for(let k=1;k<=n&&stroke.points.length<1200;k++)stroke.points.push(last.map((x,i)=>x+(p[i]-x)*k/n));drawInk();});
 function stop(e){if(stroke?.id!==e.pointerId)return;const s=stroke;stroke=null;if(e.type==='pointerup'){
   const a=area(), p=s.points[0],r=!s.drag&&rooms.find(r=>r.level===level&&inside(p,r.poly));
   remember();if(r){if(!a.rooms.includes(r))a.rooms.push(r);}else {a.strokes.push({radius:s.radius,points:s.points});if(a.strokes.length>24)a.strokes.shift();}
   a.anchor=s.points[Math.floor(s.points.length/2)];result.textContent='';
  }drawInk();scope();}
 for(const e of ['pointerup','pointercancel','lostpointercapture'])map.addEventListener(e,stop);
 clear.onclick=()=>{remember();areas[level]={strokes:[],rooms:[],anchor:null};draw();input.focus({preventScroll:true});};
 unpaint.onclick=()=>{if(past[level].length){areas[level]=past[level].pop();draw();}};
 levelPick.onchange=()=>{stroke=null;level=+levelPick.value;result.textContent='';draw();};
 $('plan-form').onsubmit=async e=>{e.preventDefault();const text=input.value.trim();if(!text||!area().anchor||pending)return;
  if(!canEdit()){result.textContent='Switch back to the editable model to make this change.';return;}
  const kind=openingIntent(text);
  if(!kind){result.textContent='On a painted area, try “put a door here”, “add a window here”, or “open this up”.';return;}
  try{const op=openingFor(area(),data().walls.filter(w=>w.active()),kind,ops()), rev=commit(op,`Added ${kind==='opening'?'an':'a'} ${kind} · ${names[level]}`);input.value='';draw();undo.hidden=false;
   result.textContent=rev.message;undo.onclick=()=>{result.textContent=rev.undo()?'Opening undone.':'Use History to undo an earlier edit.';undo.hidden=true;draw();};
  }catch(err){result.textContent=err.message;}
 };
 function hide(){if(!open())return false;view.hidden=true;stroke=null;return true;}
 $('plan-close').onclick=()=>{hide();openTab(null);$('plan-toggle').focus({preventScroll:true});};
 $('plan-toggle').onclick=()=>{if(open()){$('plan-close').click();return;}view.hidden=false;openTab('plan-panel');draw();};
 return {draw,open,hide};
}
