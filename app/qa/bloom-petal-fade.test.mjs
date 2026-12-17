import test from 'node:test';
import assert from 'node:assert/strict';
import {Color} from 'three';
import {build, ideaDefaults} from '../bloom.js';
import {stageBloom} from '../bloom-edits.js';
import {parseBloom} from '../bloom-language.js';
import {STYLE_ORDER, STYLES} from '../bloom-data.js';

for (const style of STYLE_ORDER) test(`${style}: each petal fades from base to tip`, () => {
  const box = {W:4,H:6,D:3};
  const original = {...ideaDefaults(),style,palette:STYLES[style].palette};
  const {state} = stageBloom(box,original,new Set(),parseBloom('blush pink fading to ivory'),true);
  const model = build(box,state), base = new Color('#e8a7b6'), tip = new Color('#fffff0');
  const petals = [];
  model.traverse(o => { if (o.name.endsWith(' petals')) petals.push(o); });
  assert(petals.length > 0);
  for (const o of petals) {
    const {petalT,color} = o.geometry.attributes;
    assert(petalT, `${o.name} needs a local petal-length axis`);
    const profile=new Map(); let roots=0, tips=0;
    for (let i=0;i<color.count;i++) {
      const t=petalT.getX(i), mix=(color.getY(i)-base.g)/(tip.g-base.g);
      const expected=base.clone().lerp(tip, Math.min(1,Math.max(0,(t-.15)/.7)));
      assert(Math.max(Math.abs(color.getX(i)-expected.r),Math.abs(color.getY(i)-expected.g),Math.abs(color.getZ(i)-expected.b))<.01, `${o.name}: incorrect color at ${t}`);
      if(t<=.1)roots++;
      if(t>=.9)tips++;
      profile.set(t,mix);
    }
    assert(roots&&tips, `${o.name}: both colors must be present`);
    const samples=[...profile].sort((a,b)=>a[0]-b[0]);
    const crossing=target=>{
      const i=samples.findIndex(([,mix])=>mix>=target), [t, mix]=samples[i], [t0, mix0]=samples[i-1];
      return t0+(t-t0)*(target-mix0)/(mix-mix0);
    };
    assert(crossing(.9)-crossing(.1)>=.4,`${o.name}: mid-gradient must span at least 40% of the petal`);
    assert(o.material.transmission<.6,'Room lighting must not wash out the requested colors');
  }
});
