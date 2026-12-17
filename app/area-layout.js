import {inside,touches} from './plan-area.js';
const hit=(a,b)=>a[0]<b[2]-.01&&a[2]>b[0]+.01&&a[1]<b[3]-.01&&a[3]>b[1]+.01;
const rect=(x,z,w,d)=>[x-w/2,z-d/2,x+w/2,z+d/2];
const sample=(b,fn)=>{const n=Math.ceil((b[2]-b[0])*3),m=Math.ceil((b[3]-b[1])*3);for(let i=0;i<=n;i++)for(let j=0;j<=m;j++)if(!fn([b[0]+(b[2]-b[0])*i/n,b[1]+(b[3]-b[1])*j/m]))return false;return true;};
export const feedbackRules=notes=>({hall:notes.some(t=>/door.{0,32}(hall|corridor)/i.test(t)),oak:notes.some(t=>/\b(?:white oak|light oak)\b/i.test(t)),shelves:notes.some(t=>/\bopen shel(?:f|ves|ving)\b/i.test(t))});
const clearance=80/12, bathWidth=2.75, bathDepth=4.75;
// Check every cell induced by the tread edges, so a gap cannot be counted as headroom.
function stairCoverage(box,stairs){
 const eligible=stairs.filter(s=>s.headroom>=clearance&&hit(box,s.bounds));
 const edges=(lo,hi,axis)=>[lo,...eligible.flatMap(s=>[s.bounds[axis],s.bounds[axis+2]]).filter(v=>v>lo&&v<hi),hi].sort((a,b)=>a-b);
 const xs=edges(box[0],box[2],0),zs=edges(box[1],box[3],1);
 let headroom=Infinity;
 for(let i=1;i<xs.length;i++)for(let j=1;j<zs.length;j++){
  if(xs[i]-xs[i-1]<1e-5||zs[j]-zs[j-1]<1e-5)continue;
  const x=(xs[i-1]+xs[i])/2,z=(zs[j-1]+zs[j])/2;
  const covering=eligible.filter(({bounds:b})=>x>=b[0]&&x<=b[2]&&z>=b[1]&&z<=b[3]);
  if(!covering.length)return 0;
  headroom=Math.min(headroom,...covering.map(s=>s.headroom));
 }
 return headroom;
}
function* stairBaths(stairs,obstacles=[]){
 const high=stairs.filter(s=>s.headroom>=clearance).map(s=>s.bounds);
 for(const x of new Set([...high.flatMap(b=>[b[0],b[2]-bathWidth]),...obstacles.flatMap(b=>[b[2]+.025,b[0]-bathWidth-.025]).filter(x=>high.some(b=>x>=b[0]&&x+bathWidth<=b[2]))]))for(const z of new Set(high.flatMap(b=>[b[1],b[3]-bathDepth]))){
  const box=[x,z,x+bathWidth,z+bathDepth],headroom=stairCoverage(box,stairs);
  if(headroom)yield {box,headroom};
 }
}
export const hasStairBathFootprint=stairs=>!stairBaths(stairs).next().done;
export function layoutConcepts(ctx,text,rules={},emit=()=>{}){
 if(!/\b(?:dirty kitchen|scullery|prep kitchen|back kitchen)\b/i.test(text))return [];
 const bathAsked=/\b(?:half bath|powder room)\b/i.test(text), under=/\b(?:under\w*|beneath)\b.*\bstairs?\b/i.test(text);
 const fits=b=>sample(b,p=>inside(p,ctx.outline)&&touches(ctx.area,p))&&![...ctx.walls,...ctx.obstacles].some(v=>hit(b,v));
 const span=ctx.outline.reduce((b,[x,z])=>[Math.min(x,b[0]),Math.min(z,b[1]),Math.max(x,b[2]),Math.max(z,b[3])],[Infinity,Infinity,-Infinity,-Infinity]);
 const grid=function*(x,z,s=.5){for(let X=span[0]+x/2;X+x/2<span[2];X+=s)for(let Z=span[1]+z/2;Z+z/2<span[3];Z+=s)yield rect(X,Z,x,z);};
 const bath=[];
 if(bathAsked){
  // Reserve the bathroom separately from the kitchen and keep its approach clear.
  const candidates=under?stairBaths(ctx.stairs,[...ctx.walls,...ctx.obstacles]):(function*(){for(const box of grid(3.2,6,1))yield {box,headroom:9};})();
  for(const {box:b,headroom} of candidates){
   if(!fits(b))continue;
   for(const side of [1,-1]){
    const approach=rect((b[0]+b[2])/2,(side===1?b[3]:b[1])+side*1.375,2.25,2.75);
    if(!fits(approach))continue;
    const point=[(approach[0]+approach[2])/2,(approach[1]+approach[3])/2];
    const hall=(ctx.halls??[]).some(poly=>inside(point,poly));
    bath.push({box:b,approach,headroom,side,door:hall?'hall':'outward'});
   }
   if(bath.length>=24)break;
  }
  if(rules.hall)bath.sort((a,b)=>Number(b.door==='hall')-Number(a.door==='hall'));
  if(!bath.length)return [];
 }else bath.push(null);
 const choices=[];
 const variants=[['Linear prep wall',9,2,false,'#655443'],['Compact cleanup run',7.5,2.25,true,'#66786e'],['Long pantry run',10.5,2,false,'#8d7762']];
 for(const [name,width,depth,reverse,tone] of variants){
  let best=null;
  for(const vertical of [false,true])for(const b of grid(vertical?depth:width,vertical?width:depth,1)){
   if(!fits(b))continue;const [x,z,X,Z]=b;const approach=vertical?[X,z,X+3,Z]:[x,Z,X,Z+3];if(!fits(approach))continue;
   const wash=bath.find(c=>!c||![b,approach].some(r=>hit(r,c.box)||hit(r,c.approach)));if(wash===undefined)continue;
   const score=Math.hypot((x+X)/2-ctx.area.anchor[0],(z+Z)/2-ctx.area.anchor[1])+(choices.some(c=>hit(c.run,b))?3:0);
   if(!best||score<best.score)best={b,vertical,wash,score};
  }
  if(!best)continue;
  const {b,vertical,wash}=best,[x,z,X,Z]=b, color=rules.oak?'#b89567':tone;
  const piece=(kind,bounds,h,color='#efede6',lift=0)=>({kind,bounds,h,color,lift});
  const segment=(a,b)=>vertical?[x,z+a,X,z+b]:[x+a,z,x+b,Z];
  const zones=[[0,2,'dishwasher'],[2,4.5,'sink'],[4.5,width,'cabinet']];
  const pieces=zones.map(([lo,hi,k])=>piece(k,segment(reverse?width-hi:lo,reverse?width-lo:hi),3,k==='dishwasher'?'#737e7c':color));
  if(rules.shelves)pieces.push(piece('shelf',vertical?[x,z,x+.85,Z]:[x,z,X,z+.85],.13,color,4.7));
  if(wash){const [a,c,A,C]=wash.box, mid=(a+A)/2, h=Math.min(7,wash.headroom), t=.10;
   const at=(lo,hi)=>wash.side===-1?[c+lo,c+hi]:[C-hi,C-lo];
   const part=(kind,l,r,lo,hi,height,finish)=>{const [z,Z]=at(lo,hi);return piece(kind,[l,z,r,Z],height,finish);};
   const width=2.25, depth=C-c;
   pieces.push(part('partition',a,a+t,0,depth,h),part('partition',A-t,A,0,depth,h),part('partition',a+t,A-t,depth-t,depth,h),part('door',mid-width/2,mid+width/2,0,t,clearance,'#bc9f78'),part('partition',a+t,mid-width/2,0,t,h),part('partition',mid+width/2,A-t,0,t,h),part('toilet',mid-.62,mid+.62,depth-t-2,depth-t,2.5),part('vanity',a+t,a+t+1.15,.10,.85,2.9,color));
  }
  const concept={title:name+(wash?' + half bath':''),run:b,bath:wash,hallRequested:!!wash&&!!rules.hall,pieces,level:ctx.level,summary:reverse?'Dishwasher at the opposite end to separate prep from cleanup.':'Prep sink, dishwasher and continuous counter with storage underneath.'};choices.push(concept);emit(concept);
 }
 return choices;
}
