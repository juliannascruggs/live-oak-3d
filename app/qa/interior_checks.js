import * as T from 'three';
import {createHouse,plan,FF2} from '../model.js';

export function check(){
 const scene=new T.Group(), {levels}=createHouse(scene);
 scene.updateMatrixWorld(true);
 const collisions=[], sourceErrors=[];
 let leaves=0;
 for(const [i,level] of levels.entries()){
  const walls=[],doors=[];
  level.traverse(o=>{
   if(o.userData.wallSolid) walls.push([o.name,new T.Box3().setFromObject(o)]);
   if(o.userData.doorLeaf) doors.push(o);
  });
  leaves+=doors.length;
  const expected=plan.floors[i].doors.map(o=>o.sourceLabel ?? 'fpg:'+o.source.join('/')).sort();
  if(JSON.stringify(expected)!==JSON.stringify(doors.map(o=>o.userData.src).sort())) sourceErrors.push(i);
  for(const door of doors){
   const box=new T.Box3().setFromObject(door).expandByScalar(-.0001);
   for(const [name,wall] of walls) if(box.intersectsBox(wall)) collisions.push([door.name,name]);
  }
 }
 const slab=levels[1].getObjectByName('Floor slab');
 const ray=new T.Raycaster(), direction=new T.Vector3(0,-1,0);
 const ground=plan.stair.ground;
 const [[x,z],[X]]=ground[0].ends, Z=ground.at(-1).ends[0][1];
 let open=0,total=0;
 for(let i=0;i<100;i++)for(let j=0;j<200;j++){
  ray.set(new T.Vector3(x+(X-x)*(i+.5)/100,FF2+1,z+(Z-z)*(j+.5)/200),direction);
  if(!ray.intersectObject(slab).length)open++;
  total++;
 }
 const treads=[];let landing;
 levels[0].traverse(o=>{if(o.userData.stairTread)treads.push(o);if(o.userData.stairLanding)landing=o;});
 const expectedTreads=[...['lower','upper'].flatMap(k=>plan.stair[k].slice(0,-1).map((r,i)=>`fpg:${r.source}/${plan.stair[k][i+1].source}`))];
 const ordered=treads.every((o,i)=>!i||o.position.y>treads[i-1].position.y);
 // Sample at the middle of each tread, above the nosing, not at its
 // sides: the two source sheets disagree slightly about flight width.
 const stairBlockers=[];
 for(const [i,step] of [...treads,landing].filter(Boolean).entries()){
  const b=new T.Box3().setFromObject(step), p=b.getCenter(new T.Vector3());
  const space=new T.Box3(new T.Vector3(p.x-.65,b.max.y+.02,p.z-.1),new T.Vector3(p.x+.65,b.max.y+6.5,p.z+.1));
  levels[0].traverse(o=>{
   if(o.userData.wallSolid&&space.intersectsBox(new T.Box3().setFromObject(o)))stairBlockers.push([i,o.name]);
  });
 }
 return {
  stairClearance:{pass:!!landing&&!stairBlockers.length,stairBlockers},
  R19:{pass:leaves>0&&!collisions.length&&!sourceErrors.length,leaves,collisions,sourceErrors},
  R20:{pass:!!slab&&open/total>=.95&&ordered&&!!landing&&JSON.stringify(treads.map(o=>o.userData.src))===JSON.stringify(expectedTreads),coverage:open/total,treads:treads.length,ordered}
 };
}
