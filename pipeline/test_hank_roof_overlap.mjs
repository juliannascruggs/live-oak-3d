import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

// The browser resolves bare 'three' through its import map. Bind the same
// module for Node without requiring an app-local node_modules directory.
const four = new URL('../build/node_modules/three/build/three.module.js', import.meta.url);
const js = readFileSync(new URL('../app/qa/overlap_check.js', import.meta.url),'utf8')
  .replace("from 'three'",`from ${JSON.stringify(four.href)}`);
const {check} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const house = JSON.parse(readFileSync(new URL('../app/data/scenes/4513-hank-ave/house.json',import.meta.url),'utf8'));
import {assignSharedSurfaces} from '../app/data/shared-surface.js';
const filter = o=>['roof','roof-wall','story-band'].includes(o.userData.kind);

test('both balcony posts have continuous modeled contact down to LiDAR grade',async()=>{
  const site=JSON.parse(readFileSync(new URL('../app/data/scenes/4513-hank-ave/site.json',import.meta.url),'utf8'));
  const root=buildHouse(T,{house,site},{site:false});
  const bases=root.getObjectsByProperty('name','Balcony post base');
  assert.equal(bases.length,2);
  const posts=root.getObjectsByProperty('name','Balcony post');
  assert.equal(posts.length,2);
  const {terrainHeight}=await import('../app/site-terrain.js');
  for(const post of posts){
    post.geometry.computeBoundingBox();const p=post.geometry.boundingBox;
    const matching=bases.find(b=>Math.abs(b.position.x-(p.min.x+p.max.x)/2)<.001);
    assert.ok(matching);
    const {width,height,depth}=matching.geometry.parameters;
    assert.ok(Math.abs(matching.position.z+depth/2-p.min.z)<.001);
    for(const u of [-width/2,width/2])for(const v of [-height/2,height/2])
      assert.ok(matching.position.z-depth/2<=terrainHeight(site.terrain,matching.position.x+u,matching.position.y+v));
  }
});

test('partial surface join retains both uncovered regions and interpolated UVs',()=>{
  const root=new T.Group();
  const opaque=new T.Mesh(new T.PlaneGeometry(4,2),new T.MeshBasicMaterial());
  const glass=new T.Mesh(new T.PlaneGeometry(4,2),new T.MeshBasicMaterial({transparent:true}));
  const behind=new T.Mesh(new T.PlaneGeometry(4,2),new T.MeshBasicMaterial());
  opaque.position.x=-1;glass.position.x=1;behind.rotation.y=Math.PI;
  root.add(opaque,glass,behind);
  assert.equal(check(root).conflicts,1);
  assignSharedSurfaces(T,[opaque,behind,glass]);
  assert.equal(check(root).conflicts,0);
  const hits=x=>new T.Raycaster(new T.Vector3(x,.1,2),new T.Vector3(0,0,-1)).intersectObjects(root.children);
  assert.deepEqual(hits(-2).map(h=>h.object),[opaque]);
  assert.deepEqual(hits(.3).map(h=>h.object),[opaque]);
  const [hit]=hits(2);
  assert.equal(hit.object,glass); assert.ok(Math.abs(hit.uv.x-.75)<1e-6);
  assert.equal(new T.Raycaster(new T.Vector3(0,0,-2),new T.Vector3(0,0,1)).intersectObjects([behind])[0].object,behind);
});
const wide = o=>filter(o)||['wall','floor'].includes(o.userData.kind);

test('Hank reviewed apertures transmit a ray through the facade thickness',()=>{
  const root=buildHouse(T,{house}); root.updateMatrixWorld(true);
  const verified=[];
  for(const floor of house.floors){
    const panels=root.getObjectByName(`floor${floor.level}`).children.filter(o=>['glass','wall'].includes(o.userData.kind));
    for(const o of floor.openings.filter(o=>o.src.includes('outer jamb'))){
      const w=floor.walls.find(w=>w.id===o.wall), u=new T.Vector2(...w.b).sub(new T.Vector2(...w.a)).normalize();
      const outward=new T.Vector3(u.y,0,u.x), margin=w.t/2+.025;
      for(const s of [.2,.5,.8])for(const side of [-1,1]){
        const d=o.at+o.width*s;
        const center=new T.Vector3(w.a[0]+u.x*d,floor.z+(o.sill+o.head)/2,-w.a[1]-u.y*d);
        const hits=new T.Raycaster(center.addScaledVector(outward,side*margin),outward.clone().multiplyScalar(-side),0,2*margin).intersectObjects(panels);
        assert.ok(hits.some(h=>h.object.userData.openingId===o.id),`${o.id}: missing glazing`);
        assert.ok(hits.every(h=>h.object.userData.kind!=='wall'),`${o.id}: facade wall blocks cut`);
      }
      verified.push(o.id);
    }
  }
  assert.equal(verified.length,7);
});

test('Hank awnings, canopies and master shed attach along their high edges',()=>{
  const root=buildHouse(T,{house}); root.updateMatrixWorld(true);
  const roof=root.getObjectByName('roof');
  const walls=root.children.filter(g=>g.name.startsWith('floor')).flatMap(g=>g.children)
    .filter(o=>['wall','story-band'].includes(o.userData.kind)).concat(roof.children.filter(o=>o.userData.kind==='roof-wall'));
  const joined=(f,lift)=>{
    const [a,b,c,d]=f.vertices.map(p=>roof.localToWorld(new T.Vector3(...p))).sort((p,q)=>q.y-p.y);
    const inward=a.clone().lerp(b,.5).sub(c.clone().lerp(d,.5)).setY(0).normalize();
    return Array.from({length:19},(_,i)=>a.clone().lerp(b,(i+1)/20)).every(p=>{
      p.addScaledVector(inward,-.06); p.y+=lift-f.thickness/2;
      return new T.Raycaster(p,inward,0,.22).intersectObjects(walls).length>0;
    });
  };
  for(const name of ['Front upper awning','Rear upper awning','Master lower shed',
                     'Front lower canopy','Rear lower canopy 1','Rear lower canopy 2']){
    const f=house.roof_facets.find(f=>f.name===name);
    assert.ok(f&&joined(f,0),`${name}: open roof/wall joint`);
    assert.ok(!joined(f,25),`${name}: detached assembly not detected`);
  }
});

test('Hank dormer apertures are clear of parsed wall fragments',()=>{
  function visiblePanes(data) {
    const root=buildHouse(T,{house:data});
    root.updateMatrixWorld(true);
    const meshes=[];root.traverse(o=>{if(o.isMesh)meshes.push(o)});
    return meshes.filter(o=>o.name.startsWith('Dormer window')).map(pane=>{
      const p=pane.geometry.attributes.position;
      const [a,b,c]=[0,1,2].map(i=>new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(pane.matrixWorld));
      const along=b.clone().sub(a),up=c.clone().sub(b);
      const normal=along.clone().cross(up).normalize();
      if(normal.dot(a.clone().sub(new T.Vector3(2,a.y,-14)))<0)normal.negate();
      let count=0;
      for(const u of [.25,.5,.75])for(const v of [.25,.75]){
        const start=a.clone().addScaledVector(along,u).addScaledVector(up,v).addScaledVector(normal,2);
        const ray=new T.Raycaster(start,normal.clone().negate(),0,2.01);
        if(ray.intersectObjects(meshes,false)[0]?.object===pane)count++;
      }
      return count;
    });
  }
  assert.deepEqual(visiblePanes(house),[6,6,6]);
  const broken=structuredClone(house);
  broken.floors[1].openings=broken.floors[1].openings.filter(o=>!o.id.startsWith('assembled-glazing-'));
  assert.deepEqual(visiblePanes(broken),[0,0,0]);
});

test('Hank walls, slabs, rim and roof assembly have no competing surfaces',()=>{
  const root=buildHouse(T,{house});
  assert.equal(check(root,{planeIn:.1,filter:wide}).conflicts,0);
  const floor=root.getObjectByName('floor1');
  floor.add(floor.children.find(m=>m.userData.kind==='wall'&&m.geometry.attributes.position.count>3).clone());
  assert.ok(check(root,{planeIn:.1,filter:wide}).conflicts>0);
});

test('Banister permit scene passes the same whole-shell overlap check',()=>{
  const banister=JSON.parse(readFileSync(new URL('../app/data/scenes/4700-banister-ln/house.json',import.meta.url),'utf8'));
  assert.equal(check(buildHouse(T,{house:banister}),{planeIn:.1,filter:wide}).conflicts,0);
});

test('Hank roof skin, returns and story band have no same-facing coplanar overlap',()=>{
  assert.equal(check(buildHouse(T,{house}),{planeIn:.1,filter}).conflicts,0);
  const model=buildHouse(T,{house});
  const roof=model.getObjectByName('roof');
  roof.add(roof.getObjectByName('Side eave return').clone());
  assert.ok(check(model,{planeIn:.1,filter}).conflicts>0);
});
