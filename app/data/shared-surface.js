// Give each same-facing coplanar patch one owner. Subtract in the losing
// triangle's 2D basis, carrying barycentric coordinates back to its local
// attributes so neither UVs nor material groups are lost. Do not weld seams.
const EPS=1/12288; // ft: 1/1024 inch, the coplanarity budget used by mesh QA
const cross=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);
const area=p=>p.length<3?0:Math.abs(p.slice(2).reduce((s,c,i)=>s+cross(p[0],p[i+1],c),0))/2;
function subtract(poly, tri){
  let rest=poly; const outside=[];
  for(let i=0;i<3&&rest.length;i++){
    const a=tri[i], b=tri[(i+1)%3], len=Math.hypot(b[0]-a[0],b[1]-a[1]);
    const inside=[], outer=[];
    for(let j=0;j<rest.length;j++){
      const p=rest[j], q=rest[(j+1)%rest.length];
      let dp=cross(a,b,p)/len,dq=cross(a,b,q)/len;
      if(Math.abs(dp)<EPS)dp=0; if(Math.abs(dq)<EPS)dq=0;
      if(dp>=0)inside.push(p); if(dp<=0)outer.push(p);
      if(dp*dq<0){const mid=p.map((v,k)=>v+(q[k]-v)*dp/(dp-dq));inside.push(mid);outer.push(mid);}
    }
    if(area(outer)>EPS*EPS)outside.push(outer);
    rest=inside;
  }
  return area(rest)>EPS*EPS ? outside : null;
}

export function assignSharedSurfaces(T, meshes){
  // Order is explicit, stable and supplied by the builder. Index unchanged
  // source triangles, not the chopped fragments: their union is identical.
  const planes=new Map();
  const nkey=n=>n.toArray().map(x=>Math.round(x*1e3)||0);
  const k=v=>v.join(',');
  for(const mesh of meshes){
    mesh.updateWorldMatrix(true,false);
    const g=mesh.geometry, index=g.index, attrs=g.attributes, p=attrs.position;
    const count=index?.count??p.count;
    const data=Object.fromEntries(Object.keys(attrs).map(k=>[k,[]]));
    const groups=[]; let changed=false;
    for(let i=0;i<count;i+=3){
      const ids=[0,1,2].map(j=>index?index.getX(i+j):i+j);
      const vs=ids.map(j=>new T.Vector3().fromBufferAttribute(p,j).applyMatrix4(mesh.matrixWorld));
      const [a,b,c]=vs;
      const u=b.clone().sub(a).normalize(), n=u.clone().cross(c.clone().sub(a)).normalize(), v=n.clone().cross(u);
      if(!n.lengthSq())continue;
      const project=q=>{const d=q.clone().sub(a);return [d.dot(u),d.dot(v)];};
      const original=vs.map(project), full=2*area(original);
      if(full<EPS*EPS)continue;
      const box=new T.Box3().setFromPoints(vs).expandByScalar(EPS);
      const q=nkey(n), key=k(q), bucket=planes.get(key)??[];
      let polys=[original];
      const candidates=[];
      for(let x=-1;x<=1;x++)for(let y=-1;y<=1;y++)for(let z=-1;z<=1;z++){
        const rows=planes.get(k([q[0]+x,q[1]+y,q[2]+z]));
        if(rows)candidates.push(rows);
      }
      for(const row of candidates.flat()){
        if(!polys.length)break;
        if(row.mesh===mesh||!row.box.intersectsBox(box)||n.dot(row.n)<1-1e-7)continue;
        // Rounded plan endpoints can make the two infinite planes diverge
        // slightly; require at least one finite triangle to fit the other.
        if(row.vs.some(q=>Math.abs(q.clone().sub(a).dot(n))>EPS)&&
           vs.some(q=>Math.abs(q.clone().sub(row.vs[0]).dot(row.n))>EPS))continue;
        const tri=row.vs.map(project);
        if(cross(...tri)<=EPS*EPS)continue;
        polys=polys.flatMap(poly=>{const cut=subtract(poly,tri);if(cut===null)return [poly];changed=true;return cut;});
      }
      if(!planes.has(key))planes.set(key,bucket);
      bucket.push({mesh,box,vs,n});
      const group=g.groups.find(row=>i>=row.start&&i<row.start+row.count);
      for(const poly of polys)for(let j=1;j+1<poly.length;j++){
        const triangle=[poly[0],poly[j],poly[j+1]];
        if(area(triangle)<EPS*EPS)continue;
        const start=data.position.length/3;
        if(group){const last=groups.at(-1);if(last&&last.materialIndex===group.materialIndex)last.count+=3;
        else groups.push({start,count:3,materialIndex:group.materialIndex});}
        for(const q of triangle){
          const w=[cross(original[1],original[2],q)/full,cross(original[2],original[0],q)/full,cross(original[0],original[1],q)/full];
          for(const [k,attr] of Object.entries(attrs))for(let col=0;col<attr.itemSize;col++){
            let val=0;
            for(let m=0;m<3;m++)val+=w[m]*attr.array[ids[m]*attr.itemSize+col];
            data[k].push(val);
          }
        }
      }
    }
    if(changed){
      const result=new T.BufferGeometry();
      for(const [k,attr] of Object.entries(attrs))result.setAttribute(k,new T.BufferAttribute(new attr.array.constructor(data[k]),attr.itemSize,attr.normalized));
      for(const {start,count,materialIndex} of groups)result.addGroup(start,count,materialIndex);
      // Retain original object bounds for placement/selection/wall colliders:
      // a surface ownership trim does not change the underlying solid.
      g.computeBoundingBox(); result.boundingBox=g.boundingBox.clone();
      mesh.geometry=result; g.dispose();
    }
  }
}
