// Room centers and intervening door openings provide the camera route. A small
// clearance grid lets the route bend around modeled walls and furnishings.
export function planTour(rooms, floors, blocked) {
  const chapters=[];
  for(const [level,{outline,y}] of floors.entries()) {
    const minX=Math.min(...outline.map(p=>p[0])),minZ=Math.min(...outline.map(p=>p[1]));
    const cols=Math.ceil(Math.max(...outline.map(p=>p[0]))-minX), rows=Math.ceil(Math.max(...outline.map(p=>p[1]))-minZ);
    if(cols*rows>80000)continue;
    const inside=(poly,x,z)=>poly.reduce((inRoom,[a,b],i)=>{const [c,d]=poly.at(i-1);return inRoom!==((b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a);},false);
    const cells=new Map();
    for(let j=0;j<rows;j++)for(let i=0;i<cols;i++) {
      const x=minX+i+.5,z=minZ+j+.5;
      if(inside(outline,x,z)&&!blocked(level,x,y+5,z))cells.set(j*cols+i,[x,y+5,z]);
    }
    const route=(from,to)=>{
      const q=[from], parent=new Map([[from,null]]);
      for(let i=0;i<q.length;i++){
        const u=q[i];
        if(u===to){const answer=[];for(let n=to;n!==null;n=parent.get(n))answer.push(cells.get(n));return answer.reverse();}
        for(const v of [u-cols,u+cols,...(u%cols>0?[u-1]:[]),...(u%cols<cols-1?[u+1]:[])]) if(cells.has(v)&&!parent.has(v)){parent.set(v,u);q.push(v);}
      }
      return null;
    };
    const targets=rooms.filter(r=>r.level===level&&!/closet|carport|stair|powder/i.test(r.name)).flatMap(r=>{
      const center=r.poly.reduce(([x,z],p)=>[x+p[0]/r.poly.length,z+p[1]/r.poly.length],[0,0]);
      const pool=[...cells].filter(([,p])=>inside(r.poly,p[0],p[2]));
      const d=([,p])=>Math.hypot(p[0]-center[0],p[2]-center[1]);
      if(pool.length<4)return [];
      pool.sort((a,b)=>d(a)-d(b));
      return [{key:pool[0][0],name:r.name,pool}];
    });
    while(targets.length){
      const current=targets.shift();let key=current.key;
      let path=[cells.get(key)], names=[current.name];
      while(targets.length) {
        const linked=targets.map((t,i)=>({i,path:route(key,t.key)})).filter(r=>r.path?.length>1).sort((a,b)=>a.path.length-b.path.length)[0];
        if(!linked)break;
        const [t]=targets.splice(linked.i,1);path.push(...linked.path.slice(1));names.push(t.name);key=t.key;
      }
      if(path.length===1) {
        const alternate=current.pool.find(([,p])=>Math.hypot(p[0]-path[0][0],p[2]-path[0][2])>2);
        if(alternate)path=route(key,alternate[0])??path;
      }
      if(path.length>1)chapters.push({level,names,path});
    }
  }
  return chapters;
}

export function tourCamera(path, progress) {
  // Grid edges are all one foot. Do not spline the positions through walls.
  const end=path.length-1, station=Math.min(end-.001,progress*end), i=Math.floor(station);
  const eye=path[i].map((v,k)=>v+(path[i+1][k]-v)*(station-i));
  const ahead=path[Math.min(end,i+2)], behind=path[Math.max(0,i-1)];
  let dx=ahead[0]-eye[0],dz=ahead[2]-eye[2];
  if(Math.hypot(dx,dz)<.1){dx=eye[0]-behind[0];dz=eye[2]-behind[2];}
  return [eye,[eye[0]+dx,eye[1]-.2,eye[2]+dz]];
}
