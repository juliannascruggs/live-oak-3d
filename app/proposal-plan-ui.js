const NS='http://www.w3.org/2000/svg';
const node=(tag,attrs={},text)=>{const n=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(text)n.textContent=text;return n;};
const rect=(r,attrs)=>node('rect',{x:r[0],y:r[1],width:r[2],height:r[3],...attrs});
const line=(a,b,attrs)=>node('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],...attrs});
const dim=n=>{const inches=Math.round(n*12);return `${Math.floor(inches/12)}′${inches%12}″`;};
export function drawProposalPlan(svg,plan,facade,index,selected,onPick){
 const l=plan.levels[index];svg.replaceChildren();if(!l)return;
 const all=[...l.footprint,...(index===0&&plan.garage?[plan.garage.rect]:[])], minX=Math.min(...all.map(r=>r[0])),minY=Math.min(...all.map(r=>r[1])),maxX=Math.max(...all.map(r=>r[0]+r[2])),maxY=Math.max(...all.map(r=>r[1]+r[3]));
 svg.setAttribute('viewBox',`${minX-2} ${minY-3} ${maxX-minX+4} ${maxY-minY+6}`);
 for(const r of all)svg.append(rect(r,{fill:'#f8f5ee'}));
 for(const r of l.rooms){
  const g=node('g',{'data-room':r.id,role:'button',tabindex:0,'aria-label':`${r.name}, ${dim(r.clear[0])} by ${dim(r.clear[1])}`,'aria-pressed':String(selected.includes(r.id))});
  g.append(node('title',{},r.name),rect(r.rect,{fill:selected.includes(r.id)?'#c4dbc8':r.enclosed?'#e9e4d8':'#f1ede3',stroke:'none'}));
  for(const f of r.fixtures)g.append(rect(f.rect,{fill:'#c8c1b5',stroke:'#80796e','stroke-width':.09,'pointer-events':'none'}));
  const [x,y]=r.label, fs=Math.min(1.15,r.rect[2]/Math.max(6,r.name.length)*1.5);
  g.append(node('text',{x,y,'font-size':fs,'text-anchor':'middle','font-weight':650,fill:'#213b32','pointer-events':'none'},r.name),node('text',{x,y:y+fs*1.2,'font-size':fs*.83,'text-anchor':'middle',fill:'#38483f','pointer-events':'none'},`${dim(r.clear[0])} × ${dim(r.clear[1])}`));
  g.onclick=e=>onPick(r,e.shiftKey);g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onPick(r,e.shiftKey);}};svg.append(g);
 }
 function wall(w){const length=Math.hypot(w.b[0]-w.a[0],w.b[1]-w.a[1]);if(!length)return;const at=s=>w.a.map((v,i)=>v+(w.b[i]-v)*s/length);const openings=w.openings??(w.door?[{...w.door,kind:'door'}]:[]);let start=0;
  for(const o of openings){if(o.start>start)svg.append(line(at(start),at(o.start),{stroke:'#34443b','stroke-width':w.depth}));const end=o.start+o.width,a=at(o.start),b=at(end);if(o.kind==='window')svg.append(line(a,b,{stroke:'#6699ab','stroke-width':.22}));else if(o.kind==='door'){const dx=b[0]-a[0],dy=b[1]-a[1],c=[a[0]-dy,a[1]+dx];svg.append(line(a,c,{stroke:'#738177','stroke-width':.12}),node('path',{d:`M ${b.join(' ')} A ${o.width} ${o.width} 0 0 1 ${c.join(' ')}`,fill:'none',stroke:'#738177','stroke-width':.08}));}start=Math.max(start,end);}
  if(start<length)svg.append(line(at(start),w.b,{stroke:'#34443b','stroke-width':w.depth}));
 }
 for(const w of facade.filter(w=>Math.abs(w.z-l.z)<.25))wall(w);for(const w of l.partitions)wall(w);
 if(l.stairs){const [x,y,w,d]=l.stairs;svg.append(rect(l.stairs,{fill:'#d7d7ca',stroke:'#34443b','stroke-width':.15}));for(let i=1;i<9;i++){const a=i/9;svg.append(d>w?line([x,y+d*a],[x+w,y+d*a],{stroke:'#87938b','stroke-width':.08}):line([x+w*a,y],[x+w*a,y+d],{stroke:'#87938b','stroke-width':.08}));}svg.append(node('text',{x:x+w/2,y:y+d/2,'font-size':1,'text-anchor':'middle',fill:'#203b31'},index?'Stairs ↓':'Stairs ↑'));}
 if(index===0&&plan.garage){const r=plan.garage.rect;svg.append(rect(r,{fill:'#e4e1d9',stroke:'#34443b','stroke-width':.28}),node('text',{x:r[0]+6,y:11,'font-size':1,'text-anchor':'middle'},'Garage · 264 sf'));}
 svg.append(node('text',{x:(minX+maxX)/2,y:minY-1,'font-size':1,'text-anchor':'middle',fill:'#56665b'},'Street side'),line([minX,maxY+1.5],[minX+5,maxY+1.5],{stroke:'#34443b','stroke-width':.18}),node('text',{x:minX+5.5,y:maxY+1.8,'font-size':.9,fill:'#34443b'},'5 ft'));
}
