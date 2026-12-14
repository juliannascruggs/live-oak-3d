import {Group, Mesh, MeshStandardMaterial} from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

import {finishFixtures} from './render-fixtures.js';

const inch=1/12, base=3.5*inch;
const radius=.25*inch;

// All distances are in the source scene's feet. No floor plan dimensions or
// editable geometry are changed; these pieces exist only in the render copy.
export function addRenderDetail(model, releases) {
  const trim=new MeshStandardMaterial({name:'Painted joinery',color:'#eeeae3',roughness:.62});
  releases.push(trim);
  const walls=[], pieces=[];
  model.traverse(n=>{
    if(n.userData.renderWall)walls.push([n,n.userData.renderWall,n.children]);
    if(n.userData.renderWalls){
      const byWall=new Map();
      for(const m of n.children){
        const id=m.userData.renderWallId;
        if(id==null)continue;
        if(!byWall.has(id))byWall.set(id,[]);
        byWall.get(id).push(m);
      }
      for(const wall of n.userData.renderWalls){
        const parts=byWall.get(wall.id);
        if(!parts)continue;
        // The generic plan builder uses Z-up coordinates; all trim recipes
        // share a wall frame with Y as up and X as the length of the run.
        const frame=new Group();frame.name='Interior finish trim';
        frame.position.fromArray(wall.origin);
        frame.rotation.set(Math.PI/2,0,wall.angle,'ZYX');
        walls.push([frame,wall,parts]);n.add(frame);
      }
    }
    if(n.isMesh && !n.userData.withdrawn)pieces.push(n);
  });
  const joinery=(parent,kind,x,y,z,w,h,d,material=trim,src='Owner-requested render trim; positioned from plan wall')=>{
    if(Math.min(w,h,d)<=.002)return;
    const geometry=new RoundedBoxGeometry(w,h,d,1,Math.min(radius,d/4,h/4,w/4));
    releases.push(geometry);
    const m=new Mesh(geometry,material);m.name=kind;m.position.set(x,y,z);
    m.userData={renderTrim:kind,src};m.castShadow=kind==='stair nosing';m.receiveShadow=true;parent.add(m);
  };
  for(const [wall,{len,faces,ends},parts] of walls){
    // The export prunes deleted pieces before this pass. View-only visibility
    // (e.g. Ground floor mode) must not affect a full-house render package.
    const children=parts.filter(n=>!n.userData.withdrawn);
    const spans=children.map(n=>n.userData.renderWallBase).filter(Boolean)
      .filter(row=>row[2]>=base).sort((a,b)=>a[0]-b[0]);
    const runs=[];
    for(const [a,b] of spans){
      const last=runs.at(-1);
      if(last&&a<=last[1]+1e-6)last[1]=Math.max(last[1],b);else runs.push([a,b]);
    }
    for(const face of faces){
      const z=face-Math.sign(face)*.046*inch, embed=.125*inch;
      for(const [s,e] of runs){
        // Relieve end grain at returns and never bridge a threshold.
        const a=(s<.001?ends[0]:s)+.55*inch;
        const b=(e>len-.001?ends[1]:e)-.55*inch;
        // Bury the rounded underside below the floor rather than leaving
        // exposed bevel texels at a grazing angle exactly at the floor plane.
        joinery(wall,'baseboard',(a+b)/2,(base-embed)/2,z,b-a,base+embed,.17*inch);
      }
    }
  }
  finishFixtures(pieces,releases);
  for(const n of pieces){
    const u=n.userData;
    if(u.renderLining){
      const {halfWidth,halfDepth,frontShift,ends}=u.renderLining;
      if(frontShift.some(Boolean)){
        const g=n.geometry.clone(), p=g.attributes.position;
        for(let i=0;i<p.count;i++){
          if(Math.abs(p.getZ(i)+halfDepth)>1e-5)continue;
          for(const [end,x] of [[0,-halfWidth+ends[0]],[1,halfWidth+ends[1]]]){
            if(Math.abs(p.getX(i)-x)<1e-5){p.setX(i,x+frontShift[end]);break;}
          }
        }
        p.needsUpdate=true;g.computeVertexNormals();g.computeBoundingBox();g.computeBoundingSphere();
        releases.push(g);n.geometry=g;
      }
    }
    const p=n.geometry.parameters;
    if(n.geometry.type!=='BoxGeometry'||!p||Array.isArray(n.material)||n.geometry.attributes.position.count!==24)continue;
    if(u.renderNosingSide){
      joinery(n,'stair nosing',0,p.height/2-.27*inch,u.renderNosingSide*p.depth/2,
        p.width,.54*inch,.75*inch,n.material,u.src);
    }
    if(!(u.cabinet||u.stairTread||u.doorLeaf||u.surface==='counters'))continue;
    // RoundedBoxGeometry keeps the exact box envelope. Preserve existing UV
    // meters/face (including product textures), not the bevel's unit square.
    const g=new RoundedBoxGeometry(p.width,p.height,p.depth,1,radius);
    const old=n.geometry.attributes.uv, uv=g.attributes.uv;
    if(old)for(const {start,count,materialIndex:f} of g.groups){
      for(let i=start;i<start+count;i++){
        const a=4*f;
        uv.setXY(i,old.getX(a+2)+(old.getX(a+3)-old.getX(a+2))*uv.getX(i),
          old.getY(a+2)+(old.getY(a)-old.getY(a+2))*uv.getY(i));
      }
    }
    releases.push(g);n.geometry=g;n.userData.renderBevelIn=.25;
  }
}
