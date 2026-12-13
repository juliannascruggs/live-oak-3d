import * as T from 'three';

function daylight() {
  const c=document.createElement('canvas'); c.width=512; c.height=256;
  const ctx=c.getContext('2d'), gradient=ctx.createLinearGradient(0,0,0,c.height);
  for(const [at,color] of [[0,'#5796d0'],[.31,'#91bce1'],[.499,'#e2eced'],[.55,'#adb6a4'],[1,'#898978']]) gradient.addColorStop(at,color);
  ctx.fillStyle=gradient; ctx.fillRect(0,0,c.width,c.height);
  const texture=new T.CanvasTexture(c); texture.colorSpace=T.SRGBColorSpace;
  texture.mapping=T.EquirectangularReflectionMapping;
  return texture;
}

export function renderMode({scene,renderer,sun,hemi,onFallback}) {
  const defaults={background:scene.background,fog:scene.fog,environment:scene.environment,
    environmentIntensity:scene.environmentIntensity, exposure:renderer.toneMappingExposure,
    type:renderer.shadowMap.type,radius:sun.shadow.radius,sun:sun.intensity,hemi:hemi.intensity};
  let texture,enabled=false,frames=0,seconds=0;
  function toggle(on) {
    if (on===enabled) return;
    enabled=on;frames=seconds=0;
    scene.background=on?(texture??=daylight()):defaults.background;
    scene.environment=on?texture:defaults.environment;
    scene.environmentIntensity=on?.42:defaults.environmentIntensity;
    scene.fog=on?new T.Fog('#dce7e9',115,280):defaults.fog;
    renderer.toneMappingExposure=on?1.08:defaults.exposure;
    // PCFSoftShadowMap ignores radius. Use the adjustable PCF kernel only in this mode.
    renderer.shadowMap.type=on?T.PCFShadowMap:defaults.type;
    renderer.shadowMap.needsUpdate=true;
    sun.shadow.radius=on?3:defaults.radius;
    sun.intensity=on?2.9:defaults.sun; hemi.intensity=on?1.55:defaults.hemi;
    scene.traverse(o=>{if(o.material) for(const m of [].concat(o.material)) m.needsUpdate=true;});
  }
  return { toggle, get enabled(){return enabled;}, frame(dt){
    if(!enabled||document.hidden||!matchMedia('(pointer: coarse)').matches)return;
    if(dt>.5){frames=seconds=0;return;}
    frames++; seconds+=dt;
    if(seconds>3){if(frames/seconds<20){toggle(false);onFallback();} frames=seconds=0;}
  }};
}
