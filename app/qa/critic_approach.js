// Scope a burial alert to the paving mesh the ray actually hit. The terminal
// arrival sample verifies a connection, not ownership of the carport terrain.
export function buriedApproachPoints(points, approach, gradeAt, tolerance = 1/12) {
 return points.flatMap(({x,z,hit})=>{
  if(!hit||!approach.has(hit.object))return [];
  const grade=gradeAt(x,z);
  return grade&&grade.point.y-hit.point.y>tolerance
   ? [{x,z,pavingY:hit.point.y,gradeY:grade.point.y}] : [];
 });
}
