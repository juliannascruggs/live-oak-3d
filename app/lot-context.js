const finite=Number.isFinite;
const xy=p=>Array.isArray(p)&&p.length===2&&p.every(finite);
const valid=(list,n)=>Array.isArray(list)?list.filter(p=>Array.isArray(p)&&p.length>=n&&p.every(xy)):[];
const radians=Math.PI/180;
const add=(a,b,t)=>a.map((v,i)=>v+b[i]*t);
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1];
export const direction=(a)=>[Math.sin(a*radians),Math.cos(a*radians)];
export function nearest(p,paths){
 let distance=Infinity,point=null;
 for(const path of paths)for(let i=1;i<path.length;i++){
  const a=path[i-1],v=sub(path[i],a),n=dot(v,v);
  const q=add(a,v,n?Math.max(0,Math.min(1,dot(sub(p,a),v)/n)):0),d=Math.hypot(...sub(p,q));
  if(d<distance){point=q;distance=d;}
 }
 return {point,distance};
}
export function siteContext(site){
 const raw=site.context;
 const c=raw?.schema_version===1&&raw.frame?.epsg===2277&&raw.frame.units==='us_survey_foot'?raw:{};
 const edge=c.street?.status==='ok'?valid(c.street.edge_paths,2):[],centerline=valid(c.street?.centerline_paths,2);
 const paths=edge.length?edge:centerline,mode=edge.length?'edge':centerline.length?'centerline':xy(site.streetPoint)?'point':'unknown';
 const center=site.lot.reduce((s,p)=>add(s,p,1/site.lot.length),[0,0]);
 const fields=c.sun;
 const sun=fields?.status==='ok'&&fields.timezone==='America/Chicago'&&[fields.latitude,fields.longitude,fields.true_north_grid_bearing_deg].every(finite)&&Math.abs(fields.latitude)<=90&&Math.abs(fields.longitude)<=180?fields:null;
 const buildings=(c.buildings?.status==='ok'?c.buildings.features??[]:[]).flatMap(b=>valid(b.rings,3).map(r=>({ring:[...r,r[0]],height:finite(b.height_ft)&&b.height_ft>0&&b.height_ft<=300?b.height_ft:null})));
 const trees=(c.trees?.status==='ok'?c.trees.features??[]:[]).map(t=>t.xy).filter(xy);
 return {street:{mode,paths,centerline,point:nearest(center,paths).point??(xy(site.streetPoint)?site.streetPoint:null),name:c.street?.name,date:c.street?.capture_date},sun,buildings,trees,treesStatus:c.trees?.status,partial:[c.street,c.buildings,c.trees].some(l=>l?.truncated)};
}
// NOAA fractional-year solar equations, geometric altitude, no refraction.
// Each study uses 4 pm Austin local time (summer CDT, winter CST).
export function seasonalSun(sun,season){
 if(!sun)return null;
 const summer=season==='summer',day=summer?172:355,utcHour=summer?21:22;
 const g=2*Math.PI/365*(day-1+(utcHour-12)/24);
 const eq=229.18*(.000075+.001868*Math.cos(g)-.032077*Math.sin(g)-.014615*Math.cos(2*g)-.040849*Math.sin(2*g));
 const d=.006918-.399912*Math.cos(g)+.070257*Math.sin(g)-.006758*Math.cos(2*g)+.000907*Math.sin(2*g)-.002697*Math.cos(3*g)+.00148*Math.sin(3*g);
 const h=((utcHour*60+eq+4*sun.longitude)/4-180)*radians,l=sun.latitude*radians;
 const e=-Math.cos(d)*Math.sin(h),n=Math.cos(l)*Math.sin(d)-Math.sin(l)*Math.cos(d)*Math.cos(h),up=Math.sin(l)*Math.sin(d)+Math.cos(l)*Math.cos(d)*Math.cos(h);
 const azimuth=(Math.atan2(e,n)/radians+360)%360,altitude=Math.asin(up)/radians;
 return {azimuth,altitude,gridAzimuth:(azimuth+sun.true_north_grid_bearing_deg+360)%360};
}
function inside(p,ring){let on=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){
 const a=ring[i],b=ring[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])on=!on;
 }return on;}
export function treeDistance(outline,trees){return Math.min(Infinity,...trees.map(p=>inside(p,outline)?0:nearest(p,[[...outline,outline[0]]]).distance));}
export function responseFor(h,c){
 const W=h.w*h.sx,D=h.d*h.sy, at=(x,y)=>add(add(h.origin,h.u,x),h.n,y);
 const faces=[['front',at(W/2,0),h.n.map(v=>-v)],['back',at(W/2,D),h.n],['left',at(0,D/2),h.u.map(v=>-v)],['right',at(W,D/2),h.u]];
 const rings=c.buildings.map(b=>b.ring),nearestFace=faces.map(([name,p,v])=>{const m=nearest(p,rings);return {name,...m,toward:m.point&&dot(sub(m.point,p),v)>m.distance*.55};}).filter(m=>m.toward&&m.distance<=36).sort((a,b)=>a.distance-b.distance)[0];
 const solar=seasonalSun(c.sun,'summer'),ray=solar&&direction(solar.gridAzimuth);
 const shade=ray&&solar.altitude>0?faces.reduce((best,f)=>dot(f[2],ray)>dot(best[2],ray)?f:best)[0]:null;
 return {street:c.street.mode,privacy:nearestFace?.name,shade,treeClear:c.trees.length>0&&treeDistance(h.outline,c.trees)>=6};
}
