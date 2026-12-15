import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as T from '../build/node_modules/three/build/three.module.js';
import {buildHouse} from '../app/data/build.js';
import {scanShell} from '../app/qa/shell-sightlines.js';
import {addMeasuredSite} from '../app/site-terrain.js';

const source = 'fixture:closed room';
const outline = [[0,0],[12,0],[12,12],[0,12]];
const story = {level:0,z:0,ceiling:8,outline,walls:outline.map((a,i)=>
  ({a,b:outline[(i+1)%4],id:`outer-${i}`,t:.4,src:source,exterior:true}))};
story.walls.push({a:[1,6],b:[11,6],id:'partition',t:.3,src:source});
const build = floor => {
  const root=buildHouse(T,{house:{floors:[floor]}});
  const base=new T.Mesh(new T.BoxGeometry(12.4,12.4,.4),new T.MeshBasicMaterial());
  base.position.set(6,6,-.2);base.userData.kind='foundation';root.add(base);
  return root;
};

test('all-around scan distinguishes a missing exterior wall from actual glazing',()=>{
  const glazed={...story,openings:[{kind:'window',id:'sash',wall:'outer-0',at:3,width:4,sill:2,head:7,src:source}]};
  const intact=scanShell(T,build(glazed));
  assert.equal(intact.leaks,0,JSON.stringify(intact.byMesh));
  for(const name of ['outer-0','sash','roof']){
    const broken=build(name==='sash'?glazed:story);
    if(name==='roof')broken.getObjectByName('roof').visible=false;
    else for(const o of broken.getObjectByName('floor0').children.slice())
      if(o.userData.wall===name||o.userData.openingId===name)o.removeFromParent();
    const result=scanShell(T,broken);
    assert.equal(result.status,'fail',name);
    assert.ok(result.cameras>=32);
    assert.ok(result.byMesh.some(row=>row.wall==='partition'&&row.count>0),name);
  }
});

test('Hank has no sampled unglazed exterior sightline to an interior surface',()=>{
  const base=new URL('../app/data/scenes/4513-hank-ave/',import.meta.url);
  const data=Object.fromEntries(['house','facades','site'].map(k=>[k,JSON.parse(readFileSync(new URL(k+'.json',base)))]));
  const root=buildHouse(T,data,{site:false});
  addMeasuredSite(T,root,data.site);
  const result=scanShell(T,root);
  assert.equal(result.leaks,0,JSON.stringify(result.byMesh.slice(0,10)));
});
