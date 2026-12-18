// A proposal's Bloom is a ground-placed concept, not a construction/fabrication quote.
import * as T from 'three';
import {build,ideaDefaults} from './bloom.js';
import {stageBloom} from './bloom-edits.js';
import {parseBloom} from './bloom-language.js';
import {STYLES} from './bloom-data.js';
import {terrainHeight} from './site-terrain.js';
const inside=(p,ring)=>ring.reduce((on,a,i)=>{const b=ring[(i+1)%ring.length];return ((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])?!on:on;},false);
const distance=(p,a,b)=>{const x=b[0]-a[0],y=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y||1)));return Math.hypot(p[0]-a[0]-t*x,p[1]-a[1]-t*y);};
const edgeDistance=(p,ring)=>Math.min(...ring.map((a,i)=>distance(p,a,ring[(i+1)%ring.length])));
export const bloomRequest=s=>/^(?:please )?(?:make|add|create|generate|put|place) (?:a |an )?bloom(?: sculpture)?(?: here| at this spot)?[.!]?$/i.test(s.trim());
import {BLOOM_BOX as bloomBox} from './scope-allowances.js';
export {bloomBox};
export const bloomName=i=>STYLES[ideaDefaults(i).style].label.split(' (')[0];
export function groundBloom(site,h,point){
 if(!point)return {error:'Tap an open spot on the lot first, then say “make a Bloom here”.'};
 // Circle encloses the entire square base in any orientation; leave walking clearance.
 const radius=Math.hypot(bloomBox.W,bloomBox.D)/2;
 if(!inside(point,site.lot)||edgeDistance(point,site.lot)<radius)return {error:'Choose a spot farther inside the lot. This Bloom needs a 3 × 3 ft base.'};
 const roof=h.roofOutline??h.outline;
 if(roof?.length&&(inside(point,roof)||edgeDistance(point,roof)<radius+.5))return {error:'Choose a spot clear of the house. This Bloom needs a 3 × 3 ft base.'};
 const levels=[point,...[-1.5,1.5].flatMap(x=>[-1.5,1.5].map(y=>[point[0]+x,point[1]+y]))].map(p=>terrainHeight(site.terrain,...p));
 if(levels.some(z=>!Number.isFinite(z))||Math.max(...levels)-Math.min(...levels)>.5)return {error:'Choose a flatter spot with measured ground. The base needs level support.'};
 return {point:[...point],z:Math.max(...levels),idea:0,settings:ideaDefaults(0)};
}
export function bloomIdea(b,i){return {...b,idea:i,settings:ideaDefaults(i)};}
export function bloomColors(b,text){const edit=stageBloom(bloomBox,b.settings,new Set(),parseBloom(text),false);return {...b,settings:edit.state,summary:edit.summary};}
export function addLotBloom(model,h){
 const b=h.bloom;if(!b)return;
 const {point,z,settings}=b;
 const frame=new T.Group();frame.name='Proposed Bloom';frame.userData.role='lot-bloom';
 // House-local coordinates; the lot itself is Z-up, the sculpture is Y-up.
 const [dx,dy]=point.map((q,i)=>q-h.origin[i]);
 frame.position.set(dx*h.u[0]+dy*h.u[1],dx*h.n[0]+dy*h.n[1],z-h.base);frame.rotation.x=Math.PI/2;
 const sculpture=build(bloomBox,settings,false);sculpture.position.set(-bloomBox.W/2,0,-bloomBox.D/2);
 sculpture.traverse(o=>{o.userData.role='lot-bloom';if(o.isMesh)o.castShadow=true;});frame.add(sculpture);model.add(frame);
}
