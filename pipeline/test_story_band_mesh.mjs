import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';

const src = 'permit floor and elevation';
const outline = [[0,0],[20,0],[20,16],[0,16]];
const wall = (a,b,i) => ({a,b,id:`w${i}`,t:.5,exterior:true,src});
const walls = outline.map((a,i) => wall(a,outline[(i+1)%4],i));
const cut = [[8,6],[12,6],[12,10],[8,10]];
const source = {floors:[
  {level:0,z:0,ceiling:10,outline,walls,outline_src:src},
  {level:1,z:11.5,ceiling:9,outline,walls,outline_src:src,registration_src:src,datum_src:src,stair_openings:[{poly:cut,src}],
   rooms:[{poly:[[.5,.5],[19.5,.5],[19.5,15.5],[.5,15.5]], holes:[cut],src}]}],
  story_bands:[{level:1,bottom:10,top:11.5,src,sections:[{poly:outline,holes:[cut]}]}]};

function gaps(root){
  root.updateMatrixWorld(true);
  const band=root.getObjectByName('floor1');
  const missing=[];
  for(let i=0;i<8;i++){
    const a=i*Math.PI/4, dx=Math.cos(a), dz=Math.sin(a);
    const t=Math.min(10/Math.abs(dx),8/Math.abs(dz));
    for(const h of [10.02,10.75,11.48]){
      const ray=new T.Raycaster(new T.Vector3(10+dx*(t+1),h,-8+dz*(t+1)),new T.Vector3(-dx,0,-dz),0,1.08);
      if(!ray.intersectObject(band,true).length)missing.push([i,h]);
    }
  }
  return missing;
}

test('the registered story band blocks exterior rays at the plate and at upper FFE',()=>{
  const root=buildHouse(T,{house:source});
  assert.deepEqual(gaps(root),[]);
  assert.equal(new T.Raycaster(new T.Vector3(10,11.6,-8),new T.Vector3(0,-1,0),0,1.65)
    .intersectObject(root.getObjectByName('floor1'),true).length,0,'stair cut stays open');
});

test('a misassigned opening cannot generate fragments past the end of a permit wall',()=>{
  const house=structuredClone(source);
  house.floors[1].openings=[{id:'orphan',wall:'w0',at:19.5,width:4,sill:2,head:7,kind:'window',src}];
  const group=buildHouse(T,{house}).getObjectByName('floor1');
  for(const obj of group.children.filter(o=>o.userData.wall==='w0'||o.userData.kind==='glass')){
    const bounds=new T.Box3().setFromObject(obj);
    assert.ok(bounds.max.x<=20.001,`${obj.userData.kind} extends to ${bounds.max.x}`);
  }
  assert.deepEqual(group.userData.unresolvedOpenings,['orphan']);
});

test('Banister snapshot seals the permit-derived perimeter at both datums', (t)=>{
  const file = new URL('../app/data/scenes/4700-banister-ln/house.json',import.meta.url);
  const house=JSON.parse(readFileSync(file,'utf8'));
  const band=house.story_bands[0];
  assert.ok(Math.abs(band.top-band.bottom-1.5)<.001);
  const root=buildHouse(T,{house});root.updateMatrixWorld(true);
  const meshes=root.getObjectByName('floor1').children.filter(o=>o.userData.kind==='story-band');
  let shots=0;
  for(const {poly} of band.sections){
    const winding=Math.sign(poly.reduce((s,[x,y],i)=>{const [u,v]=poly[(i+1)%poly.length];return s+x*v-u*y;},0));
    poly.forEach(([x,y],i)=>{
      const [u,v]=poly[(i+1)%poly.length],L=Math.hypot(u-x,v-y);
      const dx=(v-y)/L*winding,dz=(u-x)/L*winding;
      for(let k=0,n=Math.ceil(L);k<n;k++)for(const h of [band.bottom+.02,(band.top+band.bottom)/2,band.top-.02]){
        const f=(k+.5)/n, a=x+(u-x)*f,b=y+(v-y)*f;
        const ray=new T.Raycaster(new T.Vector3(a+dx*.04,h,-b+dz*.04),new T.Vector3(-dx,0,-dz),0,.08);
        assert.ok(ray.intersectObjects(meshes).length,`leak at perimeter edge ${i}, sample ${k}, y=${h}`);
        shots++;
      }
    });
  }
  assert.ok(shots>300);
  t.diagnostic(`${shots} perimeter rays`);
});

test('Banister renders every scheduled window at its permitted wall span and height',()=>{
  const file=new URL('../app/data/scenes/4700-banister-ln/house.json',import.meta.url);
  const house=JSON.parse(readFileSync(file,'utf8'));
  const root=buildHouse(T,{house});root.updateMatrixWorld(true);
  for(const fl of house.floors){
    const group=root.getObjectByName('floor'+fl.level);
    const windows=fl.openings.filter(o=>o.kind==='window');
    assert.equal(windows.length,fl.level?15:10);
    for(const o of windows){
      const sash=group.children.find(m=>m.userData.openingId===o.id);
      assert.ok(sash,`Missing sash ${o.id}`);
      const w=fl.walls.find(w=>w.id===o.wall),len=Math.hypot(w.b[0]-w.a[0],w.b[1]-w.a[1]);
      const ux=(w.b[0]-w.a[0])/len,uy=(w.b[1]-w.a[1])/len, u=o.at+o.width/2;
      const center=new T.Vector3(w.a[0]+ux*u,fl.z+(o.sill+o.head)/2,-w.a[1]-uy*u);
      assert.ok(sash.getWorldPosition(new T.Vector3()).distanceTo(center)<.001);
      // The permit measures the full assembly, not the glass inset.
      const frames=group.children.filter(m=>m.userData.kind==='opening-frame' && m.userData.frameOpeningId===o.id);
      assert.equal(frames.length,w.exterior?4:0,`${o.id}: frame ownership`);
      const span=parts=>{
        const u=[], y=[];
        for(const m of parts){
          const vertices=m.geometry.getAttribute('position');
          for(let i=0;i<vertices.count;i++){
            const p=m.localToWorld(new T.Vector3().fromBufferAttribute(vertices,i));
            u.push((p.x-w.a[0])*ux-(p.z+w.a[1])*uy); y.push(p.y);
          }
        }
        return [Math.min(...u),Math.max(...u),Math.min(...y),Math.max(...y)];
      };
      const actual=span([sash,...frames]), expected=[o.at,o.at+o.width,fl.z+o.sill,fl.z+(fl.level?8:9)];
      const matches=a=>a.every((v,i)=>Math.abs(v-expected[i])<.001);
      assert.ok(matches(actual),`${o.id}: ${actual} != ${expected}`);
      if(w.exterior) assert.ok(!matches(span([sash])),`${o.id}: the inset alone cannot pass`);
    }
  }
});

test('saved Hank scene renders three shed dormers and three lower canopies',()=>{
  const file = new URL('../app/data/scenes/4513-hank-ave/house.json',import.meta.url);
  const house=JSON.parse(readFileSync(file,'utf8'));
  const root=buildHouse(T,{house});root.updateMatrixWorld(true);
  const skins=root.getObjectByName('roof').children.filter(o=>o.userData.kind==='roof');
  const assemblies=house.roof_facets.filter(f=>/^(Shed dormer|.*lower canopy)/.test(f.name));
  assert.equal(assemblies.length,6);
  for(const f of assemblies){
    const [x,y,z]=[0,1,2].map(i=>f.vertices.reduce((s,p)=>s+p[i],0)/f.vertices.length);
    const ray=new T.Raycaster(new T.Vector3(x,z+.025,-y),new T.Vector3(0,-1,0),0,.05);
    assert.equal(ray.intersectObjects(skins).length,1,`${f.name} must have one installed skin`);
  }
});

test('lifting the band half an inch opens a detectable strip',()=>{
  const root=buildHouse(T,{house:source});
  for(const obj of root.getObjectByName('floor1').children)if(obj.userData.kind==='story-band')obj.position.z+=.5/12;
  assert.deepEqual(gaps(root).map(([,h])=>h),Array(8).fill(10.02));
});
