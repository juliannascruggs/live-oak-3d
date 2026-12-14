// QA only: explore the real walker, from its current feet, without changing the camera.
// A room is visited only by getting feet inside its polygon at that story's datum.
export function walkRoute(walk, rooms) {
 const start=walk(), spacing=.45, queue=[start], seen=new Set(), found=new Map();
 const parents=[-1];
 if(!rooms.length)throw Error('No plan rooms to verify');
 if(Math.abs(start[1]-rooms[0].y)>.02)throw Error('Walk did not start on the ground floor');
 const key=([x,y,z])=>[Math.round(x/spacing),Math.round(y*6),Math.round(z/spacing)].join(',');
 const inside=([x,,z],poly)=>poly.reduce((yes,[a,b],i)=>{const [c,d]=poly[(i+1)%poly.length];return (b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a?!yes:yes;},false);
 seen.add(key(start));
 const directions=[[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
 for(let i=0;i<queue.length&&found.size<rooms.length;i++){
  const p=queue[i];
  rooms.forEach((r,j)=>{
   // A stair label can cover the void beyond the top riser. Count actual
   // tread contact in its vertical band, never a camera floating in the void.
   const heightOK=/^stairs?$/i.test(r.name)?p[1]>=r.yMin-.18&&p[1]<=r.yMax+.18:Math.abs(p[1]-r.y)<.18;
   if(!found.has(j)&&heightOK&&inside(p,r.poly))found.set(j,i);
  });
  for(const d of directions){
   const dest=[p[0]+d[0]*spacing,p[1],p[2]+d[1]*spacing];
   const q=walk(p,[dest[0]-p[0],dest[2]-p[2]]), k=key(q);
   if(!seen.has(k)){seen.add(k);queue.push(q);parents.push(i);}
  }
 }
 const result=rooms.map(({id,name,level},i)=>{
  const index=found.get(i);
  if(index===undefined)return {id,name,level,feet:null};
  const path=[];
  for(let step=index;step!==-1;step=parents[step])path.push(queue[step]);
  return {id,name,level,feet:queue[index],path:path.reverse()};
 });
 return {visitedCells:seen.size, reached:found.size, total:rooms.length, rooms:result};
}
