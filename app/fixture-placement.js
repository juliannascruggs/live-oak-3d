export const polygonContains=(poly,x,z)=>poly.reduce((inside,[a,b],i)=>{
 const [c,d]=poly[(i+1)%poly.length];return inside!==((b>z)!==(d>z)&&x<(c-a)*(z-b)/(d-b)+a);
},false);

// Search translations, not dimensions. Subdivide the measured room boundary
// implicitly by testing every polygon edge against the padded footprint.
export function fitFixture(poly,x,z,w,d,clearance=1/12){
 const a=w/2+clearance,b=d/2+clearance;
 const fits=(x,z)=>{
  const l=x-a,r=x+a,t=z-b,u=z+b;
  if(![[l,t],[r,t],[r,u],[l,u]].every(([x,z])=>polygonContains(poly,x,z)))return false;
  // Liang–Barsky clipping also catches concave notches crossing the box.
  return !poly.some(([x,z],i)=>{
   const [X,Z]=poly[(i+1)%poly.length];let lo=0,hi=1;
   for(const [p,q] of [[x-X,x-l],[X-x,r-x],[z-Z,z-t],[Z-z,u-z]]){
    if(!p){if(q<0)return false;continue;}
    if(p<0)lo=Math.max(lo,q/p);else hi=Math.min(hi,q/p);
    if(lo>hi)return false;
   }
   return true;
  });
 };
 if(fits(x,z))return [x,z];
 const xs=poly.map(p=>p[0]),zs=poly.map(p=>p[1]);
 const steps=Math.ceil(12*Math.hypot(Math.max(...xs)-Math.min(...xs),Math.max(...zs)-Math.min(...zs)));
 let best=null,dist=Infinity;
 for(let k=1;k<=steps&&k*k<dist;k++)for(let i=-k;i<=k;i++)for(const [dx,dz] of [[i,-k],[i,k],...(Math.abs(i)<k?[[-k,i],[k,i]]:[])]){
  const dd=dx*dx+dz*dz;if(dd<dist&&fits(x+dx/12,z+dz/12)){dist=dd;best=[x+dx/12,z+dz/12];}
 }
 if(!best)throw Error('Inferred fixture does not fit the measured room');
 return best;
}
