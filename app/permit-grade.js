// 2013 reduced permit set, pp. 9/12/13. Elevations are inches relative to first FF.
// The A/B/C high points are control elevations, not the average-grade lines.
const ff = 563 * 12 + 4.5;
const relative = (ft, inches) => (12 * ft + inches - ff) / 12;
export const carportFF = relative(561, 4.5);
export const averageGrade = relative(561, 7.5);
export const parapet = relative(586, 4.5);
// Long-section approximation: area A starts at the Live Oak building line;
// B and C start 40 and 80 feet farther toward the alley (A100 and east/west zoning elevations).
// No transverse grade shots are shown at the corresponding as-built wall stations.
export const gradeStations = [
 [-7/12,relative(562,11)], [40-7/12,relative(562,1)], [80-7/12,relative(560,11)]
];
export function terrainY(x){
 const [a,b,c]=gradeStations;
 const [p,q]=x<=b[0]?[a,b]:[b,c];
 const t=Math.max(0,Math.min(1,(x-p[0])/(q[0]-p[0])));
 return p[1]+t*(q[1]-p[1]);
}
