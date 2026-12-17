import {Color} from 'three';
import {STYLES,PALETTES} from './bloom-data.js';
import {clamp,plan} from './bloom.js';

function tone(hex,word){
 const c=new Color(hex), hsl=c.getHSL({});
 if(word==='lighter'||word==='darker')hsl.l+=word==='lighter'?(1-hsl.l)*.24:-hsl.l*.24;
 if(word==='more saturated'||word==='less saturated')hsl.s+=word==='more saturated'?(1-hsl.s)*.38:-hsl.s*.38;
 if(word==='warmer'||word==='cooler')return '#'+c.lerp(new Color(word==='warmer'?'#ffae63':'#abcaff'),.36).getHexString();
 return '#'+c.setHSL(hsl.h,hsl.s,hsl.l).getHexString();
}
export function stageBloom(box, current, selected, ops, backed){
 const s=structuredClone(current), labels=[];
 for(const op of ops){
  if(op.kind==='style'){
   if(selected.size)throw Error('Select the whole bloom before changing its style.');
   if(s.style!==op.value){s.style=op.value;s.palette=STYLES[s.style].palette;s.flowers={};s.lights=null;}
  }else if(op.kind==='shape'||op.kind==='density'||op.kind==='base'){
   if(selected.size)throw Error('Select the whole bloom before changing its shape, density, or base.');
   if(op.kind==='base'){
    const max=Math.min(96,Math.floor(box.H*12-12));
    if(op.value>max)throw Error(`This box fits a base up to ${max} inches. Set a taller box first.`);
    s.planter={heightIn:op.value};
   }else if(op.kind==='density'){
    s.densityScale=clamp((s.densityScale??1)*(/fuller|denser/.test(op.value)?1.25:.8),.5,1.6);
   }else if(/^(taller|shorter)$/.test(op.value)){
    s.heightScale=clamp((s.heightScale??1)+(op.value==='taller'?.18:-.18),.42,1.36);
   }else s.upright=clamp(s.upright+(op.value==='more upright'?.2:-.2),0,1);
  }else{
   const P=plan(box,s,backed),pal=PALETTES[s.palette];
   const ids=P.blooms.flatMap((b,i)=>{
    if(selected.size&&!selected.has(i)||op.target==='selected'&&!selected.has(i))return [];
    if(op.target==='buds'&&(b.open??1)>=.3||op.target==='orchids'&&b.type!=='orchid')return [];
    return [i];
   });
   if(!ids.length)throw Error(op.target==='selected'?'Paint-select flowers in Bloom first.':'There are no matching flowers in this selection.');
   if(op.target==='lights'&&!selected.size){
    s.light=op.kind==='tone'?tone(s.light,op.value):op.colors[0];
    ids.forEach((i,k)=>{const f=s.flowers[i];if(op.kind==='tone'&&f?.light)f.light=tone(f.light,op.value);else if(op.colors?.length>1)(s.flowers[i]??={}).light=op.colors[k%op.colors.length];else if(op.kind==='color'&&f)delete f.light;});
   }else ids.forEach((i,k)=>{
    const f=s.flowers[i]??={}, b=P.blooms[i], petal=f.color??pal.byType?.[b.type]??pal.petals[i%pal.petals.length];
    const key=op.target==='stems'?'stemColor':op.target==='lights'?'light':'color';
    const fadeKey=key==='stemColor'?'stemFade':'colorFade';
    const before=f[key]??(key==='stemColor'?'#'+new Color(pal.leaves).lerp(new Color(petal),.3).getHexString():key==='light'?s.light:petal);
    if(op.kind==='fade'){f[key]=op.colors[0];f[fadeKey]=[...op.colors];}
    else if(op.kind==='tone'){f[key]=tone(before,op.value);if(f[fadeKey])f[fadeKey]=f[fadeKey].map(c=>tone(c,op.value));}
    else{f[key]=op.colors[k%op.colors.length];if(key!=='light')delete f[fadeKey];}
   });
  }
  labels.push(op.label);
 }
 if(JSON.stringify(s)===JSON.stringify(current))throw Error('This Bloom already has those settings. Try a different change.');
 return {state:s,summary:labels.join(' · '),changes:labels};
}
