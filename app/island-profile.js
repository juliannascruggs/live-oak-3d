// Floor coordinates in millimeters; rings never repeat their closing vertex.
const EPS=1e-6;
export const IN=25.4, FT=304.8;
export const bounds=p=>{const x=p.map(a=>a[0]),z=p.map(a=>a[1]),a=Math.min(...x),b=Math.min(...z),c=Math.max(...x),d=Math.max(...z);return {a,b,c,dz:d,w:c-a,d:d-b,x:(a+c)/2,z:(b+d)/2};};
const edges=p=>p.map((a,i)=>[a,p[(i+1)%p.length]]);
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const area=p=>edges(p).reduce((s,[a,b])=>s+a[0]*b[1]-a[1]*b[0],0)/2;
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
function pointDist(p,a,b){const x=b[0]-a[0],z=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*x+(p[1]-a[1])*z)/(x*x+z*z||1)));return dist(p,[a[0]+t*x,a[1]+t*z]);}
function intersects(a,b,c,d){
 const p=cross(a,b,c),q=cross(a,b,d),r=cross(c,d,a),s=cross(c,d,b);
 return (p*q<0&&r*s<0)||Math.abs(p)<EPS&&pointDist(c,a,b)<EPS||Math.abs(q)<EPS&&pointDist(d,a,b)<EPS||Math.abs(r)<EPS&&pointDist(a,c,d)<EPS||Math.abs(s)<EPS&&pointDist(b,c,d)<EPS;
}
function crossing(p){const e=edges(p);return e.some(([a,b],i)=>e.slice(i+2).some(([c,d],j)=>!(i===0&&i+2+j===e.length-1)&&intersects(a,b,c,d)));}
export function inside(p,ring){let hit=false;for(const [a,b] of edges(ring)){if(pointDist(p,a,b)<EPS)return true;if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])hit=!hit;}return hit;}
export const rectRing=([a,b,c,d])=>[[a,b],[c,b],[c,d],[a,d]];
export function containsRect(ring,[a,b,c,d],margin=0){
 a-=margin;b-=margin;c+=margin;d+=margin;
 if(!rectRing([a,b,c,d]).every(p=>inside(p,ring)))return false;
 // A polygon edge entering the open rectangle invalidates it, even when all corners fit.
 for(const [p,q] of edges(ring)){
  let lo=0,hi=1;
  for(const [i,min,max] of [[0,a,c],[1,b,d]]){const v=q[i]-p[i];if(Math.abs(v)<EPS){if(p[i]<=min+EPS||p[i]>=max-EPS){hi=-1;break;}}else{const t=(min-p[i])/v,u=(max-p[i])/v;lo=Math.max(lo,Math.min(t,u));hi=Math.min(hi,Math.max(t,u));}}
  if(hi-lo>EPS)return false;
 }
 return true;
}
export function gap(a,b){const ea=edges(a),eb=edges(b);if(inside(a[0],b)||inside(b[0],a))return 0;let best=Infinity;for(const [p,q] of ea)for(const [r,s] of eb){if(intersects(p,q,r,s))return 0;best=Math.min(best,pointDist(p,r,s),pointDist(q,r,s),pointDist(r,p,q),pointDist(s,p,q));}return best;}
export const families=['rectangle','rounded','stadium','kidney','c-shape','sketch'];
export function preset(f,w,d,r){
 const a=w/2,b=d/2;
 if(f==='rectangle')return rectRing([-a,-b,a,b]);
 if(f==='c-shape')return [[-a,-b],[a,-b],[a,-b*.46],[-a*.46,-b*.46],[-a*.46,b*.46],[a,b*.46],[a,b],[-a,b]];
 if(f==='kidney'){
  const p=Array.from({length:64},(_,i)=>{const t=i/64*2*Math.PI,x=Math.cos(t),z=Math.sin(t);return [x*(1+.11*z),z+.39*(1-x*x)+.12*x*z];});
  const v=bounds(p);return p.map(([x,z])=>[(x-v.x)*w/v.w,(z-v.z)*d/v.d]);
 }
 r=Math.min(a,b,f==='stadium'?Infinity:r);if(r<1)return preset('rectangle',w,d,0);
 const n=Math.max(4,Math.ceil(Math.PI/2/(2*Math.acos(1-.5/r))));
 return [[a-r,b-r],[-a+r,b-r],[-a+r,-b+r],[a-r,-b+r]].flatMap(([x,z],j)=>Array.from({length:n+1},(_,i)=>{const t=(j+i/n)*Math.PI/2;return [x+r*Math.cos(t),z+r*Math.sin(t)];})).filter((p,i,all)=>dist(p,all[(i+1)%all.length])>EPS);
}
function simplify(p,tol){if(p.length<=2)return p;let k=0,max=tol;for(let i=1;i<p.length-1;i++){const d=pointDist(p[i],p[0],p.at(-1));if(d>max){max=d;k=i;}}return k?[...simplify(p.slice(0,k+1),tol).slice(0,-1),...simplify(p.slice(k),tol)]:[p[0],p.at(-1)];}
function canonical(p){if(area(p)<0)p=[...p].reverse();let k=0;for(let i=1;i<p.length;i++)if(p[i][0]<p[k][0]||p[i][0]===p[k][0]&&p[i][1]<p[k][1])k=i;return [...p.slice(k),...p.slice(0,k)];}
export const validRing=p=>Array.isArray(p)&&p.length>=3&&p.length<=2048&&Array.from(p).every(a=>Array.isArray(a)&&a.length===2&&a.every(Number.isFinite))&&Math.abs(area(p))>100&&edges(p).every(([a,b])=>dist(a,b)>EPS)&&!crossing(p);
const distanceTo=(p,r)=>Math.min(...edges(r).map(([a,b])=>pointDist(p,a,b)));
function sample(p,step=35){return edges(p).flatMap(([a,b])=>{const n=Math.max(1,Math.ceil(dist(a,b)/step));return Array.from({length:n},(_,i)=>[a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n]);});}
const error=(a,b)=>Math.max(...sample(a).map(p=>distanceTo(p,b)),...sample(b).map(p=>distanceTo(p,a)));
export function cleanStroke(samples,closure,{force=false}={}){
 if(samples.length<4||samples.length>2048||samples.some(p=>!p?.every(Number.isFinite)))return {code:'small'};
 let p=[];for(const q of samples)if(!p.length||dist(p.at(-1),q)>=2)p.push(q);
 if(p.length<4)return {code:'small'};
 const end=dist(p[0],p.at(-1)),travel=p.slice(1).reduce((n,q,i)=>n+dist(q,p[i]),0);
 if(!force&&end>Math.min(closure,travel*.05))return {code:'open'};
 if(end<2)p.pop();if(crossing(p))return {code:'crossing'};
 // Choose a dominant axis using the ink covariance sampled at uniform distance.
 p=canonical(p);const raw=bounds(p);if(Math.max(raw.w,raw.d)>13000)return {code:'size'};
 const uniform=sample(p), avg=i=>uniform.reduce((s,q)=>s+q[i],0)/uniform.length,mx=avg(0),mz=avg(1);
 const cov=uniform.reduce(([xx,xz,zz],[x,z])=>[xx+(x-mx)**2,xz+(x-mx)*(z-mz),zz+(z-mz)**2],[0,0,0]);
 // Prefer world axes when the measured orientation is unstable or almost aligned.
 const angle=Math.hypot(cov[0]-cov[2],2*cov[1])<.10*(cov[0]+cov[2])?0:.5*Math.atan2(2*cov[1],cov[0]-cov[2]);
 const yaw=Math.abs(angle)<.045?0:angle,c=Math.cos(yaw),s=Math.sin(yaw);
 p=canonical(p.map(([x,z])=>[x*c+z*s,-x*s+z*c]));const b=bounds(p);
 if(b.w<450||b.d<350||b.w>7000||b.d>3500||Math.abs(area(p))<80000)return {code:'size'};
 p=p.map(([x,z])=>[x-b.x,z-b.z]);
 let k=1;for(let i=2;i<p.length;i++)if(dist(p[0],p[i])>dist(p[0],p[k]))k=i;
 function simplifyRing(t){return canonical([...simplify(p.slice(0,k+1),t).slice(0,-1),...simplify([...p.slice(k),p[0]],t).slice(0,-1)]);}
 const options=[];
 const add=(name,family,ring,radius=50)=>{if(ring.length>128||!validRing(ring))return;const deviation=error(p,ring);if(options.some(o=>error(o.ring,ring)<7))return;options.push({name,family,ring,radius,deviation});};
 for(const tolerance of [7,12,20,30]){const r=simplifyRing(tolerance);if(r.length<=128&&validRing(r)){add('Closest to sketch','sketch',r);break;}}
 if(!options.length)return {code:'complex'};
 const r=simplifyRing(17); // Chamfer subtle turns only; preserve hard corners and meaningful notches.
 const soft=r.flatMap((a,i)=>{const b=r[(i+r.length-1)%r.length],c=r[(i+1)%r.length],l=dist(a,b),m=dist(a,c),cos=((a[0]-b[0])*(c[0]-a[0])+(a[1]-b[1])*(c[1]-a[1]))/(l*m);if(cos<.55)return [a];const mix=(v,t)=>[a[0]+(v[0]-a[0])*t,a[1]+(v[1]-a[1])*t];return [mix(b,Math.min(.28,30/l)),a,mix(c,Math.min(.28,30/m))].map((q,j,P)=>j===1?[(P[0][0]+6*a[0]+P[2][0])/8,(P[0][1]+6*a[1]+P[2][1])/8]:q);});
 if(error(p,soft)<=45)add('Softened sketch','sketch',soft);
 const templates=[['Rounded rectangle','rounded',Math.min(100,b.d*.12)],['Stadium','stadium',0],['Kidney','kidney',0]].map(([name,f,rad])=>({name,f,rad,ring:preset(f,b.w,b.d,rad)})).map(t=>({...t,err:error(p,t.ring)})).sort((a,b)=>a.err-b.err);
 for(const t of templates)if(options.length<4&&t.err<=Math.max(65,b.d*(t.f==='stadium'?.23:.17)))add(t.name,t.f,t.ring,t.rad);
 return {options,origin:[b.x*c-b.z*s,b.x*s+b.z*c],yaw,raw:p};
}
