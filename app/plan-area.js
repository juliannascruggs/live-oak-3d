const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
export function station(p,{a,b}){const l=dist(a,b);return ((p[0]-a[0])*(b[0]-a[0])+(p[1]-a[1])*(b[1]-a[1]))/l;}
const point=(w,s)=>w.a.map((x,i)=>x+(w.b[i]-x)*s/w.length);
export function inside(p,poly){let yes=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const a=poly[i],b=poly[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])yes=!yes;}return yes;}
export function touches(area,p,margin=0){return area.strokes.some(s=>s.points.some(q=>dist(p,q)<=s.radius+margin))||area.rooms.some(r=>inside(p,r.poly));}
// The SVG paint is a round-capped, round-joined stroke: a union of capsules.
// A room is touched when any capsule intersects its polygon, including edges
// where neither the room's vertices nor the stroke center lies inside the other.
const segmentDistance=(p,a,b)=>{const dx=b[0]-a[0],dz=b[1]-a[1],d=dx*dx+dz*dz,t=d?Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dz)/d)):0;return dist(p,[a[0]+t*dx,a[1]+t*dz]);};
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
function segmentGap(a,b,c,d){
 const x=cross(a,b,c),y=cross(a,b,d),u=cross(c,d,a),v=cross(c,d,b);
 if(x*y<0&&u*v<0)return 0;
 return Math.min(segmentDistance(a,c,d),segmentDistance(b,c,d),segmentDistance(c,a,b),segmentDistance(d,a,b));
}
export function touchesRoom(area,room){
 if(area.rooms.includes(room))return true;
 const poly=room.poly;
 return area.strokes.some(({points,radius})=>points.some((p,i)=>{
  const q=points[i-1]??p;
  return inside(p,poly)||inside(q,poly)||poly.some((a,j)=>segmentGap(p,q,a,poly[(j+1)%poly.length])<radius);
 }));
}
export function touchedWall(area,w){return Array.from({length:Math.ceil(w.length*4)+1},(_,i)=>Math.min(i/4,w.length)).some(s=>touches(area,point(w,s),w.depth/2));}
export function openingIntent(text){return text.trim().toLowerCase().replace(/[.!?]+$/,'').match(/^(?:please )?(?:put|add|place|install|cut)(?: in)? (?:a |an )?(door|window|opening)(?: (?:right )?here| in (?:this|the) wall)?$/)?.[1]??(/^(?:please )?open this up[.!?]*$/i.test(text)?'opening':null);}
export function openingFor(area,walls,kind,ops){
 const wIn=kind==='window'?36:32,h=kind==='window'?42:80,sill=kind==='window'?36:0,half=wIn/24;
 const candidates=[];
 for(const w of walls){
  if(!w.cuttable||w.height*12<=h+sill+1||w.length<2*half+.1)continue;
  const prior=ops.filter(o=>o.target===w.id);
  if(prior.some(o=>!['opening','finish','label'].includes(o.kind)))continue;
  if(!touchedWall(area,w))continue;
  const s=Math.max(half+.05,Math.min(w.length-half-.05,station(area.anchor,w))), p=point(w,s);
  if(!touches(area,p,w.depth/2)||prior.some(o=>o.kind==='opening'&&Math.abs(s-w.length/2-o.station)<half+o.w/24+.05))continue;
  candidates.push({w,s,d:dist(area.anchor,p)});
 }
 candidates.sort((a,b)=>a.d-b.d);const hit=candidates[0];
 if(!hit)throw Error('Paint a clear stretch of one interior wall, away from corners and existing openings.');
 if(candidates[1]&&candidates[1].d-hit.d<.12)throw Error('Two walls are equally close. Paint a smaller spot on the wall you want.');
 return {target:hit.w.id,kind:'opening',openingType:kind,w:wIn,h,sill,station:hit.s-hit.w.length/2};
}
export function openingLine(w,op){const s=w.length/2+op.station;return [point(w,s-op.w/24),point(w,s+op.w/24)];}
export function areaSummary(area,outline){
 const points=[...area.strokes.flatMap(s=>s.points.flatMap(([x,z])=>[[x-s.radius,z-s.radius],[x+s.radius,z+s.radius]])),...area.rooms.flatMap(r=>r.poly)];
 if(!points.length)return 0;
 const xs=points.map(p=>p[0]),zs=points.map(p=>p[1]);let count=0;
 for(let x=Math.min(...xs)+.25;x<Math.max(...xs);x+=.5)for(let z=Math.min(...zs)+.25;z<Math.max(...zs);z+=.5)if(inside([x,z],outline)&&touches(area,[x,z]))count++;
 return Math.round(count/4);
}
