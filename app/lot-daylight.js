import * as T from 'three';
import {terrainHeight} from './site-terrain.js';
import {finish} from './concept-look.js';

// Rasterize only the mapped ring; the tint is applied on the terrain itself,
// so it follows the original LiDAR triangles without an overlay fighting the depth buffer.
export function lotSurface(terrain,site,path){
 const xs=site.lot.map(p=>p[0]),ys=site.lot.map(p=>p[1]);
 const x=Math.min(...xs)-1,y=Math.min(...ys)-1,w=Math.max(...xs)-x+1,h=Math.max(...ys)-y+1;
 const canvas=document.createElement('canvas');canvas.width=canvas.height=512;
 const ctx=canvas.getContext('2d');
 const point=([e,n])=>[(e-x)/w*512,(1-(n-y)/h)*512];
 ctx.beginPath();ctx.moveTo(...point(site.lot[0]));for(const p of site.lot.slice(1))ctx.lineTo(...point(p));ctx.closePath();ctx.fillStyle='#fff';ctx.fill();
 const texture=new T.CanvasTexture(canvas),enabled={value:1};
 const heights=path.filter((_,i)=>i%3===2),low=Math.min(...heights),high=Math.max(...heights);
 const material=terrain.material;
 material.color.set('#9da579');finish(material,'ground');
 const compile=material.onBeforeCompile;
 material.customProgramCacheKey=()=> 'lot-daylight-terrain';
 material.onBeforeCompile=shader=>{
  compile(shader);
  Object.assign(shader.uniforms,{lotMask:{value:texture},lotRect:{value:new T.Vector4(x,y,w,h)},lotTint:enabled,lotGrade:{value:new T.Vector2(low,Math.max(7,high-low))}});
  shader.fragmentShader='uniform sampler2D lotMask; uniform vec4 lotRect; uniform float lotTint; uniform vec2 lotGrade;\n'+shader.fragmentShader.replace('#include <roughnessmap_fragment>',`
   vec2 uvLot=(vec2(vLook.x,-vLook.z)-lotRect.xy)/lotRect.zw;
   float inside=texture2D(lotMask,uvLot).a * lotTint;
   float grade=clamp((vLook.y-lotGrade.x)/lotGrade.y,0.,1.);
   diffuseColor.rgb *= mix(vec3(.71,.78,.71),vec3(1.13,1.09,1.01),grade);
   diffuseColor.rgb=mix(diffuseColor.rgb, diffuseColor.rgb*vec3(.68,.93,.78)+vec3(.012,.021,.010),inside*.72);
   #include <roughnessmap_fragment>`);
 };
 // A triangle centroid stays within a simple mapped ring, unlike the bounding-box center.
 const ring=site.lot.map(p=>new T.Vector2(...p));
 const average=ring.reduce((a,p)=>a.add(p),new T.Vector2()).divideScalar(ring.length);
 const center=ctx.isPointInPath(...point(average.toArray()))?average:T.ShapeUtils.triangulateShape(ring,[]).reduce((best,[a,b,c])=>{
  const u=ring[b].clone().sub(ring[a]),v=ring[c].clone().sub(ring[a]),area=Math.abs(u.cross(v));
  return area>best.area?{area,p:ring[a].clone().add(ring[b]).add(ring[c]).divideScalar(3)}:best;
 },{area:0,p:average}).p;
 const anchor=new T.Vector3(center.x,center.y,(terrainHeight(site.terrain,center.x,center.y)??low)+.6);
 return {anchor,setOutline:on=>{enabled.value=Number(on);},dispose:()=>texture.dispose()};
}
