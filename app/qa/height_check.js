import * as T from 'three';
// Compare actual mesh vertices, not paint settings or the builder's metadata dimensions.
export function check(root, schedule, floors) {
 root.updateMatrixWorld(true);
 const byId=new Map(), errors=[], unmeasured=[];
 const expected=new Set(Object.keys(schedule.openings));
 root.traverseVisible(o=>{
  if(!o.isMesh||o.name!=='Glazing'||!o.parent.userData.openingId)return;
  const {openingId:id,heightSource:src,planIds=[]}=o.parent.userData;
  const floor=floors.find(f=>f.group===o.parent.parent.parent);
  if(!floor||byId.has(id)){errors.push(`Missing floor or duplicate glazing: ${id}`);return;}
  const b=new T.Box3().setFromObject(o,true);
  const sill=(b.min.y-floor.ff)*12,head=(b.max.y-floor.ff)*12;
  byId.set(id,head);
  if(!src?.evidence||!['datum','elevation'].includes(src.method))errors.push(`Missing height evidence: ${id}`);
  if(sill<-.01||head<=sill||head>floor.ceilingIn+.01)errors.push(`Glazing outside floor envelope: ${id}`);
  const pick=schedule.openings[id];
  if(!pick)unmeasured.push(id);
  if(pick&&Math.max(Math.abs(sill-pick.sillIn),Math.abs(head-pick.headIn))>pick.toleranceIn)errors.push(`Permit height mismatch: ${id}`);
  for(const p of planIds) if(p===id||!schedule.openings[p]) expected.delete(p);
 });
 for(const id of expected)errors.push(`Permit glazing not represented: ${id}`);
 for(const {ids,evidence} of schedule.alignments){
  const heads=ids.map(id=>byId.get(id));
  if(heads.some(h=>h===undefined)||Math.max(...heads)-Math.min(...heads)>1)errors.push(`Aligned heads disagree: ${evidence}`);
 }
 return {pass:byId.size>0&&!errors.length,checked:byId.size,unmeasured,errors};
}
