// Generic JSON -> three.js house builder. Plan x east, y north, z up (group is rotated so z is world-up).
import {roofWallPiece} from './roof-wall-mesh.js';
import {exteriorEnvelope} from './exterior-envelope.js';
import {assignSharedSurfaces} from './shared-surface.js';
import {checkContainment, generatedPart, repairDerivedFace} from './containment.js';
import {alignRim} from './story-rim.js';
import {terrainHeight} from '../site-terrain.js';
export const PALETTE = {
  stucco_white:'#ece8de', cmu_gray:'#8d8f8c', wood_black:'#2b2723', wood_light:'#c49a62',
  glass:'#9fc4d6', metal_black:'#2f3335', interior:'#e9e4d8', floor:'#b89a72', roof:'#4a4d4f',
  awning_metal:'#67716f', awning_fascia:'#3d4745', door:'#6b4a2e', ground_gravel_orange:'#c98a4b', ground_grass:'#6f9a4f', driveway:'#9a9791',
  neighbor:'#bdb6aa', trunk:'#5a4026', leaf:'#4f7f3a', stair:'#a97343'
};
const FIX = { toilet:[1.3,'#f4f4f4'], tub:[1.8,'#fafafa'], shower:[7,'#cfe3ea'], vanity:[2.8,'#8a6a48'], sink:[3,'#e8e8e8'],
  range:[3,'#444a4d'], fridge:[6,'#cfd2d3'], washer:[3,'#dde0e1'], dryer:[3,'#dde0e1'], fireplace:[4,'#555'], closet:[7,'#a58f72'],
  island:[3,'#d9d2c4'], counter:[3,'#d9d2c4'], desk:[2.5,'#8a6a48'], skylight:[0.3,'#9fc4d6'], builtin:[6,'#a58f72'] };
const SIDES = { north:{n:[0,1]}, south:{n:[0,-1]}, east:{n:[1,0]}, west:{n:[-1,0]} };
// Legacy snapshots encode reviewed trace types in their source records. Names
// such as “porch” are not evidence and do not qualify a mesh for outdoor scope.
const outdoorTraces = new Set(['A2 balcony outline','north-deck-board-terminations',
  'south-deck-board-terminations','covered-porch-slab-edge','patio-slab-edges',
  'balcony-landing-edge','decking-perimeter']);
const tracedOutdoor = src => typeof src==='string' &&
  (outdoorTraces.has(src.split(':').at(-1)) || /:slab cut \d+; p\d+:porch area schedule$/.test(src));

export function buildHouse(THREE, data, opts = {}) {
  const { house, facades, site } = data;
  const root = new THREE.Group(); root.name = 'house'; root.rotation.x = -Math.PI / 2;
  const mats = new Map();
  const mat = (hex, extra = {}) => { const k = hex + JSON.stringify(extra); if (!mats.has(k)) mats.set(k, new THREE.MeshStandardMaterial({ color: hex, roughness: .85, ...extra })); return mats.get(k); };
  const col = k => PALETTE[k] || PALETTE.stucco_white;
  const groups = {};
  const grp = n => groups[n] || (groups[n] = Object.assign(new THREE.Group(), { name: n }), root.add(groups[n]), groups[n]);
  const add = (g, mesh, src, kind) => {
    if (!src) { console.warn('build.js: skipping object without src', kind, mesh.name); mesh.geometry?.dispose(); return null; }
    mesh.userData.src = src; mesh.userData.kind = kind; mesh.castShadow = mesh.receiveShadow = true; g.add(mesh); return mesh;
  };
  const box = (cx, cy, cz, sx, sy, sz, rotz, material) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), material); m.position.set(cx, cy, cz); m.rotation.z = rotz || 0; return m;
  };
  const shapeOf = poly => new THREE.Shape(poly.map(p => new THREE.Vector2(p[0], p[1])));
  const slab = (poly, z0, z1, material, holes = []) => {
    const shape = shapeOf(poly);
    for (const ring of holes) shape.holes.push(shapeOf(ring));
    const m = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: z1 - z0, bevelEnabled: false }), material);
    m.position.z = z0;
    return m;
  };
  const bbox = poly => { const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };

  const floors = house.floors;
  const envelope = exteriorEnvelope(house, {baseline:opts.shellBaseline,foundation:site?.foundation});
  root.userData.envelope = {roof:envelope.roof, datumGaps:envelope.datumGaps, unmatched:envelope.unmatched};
  const envelopePanel = row => {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position',new THREE.Float32BufferAttribute(row.vertices.flat(),3));
    geometry.setIndex([0,1,2,0,2,3]);geometry.computeVertexNormals();
    const finish={side:THREE.DoubleSide};
    const m = add(grp('floor'+row.level),new THREE.Mesh(geometry,mat(PALETTE.interior,finish)),row.src,row.kind);
    m.userData.exterior=true;
    m.name = {'exterior-shell':'Plan exterior face','upper-shell':'Wall to roof underside','story-band':'Interstory rim','garage-reveal':'Sectional garage reveal'}[row.kind];
  };
  for(const row of envelope.rows)envelopePanel(row);
  const cen = (() => { const b = bbox(floors[0].outline); return [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; })();
  const zonesFor = (side, level) => facades?.sides?.[side]?.floors?.[String(level)]?.zones || [];

  for (const fl of floors) {
    const g = grp('floor' + fl.level);
    const zTop = fl.z + fl.ceiling;
    // A registered permit assembly has its own rim and stair cut. Room slabs
    // are finish/walk surfaces; their polygons stop at the inside wall face.
    for(const band of (house.story_bands || []).filter(b=>b.level===fl.level)){
      for(const {poly,holes} of band.sections) {
        const mesh=add(g,slab(band.align_wall_faces?alignRim(poly,fl.walls):poly,band.bottom,band.top,
          mat(band.align_wall_faces?PALETTE.interior:PALETTE.stucco_white),holes),band.src,'story-band');
        if(mesh && band.wall_envelope?.src)mesh.userData.rimEnvelope=band.wall_envelope;
      }
    }
    for (const s of (house.exterior_slabs ?? []).filter(s=>s.level===fl.level)) {
      const mesh=add(g,slab(s.poly,s.top-s.depth,s.top,mat(PALETTE.driveway),s.holes),s.src,'floor');
      if(mesh){mesh.name=s.name;mesh.userData.exterior=true;mesh.userData.exteriorFloorBoundary=s.poly;}
    }
    // A sourced slab body owns the perimeter seam; walk finishes remain
    // separate and must not manufacture support over the explicit voids.
    for (const {poly,holes} of fl.preview_slab_faces ?? []) {
      const body=add(g,slab(poly,fl.z-.401,fl.z-.005,mat(fl.level?PALETTE.interior:PALETTE.driveway),holes),fl.outline_src,'slab-edge');
      if(body)body.userData.exterior=true;
    }
    // Room inventory is not the structural floor surface. Keep unresolved
    // faces as anonymous support without promoting them to room targets.
    const faces = [...(fl.rooms || []), ...(fl.uncounted_floor_faces || [])];
    const rooms = faces.length ? faces : [{ poly: fl.outline, src: fl.src || 'outline', id: 'outline'}];
    for (const r of rooms) {
      const floorZ = fl.z + (r.floor_offset ?? 0);
      const exposed=/^(carport|garage|balcony|porch|patio|deck)$/i.test(r.name||'');
      const finish=mat(exposed&&house.permit_source?PALETTE.driveway:PALETTE.floor);
      const face=/^pdf:p\d+:wall-envelope(?::provisional-gap-closure)?$/.test(fl.outline_src??'') &&
        /^pdf:p\d+:face(?::label)?$/.test(r.src??'') ? repairDerivedFace(r.poly,r.holes,fl.outline) : r;
      const m = add(g, slab(face.poly, floorZ - (fl.preview_slab_faces?.length ? .005 : .4), floorZ,
        house.story_bands?.length?[finish,mat(fl.level?PALETTE.interior:PALETTE.driveway)]:finish, face.holes), r.src, 'floor');
      // Allow only explicitly traced outdoor surfaces, never just a room label.
      // Existing permit snapshots store the trace category in their source.
      if(m && r.src && (r.exterior === true || tracedOutdoor(r.src))) {
        m.userData.exteriorFloorBoundary=r.poly;
      }
      if (m) {m.userData.room = r.name || r.id; m.userData.roomId=r.id; m.userData.stair=/^stairs?$/i.test(r.name||'');}
    }
    for (const {edge,src,guard_height_ft,guard_height_src} of fl.open_to_below ?? []) {
      if (!src || edge?.length!==2) continue;
      const [[x,y],[X,Y]]=edge, length=Math.hypot(X-x,Y-y);
      if (!(length>.1)) continue;
      // The upper plan locates the guard; the 42-inch horizontal guard
      // height comes from the general note, not a measured baluster detail.
      const ang=Math.atan2(Y-y,X-x), material=mat(PALETTE.metal_black);
      const height=guard_height_src && guard_height_ft>0 ? guard_height_ft : 0;
      const rail=add(g,box((x+X)/2,(y+Y)/2,fl.z+(height ? height-.05 : .06),length,.14,.1,ang,material),
        height ? `${src}; ${guard_height_src}` : src,'guard');
      rail.name=height?'Open to below — schematic guard':'Open to below — edge marker';
      rail.userData.wallSolid=!!height;
      if(height){
        const bays=Math.ceil(length/4);
        for(let i=0;i<=bays;i++){
          const t=i/bays;
          add(g,box(x+t*(X-x),y+t*(Y-y),fl.z+(height-.06)/2,.12,.12,height-.06,ang,material),rail.userData.src,'guard');
        }
      }
    }
    // walls
    for (const w of fl.walls) {
      // A reviewed exterior exclusion suppresses attached leaves and frames too.
      if(w.preview_excluded)continue;
      const dx = w.b[0] - w.a[0], dy = w.b[1] - w.a[1], L = Math.hypot(dx, dy), ang = Math.atan2(dy, dx);
      const ux = dx / L, uy = dy / L, nx = -uy, ny = ux; // left normal
      let side = null, outSign = 1;
      if (w.exterior) {
        const mx = (w.a[0] + w.b[0]) / 2, my = (w.a[1] + w.b[1]) / 2;
        outSign = ((mx - cen[0]) * nx + (my - cen[1]) * ny) >= 0 ? 1 : -1;
        const ox = nx * outSign, oy = ny * outSign;
        side = Math.abs(ox) > Math.abs(oy) ? (ox > 0 ? 'east' : 'west') : (oy > 0 ? 'north' : 'south');
      }
      (g.userData.renderWalls??=[]).push({id:w.id, origin:[...w.a,fl.z], angle:ang, len:L, ends:[0,L],
        faces:w.exterior?[outSign*w.t/2]:[-w.t/2,w.t/2]});
      const bearing=(house.orientation?.xBearingDeg ?? 90)*Math.PI/180;
      const north=outSign*(nx*Math.cos(bearing)+ny*Math.sin(bearing));
      const east=outSign*(nx*Math.sin(bearing)-ny*Math.cos(bearing));
      const compassSide=!w.exterior?null:Math.abs(north)>Math.abs(east)?(north>0?'north':'south'):(east>0?'east':'west');
      const allZones = side ? zonesFor(side, fl.level) : [];
      const marks = new Set((w.src ?? '').match(/\b[0-9A-F]+\b/g) || []);
      const registered = allZones.find(z => z.wallMarks?.length && z.wallMarks.every(h => marks.has(h)));
      const zones = registered ? [{...registered, from: 0, to: 1}] : allZones.filter(z => !z.wallMarks);
      const bb = side ? bbox(fl.outline) : null;
      // fraction along side, left->right as seen from outside
      const frac = u => { const x = w.a[0] + ux * u, y = w.a[1] + uy * u;
        const f = side === 'north' ? (bb[2] - x) / (bb[2] - bb[0]) : side === 'south' ? (x - bb[0]) / (bb[2] - bb[0])
          : side === 'east' ? (y - bb[1]) / (bb[3] - bb[1]) : (bb[3] - y) / (bb[3] - bb[1]); return f; };
      const zoneAt = u => { const f = frac(u); return zones.find(z => f >= z.from - 1e-9 && f <= z.to + 1e-9) || zones[0]; };
      const cutsFor = (u0, u1) => { const c = [u0, u1]; for (const z of zones) for (const f of [z.from, z.to]) {
        for (let k = 0; k <= 40; k++) {} // placeholder no-op
        // invert frac numerically (linear in u)
        const f0 = frac(0), f1 = frac(L); if (Math.abs(f1 - f0) < 1e-9) continue;
        const u = (f - f0) / (f1 - f0) * L; if (u > u0 + 1e-6 && u < u1 - 1e-6) c.push(u); }
        return [...new Set(c)].sort((a, b) => a - b); };
      const under = !w.exterior && w.under_stair?.find(c=>c.src && c.start>=0 && c.end<=L+1e-4 && c.end>c.start && c.top>0 && c.top<fl.ceiling);
      const piece = (u0, u1, z0, z1, tag, aperture, clipped = false) => {
        if (under && !clipped && tag==='full' && u0<under.end && u1>under.start) {
          piece(u0,Math.min(u1,under.start),z0,z1,tag,aperture,true);
          piece(Math.max(u0,under.start),Math.min(u1,under.end),z0,Math.min(z1,fl.z+under.top),tag,aperture,true);
          piece(Math.max(u0,under.end),u1,z0,z1,tag,aperture,true);
          return;
        }
        if (u1 - u0 < 1e-4 || z1 - z0 < 1e-4) return;
        const cuts = cutsFor(u0, u1);
        for (let i = 0; i < cuts.length - 1; i++) {
          const a = cuts[i], b = cuts[i + 1], um = (a + b) / 2, zn = side ? zoneAt(um) : null;
          const outer = zn ? mat(col(zn.material)) : mat(PALETTE.interior), inner = mat(PALETTE.interior);
          // BoxGeometry face order: +x,-x,+y,-y,+z,-z ; local +y = left normal
          const m6 = [inner, inner, outSign > 0 ? outer : inner, outSign > 0 ? inner : outer, inner, inner];
          const cx = w.a[0] + ux * um, cy = w.a[1] + uy * um;
          const solid = w.roof_clip ? roofWallPiece(THREE,w.roof_clip,a,b,z0-fl.z,z1-fl.z,m6)
            : box(cx, cy, (z0 + z1) / 2, b - a, w.t, z1 - z0, ang, m6);
          if(!solid)continue;
          if(w.roof_clip){solid.position.set(...w.a,fl.z);solid.rotation.z=ang;}
          const mesh = add(g,solid,w.src,'wall');
          if (mesh) {
            mesh.userData.renderWallId=w.id;
            mesh.userData.exterior=!!w.exterior;
            if(z0===fl.z)mesh.userData.renderWallBase=[a,b,z1-z0];
            if(aperture&&i===0)mesh.userData.renderAperture=aperture;
            mesh.userData.wall = w.id; mesh.userData.editableWall=!w.exterior&&tag==='full'; mesh.userData.outerFace=outSign>0?2:3; mesh.userData.part = tag; if (zn) mesh.userData.zone = zn.src; }
        }
      };
      const ops = (fl.openings || []).filter(o => {
        if(o.wall!==w.id)return false;
        if(fl.outline_src && (!Number.isFinite(o.at) || !Number.isFinite(o.width) || o.width<=0 || o.at<-.001 || o.at+o.width>L+.001)){
          (g.userData.unresolvedOpenings??=[]).push(o.id);
          return false;
        }
        return true;
      }).sort((a, b) => a.at - b.at);
      let cur = 0;
      for (const o of ops) {
        const offset = o.floor_offset ?? 0;
        const sill = (o.sill ?? 0) + offset, head = (o.head ?? (o.kind === 'window' ? 7 : 6.8)) + offset;
        piece(cur, o.at, fl.z, zTop, 'full');
        if (sill > 0) piece(o.at, o.at + o.width, fl.z, fl.z + sill, 'sill');
        piece(o.at, o.at + o.width, fl.z + head, zTop, 'lintel', [o.at,o.at+o.width,sill,head,o.kind]);
        if(o.head_shape==='arch' && o.profile_src && o.spring>=sill && o.spring<head && head<=fl.ceiling){
          // Wall solids follow the measured head; use narrow bands so each
          // remains a valid oriented collider instead of one convex blocker.
          const n=Math.max(16,Math.ceil(12*o.width));
          for(let i=0;i<n;i++){
            const x=2*(i+.5)/n-1,h=o.spring+(head-o.spring)*Math.sqrt(1-x*x);
            piece(o.at+i*o.width/n,o.at+(i+1)*o.width/n,fl.z+h,fl.z+head,'arch-shoulder');
          }
        }
        const cx = w.a[0] + ux * (o.at + o.width / 2), cy = w.a[1] + uy * (o.at + o.width / 2);
        // Bridge the room-face floor seam only through documented interior portals.
        const lo=Math.max(0,o.at),hi=Math.min(L,o.at+o.width);
        if((!w.exterior || o.threshold_extension_ft) && !sill && hi>lo && ['door','opening'].includes(o.kind)){
          const mid=(hi+lo)/2;
          add(g,box(w.a[0]+ux*mid,w.a[1]+uy*mid,fl.z-.2,hi-lo,w.t+(o.threshold_extension_ft ?? .6),.4,ang,mat(PALETTE.floor)),o.src,'threshold');
        }
        if (o.kind === 'window' || o.kind === 'slider') {
          let pane;
          if(house.permit_source && w.exterior){
            const h=head-sill, band=Math.min(.08,o.width/8,h/8), z=fl.z+(sill+head)/2;
            const frame=mat(PALETTE.metal_black,{roughness:.58});
            for(const direction of [-1,1]){
              const u=direction*(o.width-band)/2;
              for (const member of [box(cx+ux*u,cy+uy*u,z,band,.15,h,ang,frame),
                box(cx,cy,z+direction*(h-band)/2,o.width-2*band,.15,band,ang,frame)]) {
                const mesh=add(g,member,o.src,'opening-frame');
                if(mesh)mesh.userData.frameOpeningId=o.id;
              }
            }
            // One two-sided surface, not a transparent box with two competing
            // depth layers. It physically joins the inside of the opaque frame.
            pane=new THREE.Mesh(new THREE.PlaneGeometry(o.width-2*band,h-2*band),
              mat(PALETTE.glass,{side:THREE.DoubleSide,transparent:true,opacity:.60,depthWrite:false,metalness:.18,roughness:.25}));
            pane.position.set(cx,cy,z);
            pane.quaternion.setFromAxisAngle(new THREE.Vector3(0,0,1),ang)
              .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),Math.PI/2));
          }else pane=box(cx,cy,fl.z+(sill+head)/2,o.width,.08,head-sill,ang,mat(PALETTE.glass,{transparent:true,opacity:.35,roughness:.1}));
          const sash=add(g,pane,o.src,'glass');
          if(sash){if(house.permit_source && w.exterior)sash.castShadow=false;sash.userData.compassSide=compassSide;sash.userData.openingId=o.id;}
        } else if (o.kind === 'garage') {
          const leaf=o.garage_leaf;
          const q=leaf?.thickness_ft>0&&Number.isFinite(leaf.offset_ft)?leaf.offset_ft:0;
          const panel=add(g,box(cx-uy*q,cy+ux*q,fl.z+(sill+head)/2,o.width,q?leaf.thickness_ft:.15,head-sill,ang,mat(PALETTE.metal_black)),o.src,'garage-door');
          if(panel)panel.userData.wallSolid=true;
        } else if (o.kind === 'door') {
          // leaf swung 90deg about hinge
          const hingeA = o.hinge !== 'b', hu = hingeA ? o.at : o.at + o.width;
          const hx = w.a[0] + ux * hu, hy = w.a[1] + uy * hu;
          const dir = hingeA ? 1 : -1, s = (o.swing === 'out' || o.swing === 'left') ? -1 : 1;
          // swung leaf lies along the normal; closed-ish: lie at 60deg open for visibility
          const close = envelope.closedDoors.get(fl.level)?.has(o.id);
          const a2 = Math.atan2(uy * dir, ux * dir) + s * Math.PI * (close ? 0 : o.open_angle_deg ?? 60) / 180;
          const cxl = hx + Math.cos(a2) * o.width / 2, cyl = hy + Math.sin(a2) * o.width / 2;
          const leaf=add(g, box(cxl, cyl, fl.z + (head + sill) / 2, o.width, 0.13, head - sill, a2, mat(PALETTE.door)), o.src, close?'exterior-door':'door');
          if(leaf)leaf.userData.openingId=o.id;
        }
        cur = o.at + o.width;
      }
      piece(cur, L, fl.z, zTop, 'full');
    }
    for (const step of fl.local_steps || []) {
      const mesh=add(g, slab(step.poly, fl.z, fl.z+step.rise, mat(PALETTE.stair)), step.src, 'stair');
      if(mesh && step.exterior_support?.kind==='exterior-step' && step.exterior_support.src)
        mesh.userData.exteriorSupport=step.exterior_support;
    }
    // stairs
    for (const s of fl.stairs || []) {
      if (s.flights) {
        const next=floors.find(f=>f.level===s.up_to);
        const base=fl.z+(s.base_offset ?? 0);
        const rise=(next.z-base)/s.risers;
        for (const f of s.flights) {
          const [rx,ry]=f.run_dir, px=-ry,py=rx;
          const r=f.poly.map(([x,y])=>rx*x+ry*y), p=f.poly.map(([x,y])=>px*x+py*y);
          const start=Math.min(...r), width=Math.max(...p)-Math.min(...p), pc=Math.min(...p)+width/2;
          const run=(Math.max(...r)-start)/(f.steps-1);
          for(let i=0;i<f.steps-1;i++){
            const h=rise*(f.base_step+i+1), rc=start+run*(i+.5);
            add(g,box(rc*rx+pc*px,rc*ry+pc*py,base+h/2,run,width,h,Math.atan2(ry,rx),mat(PALETTE.stair)),s.src,'stair');
          }
        }
        for(const l of s.landings){
          const z=base+l.step*rise;
          const landing=add(g,slab(l.poly,z-.35,z,mat(PALETTE.stair)),s.src,'stair');
          if(landing)landing.userData.stairLanding=true;
        }
        continue;
      }
      const d = Math.hypot(...s.run_dir), rx = s.run_dir[0] / d, ry = s.run_dir[1] / d, px = -ry, py = rx;
      const pr = s.poly.map(p => p[0] * rx + p[1] * ry), pp = s.poly.map(p => p[0] * px + p[1] * py);
      const r0 = Math.min(...pr), r1 = Math.max(...pr), p0 = Math.min(...pp), p1 = Math.max(...pp);
      const next = floors.find(f => f.level === s.up_to), rise = (next ? next.z : fl.z + fl.ceiling) - fl.z, run = (r1 - r0) / s.treads;
      for (let i = 0; i < s.treads; i++) {
        const h = rise * (i + 1) / s.treads, rc = r0 + run * (i + .5), pc = (p0 + p1) / 2;
        add(g, box(rc * rx + pc * px, rc * ry + pc * py, fl.z + h / 2, run, p1 - p0, h, Math.atan2(ry, rx), mat(PALETTE.stair)), s.src, 'stair');
      }
    }
    // fixtures
    for (const f of fl.fixtures || []) {
      const [defaultHeight, c] = FIX[f.kind] || [3, '#999'];
      const h = f.height ?? defaultHeight;
      const base = f.mount === 'ceiling' ? zTop - h : fl.z + (f.base ?? 0);
      const b = bbox(f.poly);
      const geometry = f.mount || f.height !== undefined || f.base !== undefined
        ? slab(f.poly, base, base + h, mat(c))
        : box((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, base + h / 2,
              b[2] - b[0], b[3] - b[1], h, (f.rot || 0) * Math.PI / 180, mat(c));
      const mesh = add(g, geometry, f.src, 'fixture');
      if (mesh) {
        const d=mesh.userData;d.fixture=f.kind;d.fixtureId=f.id;
        if (['range','oven','fridge','washer','dryer','tub','toilet','shower','sofa','chair','table','furniture','appliance','fixture'].includes(f.kind)) d.appliance={id:f.id,kind:f.kind};
        if (['cabinet','builtin','vanity','island','counter'].includes(f.kind)) d.cabinet={id:f.cabinetId||f.id,label:f.label||`${f.kind} ${f.id}`,axis: b[3]-b[1]>b[2]-b[0]?'x':'y',role:f.cabinetRole||'body',vertical:'z',integratedTop:['vanity','island','counter'].includes(f.kind)};
      }
    }
  }
  // roof: one slab per floor outline at its ceiling, covers union; no holes
  const rg = grp('roof'); rg.userData.roof = true;
    if(house.roof_facets?.length){
    for(const {vertices,src,name,thickness=0,material='roof',panel_seams=[],kind} of [...house.roof_facets,...(house.roof_details||[])]){
      if(!src || vertices.length<3 || vertices.some(p=>p.length!==3||!p.every(Number.isFinite)) || !Number.isFinite(thickness) || thickness<0) throw Error('Invalid sourced roof facet');
      const xy=vertices.map(([x,y])=>new THREE.Vector2(x,y));
      const triangles=THREE.ShapeUtils.triangulateShape(xy,[]);
      const geometry=new THREE.BufferGeometry(), n=vertices.length;
      const positions=vertices.flat(), indices=triangles.flat();
      if(thickness){
        positions.push(...vertices.flatMap(([x,y,z])=>[x,y,z-thickness]));
        for(const [a,b,c] of triangles) indices.push(c+n,b+n,a+n);
        const ccw=!THREE.ShapeUtils.isClockWise(xy);
        for(let i=0;i<n;i++){
          const j=(i+1)%n, a=ccw?i:j, b=ccw?j:i;
          indices.push(a,a+n,b+n,a,b+n,b);
        }
      }
      geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
      geometry.setIndex(indices);geometry.computeVertexNormals();
      const glass=material==='glass';
      const finish={side:THREE.DoubleSide,flatShading:!!thickness,
        ...(glass?{transparent:true,opacity:.55,depthWrite:false}:{})};
      let materials=mat(col(material),finish);
      if(material==='awning_metal' && thickness){
        geometry.addGroup(0,triangles.length*3,0);
        geometry.addGroup(triangles.length*3,indices.length-triangles.length*3,1);
        materials=[mat(PALETTE.awning_metal,{...finish,roughness:.78}),mat(PALETTE.awning_fascia,finish)];
      }
      const mesh=add(rg,new THREE.Mesh(geometry,materials),src,glass?'roof-glass':kind==='roof-detail'?'roof-detail':'roof');
      mesh.name=name??'';
      if(material==='awning_metal' && n===4){
        const [a,b,c,d]=vertices.map(p=>new THREE.Vector3(...p));
        for(const t of panel_seams.filter(t=>t>0&&t<1)){
          const start=a.clone().lerp(d,t), end=b.clone().lerp(c,t);
          const run=end.clone().sub(start), midpoint=start.clone().lerp(end,.5);
          const seam=new THREE.Mesh(new THREE.BoxGeometry(run.length()-.04,.064,.055),mat('#303734',{roughness:.79}));
          seam.position.copy(midpoint).add(new THREE.Vector3(0,0,.02));
          seam.quaternion.setFromUnitVectors(new THREE.Vector3(1,0,0),run.normalize());
          add(rg,seam,src,'roof-detail').name=name+' panel seam';
        }
      }
    }
  }
  for (const fl of floors) {
    const capFaces = house.roof_preview_caps?.filter(face => face.level === fl.level && face.building === fl.building)
      ?? (house.roof_facets?.length ? [] : fl.preview_cap_faces ?? [{poly:fl.outline}]);
    const z = fl.z + fl.ceiling;
    for (const {poly,holes,src} of capFaces) {
      const mesh = add(rg,slab(poly,z,z+.5,mat(PALETTE.roof),holes),src || fl.outline_src || fl.walls[0]?.src,'roof');
      if (mesh && house.roof_preview_caps) mesh.name = 'Temporary unverified flat cap';
    }
  }
  for(const {vertices,src,name,material} of house.roof_walls || []){
    if(!src || vertices.length!==4 || vertices.some(p=>p.length!==3||!p.every(Number.isFinite))) throw Error('Invalid sourced roof wall');
    const geometry=new THREE.BufferGeometry();
    geometry.setAttribute('position',new THREE.Float32BufferAttribute(vertices.flat(),3));
    const indices=[];
    for(const [i,j,k] of [[0,1,2],[0,2,3]]){
      const a=new THREE.Vector3(...vertices[i]), b=new THREE.Vector3(...vertices[j]), c=new THREE.Vector3(...vertices[k]);
      if(b.sub(a).cross(c.sub(a)).lengthSq()>1e-14)indices.push(i,j,k);
    }
    if(!indices.length){geometry.dispose();continue;}
    geometry.setIndex(indices);geometry.computeVertexNormals();
    const glass=material==='glass';
    const mesh=add(rg,new THREE.Mesh(geometry,mat(col(material),glass
      ? {side:THREE.DoubleSide,transparent:true,opacity:.55,depthWrite:false}
      : {side:THREE.DoubleSide})),src,glass?'roof-glass':'roof-wall');
    mesh.name=name;
  }
  for(const {vertices,src,name,material,width,grade_contact} of house.roof_members || []){
    const d=new THREE.Vector2(vertices[1][0]-vertices[0][0],vertices[1][1]-vertices[0][1]).normalize();
    if(!src||vertices.length!==4||!Number.isFinite(width)||width<=0||!d.lengthSq())throw Error('Invalid sourced roof member');
    const p=[-.5,.5].flatMap(s=>vertices.flatMap(([x,y,z])=>[x-s*d.y*width,y+s*d.x*width,z]));
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));
    g.setIndex([0,1,2,0,2,3,4,6,5,4,7,6,0,4,5,0,5,1,1,5,6,1,6,2,2,6,7,2,7,3,3,7,4,3,4,0]);g.computeVertexNormals();
    add(rg,new THREE.Mesh(g,mat(col(material),{side:THREE.DoubleSide,flatShading:true})),src,'roof-member').name=name;
    const terrain=opts.terrain??site?.terrain;
    if(grade_contact && terrain){
      const [a,b]=vertices, x=(a[0]+b[0])/2, y=(a[1]+b[1])/2;
      // A visualization plinth, not a footing design. Bury its bottom
      // beneath all four sampled corners, including on sloping terrain.
      const size=width+.25, half=size/2;
      const grades=[-half,half].flatMap(u=>[-half,half].map(v=>terrainHeight(terrain,x+u,y+v)));
      if(grades.every(z=>z!==null)){
        const bottom=Math.min(...grades)-.05, top=a[2];
        if(top>bottom){
          const base=box(x,y,(top+bottom)/2,size,size,top-bottom,0,mat(PALETTE.cmu_gray));
          add(rg,base,`${src}; LiDAR contact preview`,'roof-member').name='Balcony post base';
        }
      }
    }
  }
  rg.visible = !opts.hideRoof;
  // ledges
  const lg = grp('ledges');
  const ob = bbox(floors[0].outline);
  for (const [side, sd] of Object.entries(facades?.sides || {})) for (const l of sd.ledges || []) {
    const [x0, y0, x1, y1] = ob; let ax, ay, bx, by; // left->right from outside
    if (side === 'north') { ax = x1; ay = y1; bx = x0; by = y1; } else if (side === 'south') { ax = x0; ay = y0; bx = x1; by = y0; }
    else if (side === 'east') { ax = x1; ay = y0; bx = x1; by = y1; } else { ax = x0; ay = y1; bx = x0; by = y0; }
    const sx = ax + (bx - ax) * l.from, sy = ay + (by - ay) * l.from, ex = ax + (bx - ax) * l.to, ey = ay + (by - ay) * l.to;
    const len = Math.hypot(ex - sx, ey - sy), n = SIDES[side].n;
    add(lg, box((sx + ex) / 2 + n[0] * l.depth / 2, (sy + ey) / 2 + n[1] * l.depth / 2, l.z, n[0] ? l.depth : len, n[1] ? l.depth : len, 0.25, 0, mat(PALETTE.stucco_white)), l.src, 'ledge');
  }
  // site
  if (site && opts.site !== false) {
    const sg = grp('site');
    const gk = 'ground_' + (site.ground || '').replace(/_.*/, '') ; 
    const gc = PALETTE['ground_' + (site.ground || 'grass').split('_').pop()] || PALETTE.ground_grass;
    if (site.lot) add(sg, slab(site.lot, -2.2, -2.0, mat(gc)), site.lot_src || 'site:lot', 'lot');
    if (site.driveway) add(sg, slab(site.driveway, -2.0, -1.9, mat(PALETTE.driveway)), site.driveway_src || 'site:driveway', 'driveway');
    (site.walks || []).forEach((w, i) => add(sg, slab(w, -2.0, -1.92, mat(PALETTE.driveway)), 'site:walk' + i, 'walk'));
    for (const road of site.streets || []) {
      if (road.poly?.length < 3 || !road.src) continue;
      const m = add(sg, slab(road.poly, -2.16, -2.03, mat('#535756')), road.src, 'street');
      if(m) m.name = road.name || 'Street';
    }
    for (const n of site.neighbors || []) add(sg, slab(n.poly, -2, n.height - 2, mat(PALETTE.neighbor)), n.src, 'neighbor');
    for (const t of site.trees || []) {
      const tr = new THREE.Mesh(new THREE.CylinderGeometry(.35, .5, t.h * .45, 8), mat(PALETTE.trunk)); tr.rotation.x = Math.PI / 2; tr.position.set(t.at[0], t.at[1], -2 + t.h * .225); add(sg, tr, t.src, 'tree');
      const cr = new THREE.Mesh(new THREE.SphereGeometry(t.r, 16, 12), mat(PALETTE.leaf)); cr.position.set(t.at[0], t.at[1], -2 + t.h * .45 + t.r * .8); add(sg, cr, t.src, 'tree');
    }
    for (const f of site.fences || []) { const p = f.line; for (let i = 0; i < p.length - 1; i++) { const dx = p[i + 1][0] - p[i][0], dy = p[i + 1][1] - p[i][1];
      add(sg, box((p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2, -2 + 3, Math.hypot(dx, dy), .15, 6, Math.atan2(dy, dx), mat('#8a6a48')), f.src, 'fence'); } }
    (site.poles || []).forEach((p, i) => add(sg, box(p[0], p[1], 14, .6, .6, 32, 0, mat(PALETTE.trunk)), 'site:pole' + i, 'pole'));
  }
  if(house.permit_source){
    // Resolve ownership once across the installed shell, not separately per
    // story or only on roofs that happen to contain support members.
    const priority=m=>({
      'exterior-shell':0,'upper-shell':0,'roof':0,'roof-wall':0,'roof-detail':0,'roof-member':0,
      floor:1,wall:m.userData.exterior?2:3,'story-band':4,'roof-glass':5,
    })[m.userData.kind];
    const shell=[...rg.children,...floors.flatMap(fl=>grp('floor'+fl.level).children)];
    assignSharedSurfaces(THREE,shell.filter(m=>priority(m)!==undefined).sort((a,b)=>priority(a)-priority(b)));
  }
  root.userData.containment=checkContainment(THREE,root,floors.map(f=>({
    group:grp('floor'+f.level),level:f.level,ring:f.exterior_outline??f.outline,axes:[0,1],
  })),generatedPart);
  return root;
}
