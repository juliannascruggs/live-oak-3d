import {DEFAULT_PROGRAM,roomAllowance} from './buyer-program.js';

const area=([,,w,d])=>w*d;
const overlap=(a,b)=>Math.min(a[0]+a[2],b[0]+b[2])-Math.max(a[0],b[0])>.001&&Math.min(a[1]+a[3],b[1]+b[3])-Math.max(a[1],b[1])>.001;
const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
const T=.5;
// Outer facade coordinates, in the same local feet as houseMassing.
export function upperEnvelope(h){
 if(h.stories!==2||h.kind==='kinney-split'||h.kind==='hill')return null;
 const W=h.w*h.sx,D=h.d*h.sy;
 if(h.kind==='stack'){const [x,y,w,d]=h.levels[1]??[2,1,31,43];return {rect:[x*h.sx,y*h.sy,w*h.sx,d*h.sy],z:10};}
 const p=h.porchDepth??9*h.sy,d=(h.kind==='court'?18*h.sy:D)-4;
 return {rect:[2.5,h.kind==='court'?2:Math.min(p+2,D-d-1),W-5,d],z:10.1};
}
function envelope(h){
 const W=h.w*h.sx,D=h.d*h.sy,R=h.recess,E=h.entryDepth;
 if(h.kind==='hill'){
  const y=h.courtDepth,x=h.courtX,r=x+h.courtWidth;
  return [{z:0,core:[0,y,W,D-y],wings:[[0,0,x,y],[r,y*.33,W-r,y*.67]]}];
 }
 if(h.kind==='kinney-split')return [
  {z:h.front.floor-h.base,core:[0,h.door.y,W,h.inside.start-h.door.y],wings:[[0,0,h.streetRoomWidth,h.door.y]]},
  {z:h.rear.floor-h.base,core:[0,h.rear.a,W,h.rear.b-h.rear.a],wings:[]}];
 const B=h.kind==='court'?18*h.sy-h.courtShade:D;
 const p=h.porchDepth??9*h.sy;
 const main=h.kind==='porch'?{z:0,core:[0,p,W,D-p],wings:[]}:{z:0,core:[0,E,W,B-E],wings:[[R,0,W-R,E],...(h.kind==='court'?[[0,B,18*h.sx,D-B]]:[])]};
 const upper=upperEnvelope(h);
 return upper?[main,{z:upper.z,core:upper.rect,wings:[]}]:[main];
}
function stairsFor(h,levels){
 if(h.kind==='kinney-split')return [h.door.x-h.width/2,h.inside.start,h.width,h.rear.a-h.inside.start];
 if(levels.length!==2)return null;
 const [x,y,w,d]=levels[0].core,[u,v,a,b]=levels[1].core;
 const left=Math.max(x,u)+.6,right=Math.min(x+w,u+a)-.6,front=Math.max(y,v)+.6,back=Math.min(y+d,v+b)-.6;
 // Two-flight schematic stair, with a shared hole and a landing at both floors.
 if(back-front>=13&&right-left>=10)return [right-6.5,front+2,6.5,11];
 if(right-left>=13&&back-front>=7)return [right-13,front,11,6.5];
 return null;
}
function dimensions(room){
 const [x,y,w,d]=room.rect, inset=room.enclosed?.5:.34;
 return {...room,clear:[Math.max(0,w-inset),Math.max(0,d-inset)],label:[x+w/2,y+d/2]};
}
function partitions(room,all,space){
 if(!room.enclosed)return [];
 const [x,y,w,d]=room.rect,r=x+w,b=y+d;
 // Outward normals let the 3D builder keep the partition inside its wall band.
 const sides=[[[x,y],[r,y],[0,-1],'front'],[[r,y],[r,b],[1,0],'right'],[[r,b],[x,b],[0,1],'back'],[[x,b],[x,y],[-1,0],'left']];
 return sides.flatMap(([a,b,n,side])=>{
  const len=Math.hypot(b[0]-a[0],b[1]-a[1]),u=b.map((p,i)=>(p-a[i])/len);
  const at=s=>a.map((p,i)=>p+s*u[i]);
  const cuts=[0,len];
  for(const [X,Y,W,D] of space){for(const v of u[0]?[X,X+W]:[Y,Y+D]){const s=(v-a[u[0]?0:1])*(u[0]||u[1]);if(s>.001&&s<len-.001)cuts.push(s);}}
  cuts.sort((a,b)=>a-b);
  const spans=[];
  for(let i=1;i<cuts.length;i++){
   const [s,e]=[cuts[i-1],cuts[i]];if(e-s<.001)continue;
   const point=at((s+e)/2).map((p,j)=>p+n[j]*.01);
   if(!space.some(([X,Y,W,D])=>point[0]>X&&point[0]<X+W&&point[1]>Y&&point[1]<Y+D))continue;
   if(all.some(q=>q.enclosed&&q.id<room.id&&point[0]>q.rect[0]&&point[0]<q.rect[0]+q.rect[2]&&point[1]>q.rect[1]&&point[1]<q.rect[1]+q.rect[3]))continue;
   if(spans.at(-1)?.[1]===s)spans.at(-1)[1]=e;else spans.push([s,e]);
  }
  return spans.map(([s,e])=>{
   const door=side===room.access&&e-s>=4?{start:(e-s-3)/2,width:3}:null;
   return {room:room.id,a:at(s),b:at(e),depth:T,door};
  });
 });
}
function fixtures(r,parts){
 const [x,y,w,d]=r.rect;
 if(r.name==='Kitchen'&&w>=6&&d>=5)return [{kind:'counter',rect:[x+.55,y+.55,2,Math.min(d-1.1,10)]}];
 if(/Bath|Powder/.test(r.name)&&w>=5&&d>=5){
  const swings=parts.filter(p=>p.room===r.id&&p.door).map(p=>{const len=Math.hypot(p.b[0]-p.a[0],p.b[1]-p.a[1]),u=p.b.map((v,i)=>(v-p.a[i])/len),a=p.a.map((v,i)=>v+u[i]*p.door.start),b=a.map((v,i)=>v+u[i]*p.door.width),c=[a[0]-u[1]*p.door.width,a[1]+u[0]*p.door.width];return [Math.min(a[0],b[0],c[0]),Math.min(a[1],b[1],c[1]),Math.max(a[0],b[0],c[0])-Math.min(a[0],b[0],c[0]),Math.max(a[1],b[1],c[1])-Math.min(a[1],b[1],c[1])];});
  const placed=[];
  for(const [kind,W,D] of [...(r.name==='Powder'?[]:[['shower',2.5,2.5]]),['vanity',2,1.7],['toilet',1.35,2]]){
   const candidates=[];for(const [a,b] of [[W,D],[D,W]])for(let i=.55;i+a<=w-.55+.001;i+=.25)for(let j=.55;j+b<=d-.55+.001;j+=.25){const rect=[x+i,y+j,a,b];if(![...swings,...placed.map(f=>f.rect)].some(q=>overlap(q,rect)))candidates.push(rect);}
   candidates.sort((a,b)=>{const wall=q=>Math.min(q[0]-x,q[1]-y,x+w-q[0]-q[2],y+d-q[1]-q[3]);return wall(a)-wall(b);});
   if(candidates.length)placed.push({kind,rect:candidates[0]});
  }
  return placed;
 }
 return [];
}
function layoutLevel(h,env,index,stair,counts,edit){
 const {core,wings,z}=env,[x,y,w,d]=core,base=`${index}:`, upper=index>0,rooms=[];
 const add=(id,name,rect,enclosed=false,access='')=>{if(rect[2]>=2&&rect[3]>=2)rooms.push({id:base+id,name,rect,enclosed,access});};
 const rearWing=wings.find(b=>b[1]>=y+d-.001&&b[2]>=9&&b[3]>=9);
 const frontWing=wings.filter(b=>b[1]+b[3]<=y+.001&&b[2]>=9&&b[3]>=9).sort((a,b)=>area(b)-area(a))[0];
 // Keep the entry centered on a public zone. Side rooms face a shared clear spine.
 const wallWidth=clamp(w*.35,8.5,13), leftWidth=clamp(w*.34,8.5,13);
 const hasStair=stair&&overlap(core,stair), stairEnd=hasStair?(stair[1]+stair[3]-y):0;
 const stairLeavesPublic=hasStair?Math.max(0,stair[0]-x):w;
 const kitchenWidth=Math.max(0,Math.min(wallWidth,stairLeavesPublic-6));
 let publicDepth=clamp(d*.32,6,15);
 if(!upper&&frontWing)publicDepth=Math.min(publicDepth,5);
 if(rearWing)publicDepth=Math.min(publicDepth,Math.max(5,d*.55));
 const kitchenDepth=!frontWing&&edit.resize?.id===base+'kitchen'?publicDepth+edit.resize.delta:publicDepth;
 const roomSpecs=[];
 let primary=index===counts.primary, beds=counts.beds[index]??0,baths=counts.baths[index]??0;
 // A wing opens toward the public core. Avoid assigning it as a bedroom when its
 // only edge against the core is too narrow for an opening.
 if(rearWing&&beds>0){add('wing',primary?'Primary':'Bedroom 1',rearWing,true,'front');beds--;primary=false;}
 if(frontWing&&!upper){const [a,b,W,D]=frontWing,depth=D-2+(edit.resize?.id===base+'kitchen'?edit.resize.delta:0);if(depth>=5&&depth<=D)add('kitchen','Kitchen',[a,b,W,depth],true,'back');}
 else if(!upper&&kitchenWidth>=6&&kitchenDepth>=5&&kitchenDepth<=d-3){add('kitchen','Kitchen',[x,y,kitchenWidth,kitchenDepth],true,'right');}
 if(!upper&&!rooms.some(r=>r.name==='Kitchen')&&w>=12&&d>=5){
  const k=Math.min(6,w*.30)+(edit.resize?.id===base+'kitchen'?edit.resize.delta:0);const rect=[x,y,k,Math.min(d,8)];if(k>=5&&k<=w-6&&(!stair||!overlap(rect,stair)))add('kitchen','Kitchen',rect,true,'right');
 }
 for(let i=0;i<beds;i++)roomSpecs.push({id:`bed${i+1}`,name:primary&&i===0?'Primary':`Bedroom ${counts.offset[index]+i+1+(rearWing&&counts.beds[index]>0?1:0)}`,min:9});
 for(let i=0;i<Math.ceil(baths);i++)roomSpecs.push({id:`bath${i+1}`,name:i>=Math.floor(baths)?'Powder':counts.baths.reduce((s,v)=>s+Math.floor(v),0)>1?`Bath ${counts.bathOffset[index]+i+1}`:'Bath',min:i>=Math.floor(baths)?5:7});
 // A compact option still needs a bath before it earns another bedroom.
 if(baths>0){const firstBath=roomSpecs.findIndex(r=>r.id==='bath1');if(firstBath>=0)roomSpecs.unshift(...roomSpecs.splice(firstBath,1));}
 const first=Math.min(d,Math.max(5,publicDepth));
 const cols=[{x:x+w-wallWidth,w:wallWidth,y:y+Math.max(first,stairEnd),side:'left'},{x,w:leftWidth,y:y+Math.max(first,kitchenDepth),side:'right'}];
 for(const spec of roomSpecs){
  const c=cols.find((c,i)=>w-(i===0?wallWidth:wallWidth+leftWidth)>=4.5&&y+d-c.y>=spec.min&&c.w>=(spec.min===9?8.5:5)&&(!stair||!overlap([c.x,c.y,c.w,spec.min],stair)));
  if(!c){
   if(spec.id==='bath1'&&rearWing&&rearWing[3]>=16){
    const bedroom=rooms.find(r=>r.id===base+'wing');
    if(bedroom){const [a,b,W,D]=bedroom.rect;const bw=Math.min(6,W-8.5);if(bw>=5){bedroom.rect=[a+bw,b,W-bw,D];add('bath1','Bath',[a,b,bw,7],true,'front');}}
   }
   continue;
  }
  const next=edit.resize?.id===base+spec.id?spec.min+edit.resize.delta:spec.min;
  if(next<Math.max(5,spec.min-1)||c.y+next>y+d+.001||stair&&overlap([c.x,c.y,c.w,next],stair))continue;
  add(spec.id,spec.name,[c.x,c.y,c.w,next],true,c.side);c.y+=next;
 }
 // Largest remaining clear rectangle, excluding stairs and the passage between paired rooms.
 const blocked=[...rooms.map(r=>r.rect),...(hasStair?[stair]:[])];
 const publicRects=[core,...wings];
 let best=null;
 for(const rect of publicRects){
  const [a,b,W,D]=rect,X=[a,a+W],Y=[b,b+D];
  for(const [i,j,A,B] of blocked){X.push(clamp(i,a,a+W),clamp(i+A,a,a+W));Y.push(clamp(j,b,b+D),clamp(j+B,b,b+D));}
  const xs=[...new Set(X)].sort((a,b)=>a-b),ys=[...new Set(Y)].sort((a,b)=>a-b);
  for(let i=0;i<xs.length;i++)for(let j=i+1;j<xs.length;j++)for(let k=0;k<ys.length;k++)for(let n=k+1;n<ys.length;n++){
   const r=[xs[i],ys[k],xs[j]-xs[i],ys[n]-ys[k]];
   if(r[2]>=4.5&&r[3]>=4&&!blocked.some(b=>overlap(b,r))&&(!best||area(r)>area(best)))best=r;
  }
 }
 if(best)add('living',upper?'Family room':'Living',best);
 if(edit.split){
  const old=rooms.find(r=>r.id===edit.split);if(old&&!old.enclosed){
   const [a,b,W,D]=old.rect;
   // Carve a rear or side portion while preserving a four-foot open connection
   // and keeping the entrance and all previously drawn room doors outside it.
   const candidates=[{rect:[a+W-9,b,9,D],access:'left',rest:[a,b,W-9,D]}, {rect:[a,b+D-9,W,9],access:'front',rest:[a,b,W,D-9]}];
   const split=candidates.find(s=>Math.min(s.rect[2],s.rect[3])>=8.5&&Math.min(s.rest[2],s.rest[3])>=5&&
    (s.rect[0]+s.rect[2]>=x+w-.001||s.rect[1]+s.rect[3]>=y+d-.001)&&s.rect[1]>=y+4&&
    !rooms.some(r=>r.enclosed&&(overlap([s.rect[0]-.52,s.rect[1]-.52,s.rect[2]+1.04,s.rect[3]+1.04],r.rect))));
   if(split){old.rect=split.rest;add('added-bedroom',edit.bedName,split.rect,true,split.access);}
  }
 }
 for(const r of rooms)if(edit.names?.[r.id])r.name=edit.names[r.id];
 const footprint=[core,...wings].filter(r=>r[2]>.001&&r[3]>.001);
 const partitionsOut=rooms.flatMap(r=>partitions(r,rooms,footprint));
 return {id:index,z,footprint,gross:footprint.reduce((s,r)=>s+area(r),0),stairs:stair,rooms:rooms.map(r=>({...dimensions(r),fixtures:fixtures(r,partitionsOut)})),partitions:partitionsOut};
}
const isBed=r=>/^(?:Primary|Bedroom)/.test(r.name);
const isBath=r=>/^(?:Bath|Powder)/.test(r.name);
export function proposalPlan(h,program){
 const env=envelope(h),stair=stairsFor(h,env),gross=env.reduce((s,l)=>s+area(l.core)+l.wings.reduce((s,r)=>s+area(r),0),0);
 const requested=program??DEFAULT_PROGRAM,p=roomAllowance(requested,gross), upper=env.length>1;
 const counts={beds:upper?[env[0].core[3]>=28&&p.beds>2?1:0,0]:[p.beds],baths:upper?[p.baths>=2?1:Math.min(p.baths,.5),0]:[p.baths],primary:upper?1:0,offset:[0],bathOffset:[0]};
 if(upper){counts.beds[1]=p.beds-counts.beds[0];counts.baths[1]=p.baths-counts.baths[0];counts.offset[1]=counts.beds[0];counts.bathOffset[1]=Math.ceil(counts.baths[0]);}
 const levels=env.map((l,i)=>layoutLevel(h,l,i,stair,counts,h.planEdits?.[i]??{}));
 const rooms=levels.flatMap(l=>l.rooms);
 const beds=rooms.filter(isBed).length,baths=rooms.filter(isBath).reduce((s,r)=>s+(r.name==='Powder'?.5:1),0);
 const garage=h.garage?{rect:[h.w*h.sx+1,0,12,22],z:h.garageBase-h.base,gross:264}:null;
 return {levels,garage,gross,beds,baths,partial:beds<requested.beds||baths<requested.baths,stairMissing:upper&&!stair};
}

export function editProposalPlan(h,text,target,program){
 const plan=h.plan??proposalPlan(h,program),level=plan.levels.find(l=>l.rooms.some(r=>r.id===target.id));
 const room=level?.rooms.find(r=>r.id===target.id);
 const no=error=>({error});
 if(!room)return no('Tap a room on this floor first.');
 const say=String(text).trim().toLowerCase().replace(/[.!?]+$/,'').replace(/^(?:please\s+)/,'');
 const old=h.planEdits?.[level.id]??{},edit={...old};
 let label;
 const resize=say.match(/^(?:(?:make|enlarge|shrink) (?:this(?: room)?|it|(?:the )?[^\d]+?)(?: (\d+(?:\.\d+)?) (?:feet|ft|foot))? (bigger|larger|smaller|deeper)|(?:enlarge|shrink) (?:this(?: room)?|it))$/);
 const expected=room.name.toLowerCase();
 if(resize){
  const mention=say.match(/^make (?:the )?(.+?)(?: \d| (?:bigger|larger|smaller|deeper)$)/)?.[1];
  if(mention&&!['this','this room','it',expected].includes(mention))return no(`You selected ${room.name}. Tap the room you named to change it.`);
  if(!room.enclosed||old.split||old.names||room.id.endsWith(':wing')||old.resize&&old.resize.id!==room.id)return no('That room has no movable partition in this layout. Try a different enclosed room.');
  const n=Number(resize[1]??1.5);if(n<=0||n>6)return no('Use a room change between 0 and 6 feet.');
  edit.resize={id:room.id,delta:(old.resize?.delta??0)+(/smaller|^shrink/.test(say)?-n:n)};
  label=`Resize ${room.name}`;
 }else if(/^(?:add|put|make) (?:a |another )?(?:new )?bedroom (?:here|in this room)$/.test(say)){
  if(old.split||old.names||room.enclosed||!/(?:Living|Family room)/.test(room.name))return no('Tap a large living or family room with space for a separate bedroom.');
  edit.split=room.id;edit.bedName=`Bedroom ${plan.beds+1}`;label='Add a bedroom';
 }else if(/^swap (?:these two(?: rooms)?|(?:this|it)(?: room)? with .+)$/.test(say)){
  const named=say.match(/ with (?:the )?(.+)$/)?.[1];
  const other=level.rooms.find(r=>r.id!==room.id&&(named?r.name.toLowerCase()===named:r.id===target.other));
  if(!other)return no('Tap two rooms on the same floor, or say which room to swap with.');
  if(![room,other].every(isBed))return no('This layout can swap two bedrooms. Kitchens and baths need a checked plumbing layout.');
  edit.names={...old.names,[room.id]:other.name,[other.id]:room.name};label=`Swap ${room.name} and ${other.name}`;
 }else return no('Try “make this bigger”, “add a bedroom here” in a living room, or “swap these two” after tapping two bedrooms. Your plan hasn’t changed.');
 const house={...h,planEdits:{...h.planEdits,[level.id]:edit}};
 house.plan=proposalPlan(house,program);
 const next=house.plan.levels[level.id],changed=next.rooms.find(r=>r.id===room.id);
 if(!changed||next.rooms.length<level.rooms.length||next.rooms.some(r=>r.enclosed&&!next.partitions.some(w=>w.room===r.id&&w.door))||
  (resize&&(area(changed.rect)-area(room.rect))*Math.sign(edit.resize.delta-(old.resize?.delta??0))<=.001)||(edit.split!==old.split&&house.plan.beds<=plan.beds))return no('That room change does not fit without losing a room or its doorway. Try a smaller change.');
 house.rooms={beds:house.plan.beds,baths:house.plan.baths,partial:house.plan.partial};
 return {house,label,op:{type:'edit_room',id:room.id},detail:resize?`${Math.round(area(room.rect))} → ${Math.round(area(changed.rect))} sq ft gross.`:''};
}
