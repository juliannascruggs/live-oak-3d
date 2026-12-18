// A proposal's Bloom is a ground-placed concept, not a construction/fabrication quote.
import * as T from 'three';
import {build,ideaDefaults} from './bloom.js';
import {stageBloom} from './bloom-edits.js';
import {parseBloom} from './bloom-language.js';
import {STYLES} from './bloom-data.js';
import {featureRing} from './point-words.js';
import {foundationStations} from './graded-terrain.js';
import {terrainHeight} from './site-terrain.js';
const inside=(p,ring)=>ring.reduce((on,a,i)=>{const b=ring[(i+1)%ring.length];return ((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])?!on:on;},false);
const distance=(p,a,b)=>{const x=b[0]-a[0],y=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y||1)));return Math.hypot(p[0]-a[0]-t*x,p[1]-a[1]-t*y);};
export const bloomRequest=s=>/^(?:please )?(?:make|add|create|generate|put|place) (?:a |an )?bloom(?: sculpture)?(?: here| at this spot)?[.!]?$/i.test(s.trim());
import {BLOOM_BOX as bloomBox} from './scope-allowances.js';
export {bloomBox};
export const bloomName=i=>STYLES[ideaDefaults(i).style].label.split(' (')[0];
// The base is a square in house-local axes, not a circle in map axes.
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
const gap=(a,b,c,d)=>{
 if(cross(a,b,c)*cross(a,b,d)<0&&cross(c,d,a)*cross(c,d,b)<0)return 0;
 return Math.min(distance(a,c,d),distance(b,c,d),distance(c,a,b),distance(d,a,b));
};
const separation=(a,b)=>Math.min(...a.flatMap((p,i)=>b.map((q,j)=>gap(p,a[(i+1)%a.length],q,b[(j+1)%b.length]))));
export function bloomAtTap(site,h,point){
 const ring=featureRing(h,{feature:'bloom',width:bloomBox.W,depth:bloomBox.D,point});
 if(!ring.every(p=>inside(p,site.lot))||separation(ring,site.lot)<.01)return {error:'Choose a spot farther inside the lot. This Bloom needs a 3 × 3 ft base.'};
 const roof=h.roofOutline??h.outline;
 if(roof?.length&&(ring.some(p=>inside(p,roof))||roof.some(p=>inside(p,ring))||separation(ring,roof)<.5))return {error:'Choose a spot clear of the house. This Bloom needs a 3 × 3 ft base.'};
 const features=(h.features??[]).map(f=>featureRing(h,f));
 if(features.some(r=>ring.some(p=>inside(p,r))||r.some(p=>inside(p,ring))||separation(ring,r)<.1))return {error:'Choose a spot clear of the other outdoor feature.'};
 let levels;try{levels=[...foundationStations(site.terrain,ring,terrainHeight).map(p=>p[2]),terrainHeight(site.terrain,...point),...site.terrain.vertices.filter(p=>inside(p,ring)).map(p=>p[2])];}catch{return {error:'Choose a spot with measured ground.'};}
 if(levels.some(z=>!Number.isFinite(z))||Math.max(...levels)-Math.min(...levels)>.5)return {error:'Choose a flatter spot with measured ground. The base needs level support.'};
 return {point:[...point],z:Math.max(...levels),idea:0,settings:ideaDefaults(0)};
}
const offsets=Array.from({length:169},(_,i)=>[(i%13-6)*.5,(Math.floor(i/13)-6)*.5]).filter(p=>Math.hypot(...p)<=3).sort((a,b)=>Math.hypot(...a)-Math.hypot(...b));
export function groundBloom(site,h,point){
 if(!point||!inside(point,site.lot))return {error:'Tap an open spot on the lot first, then say “make a Bloom here”.'};
 const exact=bloomAtTap(site,h,point);if(!exact.error)return exact;
 for(const [dx,dy] of offsets){if(!dx&&!dy)continue;const b=bloomAtTap(site,h,[point[0]+dx,point[1]+dy]);if(!b.error)return {...b,placementShift:Math.hypot(dx,dy)};}
 return exact;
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
