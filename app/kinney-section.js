export function showKinneySection(container,h,year){
 const ns='http://www.w3.org/2000/svg', svg=document.createElementNS(ns,'svg');
 svg.setAttribute('viewBox','0 0 650 205');svg.setAttribute('role','img');
 const delta=h.rear.floor-h.front.floor;
 svg.setAttribute('aria-label',`Section from Kinney Avenue to the living room. ${h.entry.steps.length} entry steps and ${h.inside.steps.length} inside steps raise the living floor ${delta.toFixed(1)} feet above the porch. Natural grade is shown without vertical exaggeration.`);
 const el=(tag,attrs,text)=>{const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(text)n.textContent=text;svg.append(n);return n;};
 const x=y=>27+(y-h.streetY)/(h.section.at(-1)[0]-h.streetY)*595;
 const scale=x(1)-x(0),z=a=>139-(a-h.base)*scale;
 const path=(points,fill,stroke='none',extra={})=>el('polyline',{points:points.map(([a,b])=>`${x(a).toFixed(2)},${z(b).toFixed(2)}`).join(' '),fill,stroke,'stroke-width':2,'stroke-linejoin':'round',...extra});
 const porch=h.landing.start, split=h.rear.a,end=h.rear.b,roof=h.wallHeight+h.pitch+.27;
 for(const [a,b,floor,fill] of [[h.door.y,split,h.front.floor,'#f1e4cd'],[split,end,h.rear.floor,'#e3ceb4']]){
  path([[a,floor],[a,floor+roof],[b,floor+roof],[b,floor],[a,floor]],fill,'#59493b');
 }
 path([[porch,h.front.floor+8.36],[h.door.y,h.front.floor+8.36]],'none','#59493b');
 const [first,last]=[h.section[0][0],h.section.at(-1)[0]];
 path([[first,h.base-7],...h.section,[last,h.base-7]],'#dce2cd');
 path(h.section,'none','#526b43');
 const steps=f=>[[f.start,f.low],...f.steps.flatMap(s=>[[s.y,s.top],[s.y+s.depth,s.top]])];
 path([...h.walk,...steps(h.entry),[h.door.y,h.front.floor],[h.inside.start,h.front.floor],...steps(h.inside),[end,h.rear.floor]],'none','#925030',{'stroke-width':3});
 const text=(a,b,t,attrs={})=>el('text',{x:x(a),y:b,'font-size':17,fill:'#30271f',...attrs},t);
 text(h.streetY,31,'KINNEY AVE');text(h.walk[0][0],195,'Assumed lot entry',{'text-anchor':'middle'});
 text(9,107,'Entry · 0 ft',{'text-anchor':'middle'});
 text(37,96,`Living · +${delta.toFixed(1)} ft`,{'text-anchor':'middle'});
 path([[end-10,h.base-6],[end,h.base-6]],'none','#59493b');
 text(end-5,195,'10 ft',{'text-anchor':'middle'});
 path([[h.walk[0][0],h.base-7],[h.walk[0][0],h.walk[0][1]+1.5]],'none','#766752',{'stroke-dasharray':'3 4','stroke-width':1});
 const caption=document.createElement('p');caption.textContent=`Green: existing ground (${year?`${year} LiDAR`:'LiDAR'}). Brown: proposed walk and floors. The street edge and access are assumed; not a survey.`;
 container.replaceChildren(svg,caption);
}
