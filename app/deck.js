import * as T from 'three';

export const DECK_THICKNESS = .34; // ft
const STAIR_WIDTH = 3.4;
const maxRiser = 7.5 / 12;
export const STAIR_TREAD = .82;

export function roofDeckSpec(roof, outline) {
  const roofPeak = new T.Box3().setFromObject(roof, true).max.y;
  const points = outline.filter((p, i) => Math.hypot(p[0] - outline.at(i - 1)[0], p[1] - outline.at(i - 1)[1]) > .001);
  const shape = new T.Shape(points.map(([x, z]) => new T.Vector2(x, -z)));
  const faces = T.ShapeUtils.triangulateShape(shape.getPoints(), []);
  const areas = faces.map(f => {
    const [a, b, c] = f.map(i => points[i]);
    return Math.abs((b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0]));
  });
  const center = faces[areas.indexOf(Math.max(...areas))].map(i => points[i])
    .reduce(([x, z], p) => [x + p[0]/3, z + p[1]/3], [0, 0]);
  const edges = points.map(([x, z], i) => {
    const [X, Z] = points[(i + 1) % points.length], length = Math.hypot(X - x, Z - z);
    return {x:(x+X)/2, z:(z+Z)/2, dx:(X-x)/length, dz:(Z-z)/length, length};
  });
  const winding = Math.sign(points.reduce((s, [x,z], i) => s + x*points[(i+1)%points.length][1] - z*points[(i+1)%points.length][0], 0));
  const access = edges.reduce((a, b) => a.length >= b.length ? a : b);
  const {x,z,dx,dz} = access, nx=-dz*winding,nz=dx*winding;
  return {points, edges, center, roofPeak, access, stairs: {x:x-nx*STAIR_TREAD/2, z:z-nz*STAIR_TREAD/2, yaw:Math.atan2(nx,nz)}};
}

export function buildDeck(g, spec, o, mat, platform, box, rail, glass, hasStairs) {
  const local = ([x,z]) => [x-o.x,z-o.z];
  platform(g, 'Deck platform', spec.points.map(local), 0, DECK_THICKNESS, mat, 'deck');
  const run = (name, e, offset, width, height, y, depth, material) => {
    const m = box(g,name,width,height,depth,e.x-o.x+e.dx*offset,y,e.z-o.z+e.dz*offset,material);
    m.rotation.y = -Math.atan2(e.dz,e.dx);
    return m;
  };
  for (const e of spec.edges) {
    const gap = hasStairs && e === spec.access ? STAIR_WIDTH/2 : 0, half = e.length/2;
    for (const [a,b] of (gap ? [[-half,-gap],[gap,half]] : [[-half,half]])) {
      const len=b-a, at=(a+b)/2;
      if (len < .03) continue;
      run('42 in top rail', e, at, len, .12, 3.44, .15, rail);
      // Break glass and cable at posts and leave a stair entrance only on the access edge.
      const panels = Math.ceil(len/5);
      for (let j=0;j<panels;j++) run('Rail post',e,a+j*len/panels,.12,3.5,1.75,.12,rail);
      if (gap) run('Stair opening post',e,a<0?b:a,.12,3.5,1.75,.12,rail);
      if (o.rail==='glass') {
        for (let j=0;j<panels;j++) {
          const width=len/panels-.13;
          if(width>0) run('Glass guard',e,a+(j+.5)*len/panels,width,3.25,1.73,.065,glass).castShadow=false;
        }
      } else if (o.rail==='cable') {
        for(let i=1;i<=9;i++) run('Cable',e,at,len,.027,i*.34,.027,rail);
      } else {
        for(let i=a+.25;i<b-.1;i+=.33) run('Steel picket',e,i,.062,3.35,1.68,.065,rail);
      }
    }
  }
}

export function buildExteriorStairs(g, rise, box, mat) {
  const n = Math.max(1, Math.ceil(rise / maxRiser));
  for (let j=0;j<n;j++) box(g,'Exterior tread',STAIR_WIDTH,.14,STAIR_TREAD,0,(j+1)*rise/n-.07,-(n-j-1)*STAIR_TREAD,mat);
  for(const x of [-1.58,1.58]) {
    for(let j=0;j<n;j+=5) box(g,'Stair rail post',.13,3.5,.13,x,(j+1)*rise/n+1.75,-(n-j-1)*STAIR_TREAD,mat);
    const span=(n-1)*STAIR_TREAD, dy=(n-1)*rise/n;
    if(span>0) box(g,'Sloped stair handrail',.13,.13,Math.hypot(span,dy),x,3.5+(n+1)*rise/n/2,-span/2,mat).rotation.x=-Math.atan2(dy,span);
  }
}

export function stairBase(spec, grade, deckY) {
  const {x,z,yaw}=spec.stairs;
  // The grade datum belongs at the foot of the flight, not on the roof edge.
  let base=grade(x,z);
  for(let i=0;i<8;i++) {
    const run=Math.max(0,Math.ceil((deckY-base)/maxRiser)-1)*STAIR_TREAD;
    const next=grade(x-Math.sin(yaw)*run,z-Math.cos(yaw)*run);
    if(Math.abs(base-next)<.001) break;
    base=next;
  }
  return base;
}
