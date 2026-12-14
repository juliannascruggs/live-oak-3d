// Anthesis generator: builds a printable, lit floral sculpture inside a box.
// Local frame (feet): x along the wall (0..W), y up (0..H), z out from the wall (0..D).
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {STYLES, PALETTES, LIGHT_SYSTEMS, PRINT_BED_IN} from './anthesis-data.js';

export function rng(seed) {
  let a = seed >>> 0;
  return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const BED = PRINT_BED_IN / 12;

// One petal lying along +X, width across Z, cupping toward +Y.
function petal(len, wid, cup = .25, curl = .35, seg = 7) {
  const g = new T.PlaneGeometry(1, 1, 4, seg), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i), v = p.getY(i) + .5;
    const w = Math.sin(Math.PI * Math.pow(v, .75)) * wid * (v > .9 ? (1 - v) * 6 + .4 : 1);
    p.setXYZ(i, v * len, cup * len * v * v + u * u * wid * curl * 2, u * w);
  }
  g.computeVertexNormals();
  return g;
}
function place(g, {tilt = 0, turn = 0, lift = 0, out = 0}) {
  g.translate(out, 0, 0); g.rotateZ(tilt); g.rotateY(turn); g.translate(0, lift, 0);
  return g;
}

// Each bloom: {parts:[{geo, role, layer}], seat:[x,y,z] (LED position, bloom-local), petals}
const BLOOMS = {
  cup(r, R) {
    const parts = []; let petals = 0;
    [[5, 1, .32, .35], [7, .78, .62, .55], [8, .55, .95, .8]].forEach(([n, s, tilt, cup], layer) => {
      const off = R() * 6;
      for (let i = 0; i < n; i++) {
        parts.push({geo: place(petal(r * s, r * s * .55, cup), {tilt, turn: (i + off) / n * Math.PI * 2, out: r * .06}), role: 'petal', layer});
        petals++;
      }
    });
    parts.push({geo: new T.SphereGeometry(r * .16, 10, 8).translate(0, r * .14, 0), role: 'center', layer: 9});
    return {parts, seat: [0, r * .14, 0], petals};
  },
  star(r, R) {
    const parts = [], n = 5 + Math.floor(R() * 2);
    for (let i = 0; i < n; i++) parts.push({geo: place(petal(r * 1.05, r * .3, -.18, .5), {tilt: .5, turn: i / n * Math.PI * 2}), role: 'petal', layer: 0});
    for (let i = 0; i < 6; i++) {
      const a = i / 6 * Math.PI * 2, s = new T.CylinderGeometry(r * .012, r * .012, r * .5, 4).translate(0, r * .25, 0);
      s.rotateZ(.35); s.rotateY(a); parts.push({geo: s, role: 'center', layer: 9});
      parts.push({geo: new T.SphereGeometry(r * .035, 6, 4).translate(Math.sin(.35) * r * .5, Math.cos(.35) * r * .5, 0).rotateY(a), role: 'center', layer: 9});
    }
    return {parts, seat: [0, r * .08, 0], petals: n};
  },
  orb(r, R) { // dahlia / pompon: a dome of many narrow cupped petals
    const parts = []; let petals = 0;
    for (let ring = 0; ring < 6; ring++) {
      const n = 8 + ring * 3, tilt = .15 + ring * .27, len = r * (.95 - ring * .1), off = R();
      for (let i = 0; i < n; i++) { parts.push({geo: place(petal(len, len * .28, .55, .9, 5), {tilt, turn: (i + off) / n * Math.PI * 2}).translate(0, r * .25, 0), role: 'petal', layer: ring > 2 ? 1 : 0}); petals++; }
    }
    parts.push({geo: new T.SphereGeometry(r * .18, 10, 8).translate(0, r * .55, 0), role: 'center', layer: 9});
    return {parts, seat: [0, r * .4, 0], petals};
  },
  calla(r) {
    const pts = [];
    for (let i = 0; i <= 12; i++) { const t = i / 12; pts.push(new T.Vector2(r * (.08 + .5 * Math.pow(t, 2.2)), r * 1.5 * t)); }
    const spathe = new T.LatheGeometry(pts, 24, -.4, Math.PI * 1.75);
    const spadix = new T.CylinderGeometry(r * .05, r * .07, r * .9, 8).translate(0, r * .55, 0);
    return {parts: [{geo: spathe, role: 'petal', layer: 0}, {geo: spadix, role: 'center', layer: 9}], seat: [0, r * .4, 0], petals: 1};
  },
  spray(r, R) {
    const parts = []; let petals = 0;
    for (let k = 0; k < 5; k++) {
      const a = k / 5 * Math.PI * 2 + R(), d = k ? r * .55 : 0, h = r * (k ? .2 + R() * .3 : .5), q = r * .38;
      for (let i = 0; i < 5; i++) { parts.push({geo: place(petal(q, q * .55, .15), {tilt: .4, turn: i / 5 * Math.PI * 2}).translate(Math.cos(a) * d, h, Math.sin(a) * d), role: 'petal', layer: 0}); petals++; }
      parts.push({geo: new T.SphereGeometry(q * .2, 6, 4).translate(Math.cos(a) * d, h + q * .05, Math.sin(a) * d), role: 'center', layer: 9});
    }
    return {parts, seat: [0, r * .3, 0], petals};
  },
};
const TYPE_SCALE = {cup: 1, star: 1.1, orb: .85, calla: .85, spray: .9};

function pick(mix, R) {
  const entries = Object.entries(mix), total = entries.reduce((s, [, w]) => s + w, 0);
  let x = R() * total;
  for (const [k, w] of entries) if ((x -= w) <= 0) return k;
  return entries[0][0];
}

const materials = new Map();
export function material(color, plastic, glow = 0) {
  const key = `${color}|${plastic}|${glow.toFixed(2)}`;
  if (materials.has(key)) return materials.get(key);
  const clear = plastic === 'clear', c = new T.Color(color);
  const m = new T.MeshPhysicalMaterial({
    color: clear ? c : c.clone().lerp(new T.Color('#ffffff'), .12), side: T.DoubleSide,
    transmission: clear ? .7 : .25, thickness: clear ? .12 : .3, roughness: clear ? .08 : .55, ior: 1.5,
    attenuationColor: c, attenuationDistance: clear ? .25 : .15, clearcoat: clear ? .6 : 0, clearcoatRoughness: .15,
    emissive: c, emissiveIntensity: glow, transparent: false,
  });
  m.name = `${clear ? 'Clear' : 'Cloudy'} printed ${color}${glow ? ' (lit)' : ''}`;
  m.userData = {plastic, color};
  materials.set(key, m);
  return m;
}

export const defaults = () => ({seed: 1, style: 'abundant', palette: 'quartz', upright: .5,
  plastic: {petals: 'mixed', stems: 'cloudy', leaves: 'clear'}, system: 'click', showLights: true, glow: true, overrides: {}});

// Plan: deterministic positions only (no meshes), so it is testable and cheap.
export function plan(box, params) {
  const {W, H, D} = box, st = STYLES[params.style] ?? STYLES.abundant, R = rng(params.seed * 9973 + 17);
  const up = clamp(params.upright, 0, 1);
  const baseH = clamp(H * .16, .45, 2.4), baseR = clamp(Math.min(W * .24, D * .42), .3, 2.2);
  const G = new T.Vector3(W / 2, baseH, clamp(D * .42, baseR, D - baseR * .6));
  const r0 = clamp(Math.min(W, H * .8, D * 2.6) * .115, .2, 2.4);
  const n = Math.round(clamp(st.density * 22 * clamp(W * H / 30, .7, 3.4), 8, 90));
  const tMax = lerp(1.38, .42, up), side = R() < .5 ? -1 : 1;
  const blooms = [];
  for (let i = 0; i < n; i++) {
    const type = pick(st.mix, R), r = r0 * lerp(.7, 1.3, R()) * TYPE_SCALE[type];
    const th = tMax * Math.sqrt(R());
    let ph = R() * Math.PI * 2; if (Math.sin(ph) < 0 && R() < .6) ph = -ph; // favour the room side
    const f = lerp(.5, 1, Math.pow(R(), .7)), hs = Math.sin(th) / Math.max(Math.sin(tMax), .4);
    const az = (Math.sin(ph) > 0 ? D - G.z : G.z);
    let x = G.x + Math.cos(ph) * hs * (W / 2) * f, z = G.z + Math.sin(ph) * hs * az * f;
    let y = G.y + Math.cos(th) * (H - G.y) * f;
    y -= (1 - up) * Math.pow(Math.sin(th), 2) * (H - G.y) * .45 * f; // cascade droops the outer stems
    x += side * st.lean * .22 * (W / 2) * ((y - G.y) / Math.max(H - G.y, .1));
    blooms.push({type, r, p: new T.Vector3(x, y, z), seed: Math.floor(R() * 1e9), leaf: R() < st.leaves});
  }
  // Relax overlaps, then keep every bloom fully inside the box.
  const keep = b => { const m = b.r * 1.05; b.p.set(clamp(b.p.x, m, W - m), clamp(b.p.y, Math.max(m, G.y + m * .5), H - m), clamp(b.p.z, Math.min(m, D / 2), Math.max(D - m, D / 2))); };
  for (let k = 0; k < 40; k++) {
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const a = blooms[i], b = blooms[j], d = a.p.distanceTo(b.p), need = (a.r + b.r) * .72;
      if (d < need && d > 1e-6) { const v = b.p.clone().sub(a.p).multiplyScalar((need - d) / d / 2); a.p.sub(v); b.p.add(v); }
    }
    blooms.forEach(keep);
  }
  const stemR = clamp(r0 * .07, .045, .18);
  return {box: {W, H, D}, G, baseH, baseR, r0, stemR, blooms};
}

export function build(box, params) {
  const P = plan(box, params), pal = PALETTES[params.palette] ?? PALETTES.quartz, sys = LIGHT_SYSTEMS[params.system] ?? LIGHT_SYSTEMS.click;
  const g = new T.Group(); g.name = 'Anthesis sculpture';
  const R = rng(params.seed * 31 + 7);
  const joints = [], seats = [], counts = {blooms: 0, bloomPieces: 0, stemPieces: 0, joints: 0, leaves: 0, leafPieces: 0, leds: 0, lit: []};
  const pl = params.plastic;
  const plasticFor = (role, layer, i) => {
    const o = params.overrides?.[i]?.plastic; if (o && role !== 'center') return o;
    if (role === 'petal') return pl.petals === 'mixed' ? (layer === 0 ? 'clear' : 'cloudy') : pl.petals;
    if (role === 'center') return 'cloudy';
    return pl[role === 'leaf' ? 'leaves' : 'stems'];
  };
  // Base vessel (houses power supply and controller).
  const prof = [];
  for (let i = 0; i <= 10; i++) { const t = i / 10; prof.push(new T.Vector2(P.baseR * (.62 + .42 * Math.sin(t * Math.PI * .9) - .12 * t), P.baseH * t)); }
  const vessel = new T.Mesh(new T.LatheGeometry(prof, 40), material(pal.stems, pl.stems, params.glow ? .05 : 0));
  vessel.position.set(P.G.x, 0, P.G.z); vessel.name = 'Base vessel'; vessel.userData.anthesis = {role: 'base'}; g.add(vessel);
  const up = new T.Vector3(0, 1, 0), room = new T.Vector3(0, 0, 1);
  P.blooms.forEach((b, i) => {
    const lit = params.overrides?.[i]?.lit ?? true;
    const color = pal.petals[i % pal.petals.length];
    const start = P.G.clone().add(new T.Vector3((R() - .5) * P.baseR, 0, (R() - .5) * P.baseR * .6));
    const L = start.distanceTo(b.p);
    const c1 = start.clone().add(up.clone().multiplyScalar(L * .45));
    const c2 = b.p.clone().lerp(start, .25).add(up.clone().multiplyScalar(L * (.12 + (1 - params.upright) * .25)));
    const curve = new T.CubicBezierCurve3(start, c1, c2, b.p);
    const len = curve.getLength(), segs = Math.max(1, Math.ceil(len / BED));
    const stemColor = '#' + new T.Color(pal.leaves).lerp(new T.Color(color), .25).getHexString();
    const stem = new T.Mesh(new T.TubeGeometry(curve, 28, P.stemR * (b.type === 'spray' ? .7 : .85), 7), material(stemColor, plasticFor('stem', 0, i), lit && params.glow && params.system === 'piped' ? .45 : 0));
    stem.name = `Stem ${i + 1}`; stem.userData.anthesis = {role: 'stem', bloom: i, pieces: segs}; g.add(stem);
    for (let k = 1; k < segs; k++) joints.push({p: curve.getPointAt(k / segs), t: curve.getTangentAt(k / segs)});
    counts.stemPieces += segs; counts.joints += segs; // segment joints + the bloom socket
    if (b.leaf) {
      const t = .3 + R() * .3, at = curve.getPointAt(t), tan = curve.getTangentAt(t);
      const lg = petal(P.r0 * 1.4, P.r0 * .34, .2, .25);
      const leaf = new T.Mesh(lg, material(pal.leaves, plasticFor('leaf', 0, i)));
      leaf.position.copy(at); leaf.lookAt(at.clone().add(tan)); leaf.rotateX(R() * Math.PI * 2); leaf.rotateY(-Math.PI / 2 + .6);
      leaf.name = `Leaf ${i + 1}`; leaf.userData.anthesis = {role: 'leaf', bloom: i}; g.add(leaf);
      counts.leaves++; counts.leafPieces += Math.ceil(P.r0 * 1.4 / BED);
    }
    const spec = BLOOMS[b.type](b.r, rng(b.seed));
    const head = new T.Group(); head.name = `Bloom ${i + 1} · ${b.type}`; head.userData.anthesis = {role: 'bloom', bloom: i, type: b.type};
    const groups = new Map();
    for (const part of spec.parts) {
      const plastic = plasticFor(part.role, part.layer, i), col = part.role === 'center' ? pal.centers : color;
      const glow = lit && params.glow && params.system !== 'piped' ? (part.role === 'center' ? 2.2 : plastic === 'cloudy' ? .75 : .4) : 0;
      const key = `${col}|${plastic}|${glow}`;
      if (!groups.has(key)) groups.set(key, {mat: material(col, plastic, glow), geos: []});
      groups.get(key).geos.push(part.geo.index ? part.geo : part.geo);
    }
    for (const {mat, geos} of groups.values()) {
      const m = new T.Mesh(mergeGeometries(geos.map(x => x.toNonIndexed ? x.toNonIndexed() : x)), mat);
      m.userData.anthesis = {role: 'bloom', bloom: i}; m.name = `${head.name} · ${mat.userData.plastic}`; head.add(m);
    }
    const face = curve.getTangentAt(1).multiplyScalar(.55).add(room.clone().multiplyScalar(.45)).add(up.clone().multiplyScalar(.25)).normalize();
    head.quaternion.setFromUnitVectors(up, face); head.position.copy(b.p); g.add(head);
    const diaIn = b.r * 2 * 12;
    counts.blooms++; counts.bloomPieces += diaIn <= PRINT_BED_IN ? 1 : 1 + spec.petals * Math.ceil(b.r * 12 / PRINT_BED_IN);
    if (lit) { counts.lit.push(i); seats.push(new T.Vector3(...spec.seat).applyQuaternion(head.quaternion).add(b.p)); }
  });
  counts.leds = params.system === 'piped' ? Math.ceil(counts.lit.length / 3) : counts.lit.length;
  // Joint collars (twist-lock / magnetic contact rings).
  if (joints.length) {
    const ring = new T.Mesh(new T.CylinderGeometry(P.stemR * 1.45, P.stemR * 1.45, P.stemR * 1.1, 12), material(pal.stems, 'cloudy'));
    const inst = new T.InstancedMesh(ring.geometry, ring.material, joints.length), m4 = new T.Matrix4(), q = new T.Quaternion();
    joints.forEach((j, k) => { q.setFromUnitVectors(up, j.t); m4.compose(j.p, q, new T.Vector3(1, 1, 1)); inst.setMatrixAt(k, m4); });
    inst.name = 'Stem joints'; inst.userData.anthesis = {role: 'joints'}; g.add(inst);
  }
  // Light positions: LED seats in each lit head, or LEDs ringed in the base for piped light.
  const markers = new T.Group(); markers.name = 'Light positions'; markers.userData.anthesis = {role: 'markers'};
  const dot = new T.MeshBasicMaterial({color: '#fff3b0', toneMapped: false, depthTest: false, transparent: true, opacity: .95});
  const halo = new T.MeshBasicMaterial({color: '#ffd36b', toneMapped: false, depthTest: false, transparent: true, opacity: .28});
  const at = params.system === 'piped'
    ? Array.from({length: counts.leds}, (_, k) => new T.Vector3(P.G.x + Math.cos(k / counts.leds * Math.PI * 2) * P.baseR * .55, P.baseH * .5, P.G.z + Math.sin(k / counts.leds * Math.PI * 2) * P.baseR * .55))
    : seats;
  const s = clamp(P.r0 * .12, .06, .22);
  for (const p of at) {
    const a = new T.Mesh(new T.SphereGeometry(s, 10, 8), dot), h = new T.Mesh(new T.SphereGeometry(s * 2.4, 12, 8), halo);
    a.position.copy(p); h.position.copy(p); a.renderOrder = h.renderOrder = 20; markers.add(a, h);
  }
  markers.visible = params.showLights; g.add(markers);
  // A few soft lights so the glow actually spills onto the room.
  if (params.glow && counts.lit.length) {
    const lit = counts.lit.map(i => P.blooms[i].p), k = Math.min(3, lit.length);
    for (let c = 0; c < k; c++) {
      const part = lit.filter((_, j) => j % k === c), mid = part.reduce((a, p) => a.add(p), new T.Vector3()).divideScalar(part.length);
      const light = new T.PointLight(pal.centers, 6 * Math.max(1, P.box.H / 6), P.box.H * 2.2, 1.6);
      light.position.copy(mid).add(new T.Vector3(0, 0, .3)); light.name = 'Sculpture glow'; g.add(light);
    }
  }
  const watts = counts.leds * sys.ledWatts;
  const sheet = {...counts, lit: counts.lit.length, watts, maxPieceIn: PRINT_BED_IN,
    supplyAmps5V: Math.max(2, Math.ceil(watts * 1.25 / 5)), connectors: params.system === 'click' ? counts.joints : 0,
    pieces: counts.bloomPieces + counts.stemPieces + counts.leafPieces + 1 + (joints.length ? 0 : 0), stems: P.blooms.length,
    coreRod: P.box.H > 4};
  g.userData.anthesis = {plan: P, sheet};
  return g;
}

export function sheetText(box, params, sheet) {
  const sys = LIGHT_SYSTEMS[params.system], ft = v => `${Math.round(v * 12)} in`;
  return [
    `ANTHESIS — build sheet`, ``,
    `Size: ${ft(box.W)} wide × ${ft(box.H)} tall × ${ft(box.D)} deep`,
    `Style: ${STYLES[params.style].label} · Colours: ${PALETTES[params.palette].label} · Idea ${params.seed}`, ``,
    `Flowers: ${sheet.blooms} (${sheet.bloomPieces} printed pieces)`,
    `Stems: ${sheet.stems} (${sheet.stemPieces} pieces, each no longer than ${sheet.maxPieceIn} in)`,
    `Leaves: ${sheet.leaves} (${sheet.leafPieces} pieces)`,
    `Base vessel: 1 (holds the power supply and controller)`,
    `Total printed pieces: ${sheet.pieces}`, ``,
    `Light: ${sys.label}`, sys.short,
    `LEDs: ${sheet.leds}, about ${sheet.watts.toFixed(1)} W at full white`,
    `Power: 5 V supply, at least ${sheet.supplyAmps5V} A`,
    ...(sheet.connectors ? [`Magnetic contact pairs: ${sheet.connectors}`] : []),
    ...sys.parts.map(p => `• ${p}`), ``,
    `Repair: ${sys.repair}`, `Moving it: ${sys.transport}`,
    ...(sheet.coreRod ? [`Main stems longer than about 4 ft need a hidden metal core rod; the printed pieces slide over it.`] : []), ``,
    `Planning estimate only. Have an electrician review power and wiring before install.`,
  ].join('\n');
}
