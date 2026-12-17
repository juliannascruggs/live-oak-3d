import {terrainHeight} from './site-terrain.js';
import {foundationStations} from './graded-terrain.js';

// A single hand-authored study, not an address-general house generator.
export function kinneySplit({site,front:edge,u,n,world,fits,inside,area}){
 if(!/^1208 KINNEY AVE(?:, AUSTIN(?:, TX)?)?$/i.test(site.address?.trim()??''))return null;
 const {lot,terrain,streetPoint}=site;
 if(!streetPoint||terrain.vertices.some(p=>!Number.isFinite(p[2])))return null;
 const project=(p,v)=>p[0]*v[0]+p[1]*v[1];
 const edgeY=project(edge.a,n), center=project(streetPoint,u)+5;
 const W=22, doorX=W*.65+2, pitch=4.1, porch=4, F=22, R=52, H=9, eave=.85;
 const streetRoomWidth=12.8, doorRecess=3.5;
 const origin=world(center-doorX,edgeY+31);
 const xy=(x,y)=>origin.map((p,i)=>p+u[i]*x+n[i]*y);
 const sample=(x,y)=>terrainHeight(terrain,...xy(x,y));
 const rect=(a,b,c,d)=>[[a,b],[c,b],[c,d],[a,d]].map(([x,y])=>xy(x,y));
 const roofOutline=rect(-eave,-porch-eave,W+eave,R+eave);
 if(!fits(roofOutline))return null;
 const wing=(a,b)=>{
  const outline=a===0?[[0,0],[streetRoomWidth,0],[streetRoomWidth,doorRecess],[W,doorRecess],[W,b],[0,b]].map(p=>xy(...p)):rect(0,a,W,b),grade=foundationStations(terrain,outline,terrainHeight);
  // Also include interior mesh vertices: every DEM triangle clipped by this
  // rectangle reaches its extrema either there or at a perimeter station.
  const local=(p,v)=>(p[0]-origin[0])*v[0]+(p[1]-origin[1])*v[1];
  const high=Math.max(...grade.map(p=>p[2]),...terrain.vertices.filter(p=>{
   const x=local(p,u),y=local(p,n);return x>0&&x<W&&y>a&&y<b;
  }).map(p=>p[2]));
  return {a,b,outline,grade,high,floor:high+.12};
 };
 const front=wing(0,F), rear=wing(F,R);
 if(rear.floor-front.floor<.75||rear.floor-front.floor>3)return null;
 function flight(start,end,low,high){
  if(high<=low)return null;
  const count=Math.max(2,Math.ceil((high-low)/.60)),depth=(end-start)/count;
  if(depth<.92)return null;
  return {start,end,low,high,steps:Array.from({length:count},(_,i)=>({y:start+i*depth,depth,top:i===count-1?high:low+(high-low)*(i+1)/count}))};
 }
 const landing={start:-porch,end:doorRecess,top:front.floor};
 // Pick a compact flight that reaches original grade at its toe. No
  // fictional curb: the walk starts just inside the GIS parcel edge.
 const start=-30.5, streetY=project(streetPoint,n)-project(origin,n), width=4.5;
 if(streetY>=start||streetY<start-45)return null;
 const sectionProfile=(a,b,x=doorX)=>{
  const stations=foundationStations(terrain,[xy(x,a),xy(x,b)],terrainHeight);
  const end=xy(x,b);
  const i=stations.findIndex(p=>Math.hypot(p[0]-end[0],p[1]-end[1])<1e-8);
  return stations.slice(0,i+1).map(([e,q,z],j)=>[j===0?a:j===i?b:(e-origin[0])*n[0]+(q-origin[1])*n[1],z]);
 };
 let entry;
 for(let treadRun=2;treadRun<=8;treadRun+=.5){
  const toe=landing.start-treadRun;
  const low=sample(doorX,toe)+.035;
  const candidate=flight(toe,landing.start,low,landing.top);
  if(!candidate)continue;
  const clear=[-1,0,1].every(side=>{
   const x=doorX+side*width/2;
   return [...candidate.steps.map(s=>[s.y,s.y+s.depth,s.top]),[landing.start,landing.end,landing.top]].every(([a,b,top])=>sectionProfile(a,b,x).every(([,z])=>z<=top));
  });
  if(clear){entry=candidate;break;}
 }
 const interior=flight(F-4,F,front.floor,rear.floor);
 if(!entry||!interior)return null;
 const lanes=[doorX-width/2,doorX,doorX+width/2];
 const ys=[...new Set(lanes.flatMap(x=>sectionProfile(start,entry.start,x).map(([y])=>y)))].sort((a,b)=>a-b);
 const walk=ys.map(y=>[y,sample(doorX,y)+.035]);walk[walk.length-1]=[entry.start,entry.low];
 // Follow the cross slope as well, flattening only at the stair toe. The
 // exposed/cut edges are proposed, not an accessibility or drainage design.
 const walkRows=ys.map(y=>lanes.map(x=>{
  const a=Math.max(0,1-(entry.start-y)/2);
  return [x,y,a*entry.low+(1-a)*(sample(x,y)+.035)];
 }));
 const allInside=rect(doorX-width/2,start,doorX+width/2,doorRecess).every(p=>inside(p,lot));
 if(!allInside||walk.length<3)return null;
 const section=sectionProfile(streetY,R+6);
 const sqft=W*R-(W-streetRoomWidth)*doorRecess,footprint=W*R+(W-streetRoomWidth)*porch;
 if(footprint/area>.4)return null;
 return {kind:'kinney-split',name:'Kinney Split House',u,n,origin,w:W,d:R,sx:1,sy:1,base:front.floor,front,rear,roofOutline,
  streetRoomWidth,door:{x:doorX,y:doorRecess,floor:front.floor,facing:n.map(v=>-v)},entry,landing,inside:interior,streetY,walk,walkRows,section,width,pitch,height:rear.floor+H+pitch+.21-Math.min(...front.grade.map(p=>p[2]),...rear.grade.map(p=>p[2])),wallHeight:H,
  stories:1,sqft,footprint,coverage:footprint/area,outline:rect(0,-porch,W,R),grade:[...front.grade,...rear.grade],
  note:'A small street gable projects past a deep, low porch. The walk steps up to the recessed door; the living room rises with the lot behind it.'};
}
