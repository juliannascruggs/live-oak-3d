// Bloom generator: a printable, lit floral sculpture that fills a box.
// Local frame (feet): x across (0..W), y up (0..H), z front-to-back (0..D);
// z = 0 is the back face (against a wall when there is one).
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {STYLES, STYLE_ORDER, PALETTES, PLANTERS, PLANTER_COLORS, BED_MM, FT_MM} from './bloom-data.js';

export function rng(seed) {
  let a = seed >>> 0;
  return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
const lerp = (a, b, t) => a + (b - a) * t;
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (a, b, x) => { const t = clamp((x - a) / Math.max(b - a, 1e-4), 0, 1); return t * t * (3 - 2 * t); };
const BED = BED_MM * .9 / FT_MM; // stem pieces: arc length with room for the curve and wall thickness
export const PURPLE = '#8b5cf6';

// Settings for one idea. Flower-level edits live in `flowers[i]`.
export const ideaDefaults = (i = 0) => ({seed: i + 1, style: STYLE_ORDER[i % STYLE_ORDER.length], palette: STYLES[STYLE_ORDER[i % STYLE_ORDER.length]].palette ?? 'quartz', upright: .5,
  fadeAt: .62, fadeLen: .35, lights: null, light: '#ffd9a0', planter: {shape: 'urn', color: 'bone', height: .16, width: 1}, flowers: {}});

// One petal lying along +X, width across Z, cupping toward +Y. Indexed grid (solidify relies on it).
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
function place(g, {tilt = 0, turn = 0, lift = 0, out = 0}) { g.translate(out, 0, 0); g.rotateZ(tilt); g.rotateY(turn); g.translate(0, lift, 0); return g; }

export const BLOOMS = {
  cup(r, R) {
    const parts = [];
    [[5, 1, .32, .35], [7, .78, .62, .55], [8, .55, .95, .8]].forEach(([n, s, tilt, cup], layer) => {
      const off = R() * 6;
      for (let i = 0; i < n; i++) parts.push({geo: place(petal(r * s, r * s * .55, cup), {tilt, turn: (i + off) / n * Math.PI * 2, out: r * .06}), role: 'petal', layer});
    });
    parts.push({geo: new T.SphereGeometry(r * .16, 12, 8).translate(0, r * .14, 0), role: 'center'});
    return {parts, seat: [0, r * .14, 0]};
  },
  star(r, R) {
    const parts = [], n = 5 + Math.floor(R() * 2);
    for (let i = 0; i < n; i++) parts.push({geo: place(petal(r * 1.05, r * .3, -.18, .5), {tilt: .5, turn: i / n * Math.PI * 2}), role: 'petal', layer: 0});
    for (let i = 0; i < 6; i++) {
      const a = i / 6 * Math.PI * 2, s = new T.CylinderGeometry(r * .02, r * .02, r * .5, 6).translate(0, r * .25, 0);
      s.rotateZ(.35); s.rotateY(a); parts.push({geo: s, role: 'center'});
      parts.push({geo: new T.SphereGeometry(r * .045, 8, 6).translate(Math.sin(.35) * r * .5, Math.cos(.35) * r * .5, 0).rotateY(a), role: 'center'});
    }
    parts.push({geo: new T.SphereGeometry(r * .1, 10, 8).translate(0, r * .08, 0), role: 'center'});
    return {parts, seat: [0, r * .08, 0]};
  },
  orb(r, R) { // dahlia / pompon
    const parts = [];
    for (let ring = 0; ring < 6; ring++) {
      const n = 8 + ring * 3, tilt = .15 + ring * .27, len = r * (.95 - ring * .1), off = R();
      for (let i = 0; i < n; i++) parts.push({geo: place(petal(len, len * .28, .55, .9, 5), {tilt, turn: (i + off) / n * Math.PI * 2}).translate(0, r * .25, 0), role: 'petal', layer: ring > 2 ? 1 : 0});
    }
    parts.push({geo: new T.SphereGeometry(r * .18, 12, 8).translate(0, r * .55, 0), role: 'center'});
    return {parts, seat: [0, r * .4, 0]};
  },
  calla(r) {
    const pts = [];
    for (let i = 0; i <= 12; i++) { const t = i / 12; pts.push(new T.Vector2(r * (.08 + .5 * Math.pow(t, 2.2)), r * 1.5 * t)); }
    return {parts: [{geo: new T.LatheGeometry(pts, 24, -.4, Math.PI * 1.75), role: 'petal', layer: 0},
      {geo: new T.CylinderGeometry(r * .05, r * .07, r * .9, 10).translate(0, r * .55, 0), role: 'center'}], seat: [0, r * .4, 0]};
  },
  spray(r, R) {
    const parts = [];
    for (let k = 0; k < 5; k++) {
      const a = k / 5 * Math.PI * 2 + R(), d = k ? r * .55 : 0, h = r * (k ? .2 + R() * .3 : .5), q = r * .38;
      for (let i = 0; i < 5; i++) parts.push({geo: place(petal(q, q * .55, .15), {tilt: .4, turn: i / 5 * Math.PI * 2}).translate(Math.cos(a) * d, h, Math.sin(a) * d), role: 'petal', layer: 0});
      parts.push({geo: new T.SphereGeometry(q * .2, 8, 6).translate(Math.cos(a) * d, h + q * .05, Math.sin(a) * d), role: 'center'});
    }
    return {parts, seat: [0, r * .3, 0]};
  },
  hydrangea(r, R) { // ball of four-petal florets around a milky core that holds the light
    const parts = [], core = r * .5, c = new T.Vector3(0, r * .55, 0), q = new T.Quaternion(), Y = new T.Vector3(0, 1, 0);
    const n = 70;
    for (let i = 0; i < n; i++) {
      const y = 1 - (i + .5) / n * 1.35, rr = Math.sqrt(Math.max(0, 1 - y * y)), a = i * 2.39996 + R() * .2, dir = new T.Vector3(Math.cos(a) * rr, y, Math.sin(a) * rr).normalize();
      const fl = r * (.27 + R() * .06), off = R() * Math.PI;
      const floret = mergeGeometries([0, 1, 2, 3].map(k => place(petal(fl, fl * .75, .12, .2, 3), {tilt: 1.25, turn: off + k * Math.PI / 2})));
      floret.applyQuaternion(q.setFromUnitVectors(Y, dir)); floret.translate(c.x + dir.x * r * .55, c.y + dir.y * r * .55, c.z + dir.z * r * .55);
      parts.push({geo: floret, role: 'petal', layer: 0});
    }
    parts.push({geo: new T.SphereGeometry(core, 14, 10).translate(c.x, c.y, c.z), role: 'center'});
    return {parts, seat: c.toArray()};
  },
  poppy(r, R) { // four broad cupped petals, a second ring inside, dark seed head
    const parts = [], off = R();
    for (let i = 0; i < 4; i++) parts.push({geo: place(petal(r, r * 1.0, .9, .9), {tilt: .45, turn: (i + off) / 4 * Math.PI * 2}), role: 'petal', layer: 0});
    for (let i = 0; i < 4; i++) parts.push({geo: place(petal(r * .8, r * .85, 1.0, .9), {tilt: .25, turn: (i + off + .5) / 4 * Math.PI * 2}), role: 'petal', layer: 1});
    parts.push({geo: new T.SphereGeometry(r * .15, 12, 8).scale(1, .7, 1).translate(0, r * .12, 0), role: 'center'});
    for (let i = 0; i < 10; i++) { const a = i / 10 * Math.PI * 2, s = new T.CylinderGeometry(r * .012, r * .012, r * .2, 5).translate(0, r * .1, 0); s.rotateZ(.7); s.rotateY(a); s.translate(0, r * .08, 0); parts.push({geo: s, role: 'center'}); }
    return {parts, seat: [0, r * .12, 0]};
  },
  ruffle(r, R) { // garden rose / ranunculus: many tight ruffled layers
    const parts = [];
    [[4, .35, .05, 1.1, 1.4], [6, .48, .3, 1, 1.2], [8, .62, .55, .85, 1], [10, .76, .85, .7, .85], [12, .9, 1.15, .55, .7], [13, 1, 1.4, .4, .6]].forEach(([n, s, tilt, cup, curl], layer) => {
      const off = R() * 3;
      for (let i = 0; i < n; i++) parts.push({geo: place(petal(r * s, r * s * .7, cup, curl), {tilt, turn: (i + off) / n * Math.PI * 2, out: r * .04}), role: 'petal', layer: layer > 2 ? 1 : 0});
    });
    parts.push({geo: new T.SphereGeometry(r * .14, 10, 8).translate(0, r * .16, 0), role: 'center'});
    return {parts, seat: [0, r * .16, 0]};
  },
  lace(r, R) { // umbel (Queen Anne's lace): thin rays to small clusters of tiny florets
    const parts = [], n = 13;
    for (let k = 0; k < n; k++) {
      const a = k * 2.39996, d = r * (.25 + .7 * Math.sqrt((k + 1) / n)), h = r * (.55 - .35 * (d / r) ** 2), tip = new T.Vector3(Math.cos(a) * d, h, Math.sin(a) * d);
      const len = tip.length(), ray = new T.CylinderGeometry(r * .018, r * .018, len, 5).translate(0, len / 2, 0);
      ray.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), tip.clone().normalize()));
      const bits = [ray];
      for (let j = 0; j < 7; j++) { const u = R() * Math.PI * 2, w = j ? r * .07 : 0; bits.push(new T.SphereGeometry(r * .045, 7, 5).translate(tip.x + Math.cos(u) * w, tip.y + r * .02 + R() * r * .03, tip.z + Math.sin(u) * w)); }
      parts.push({geo: mergeGeometries(bits.map(g => g.index ? g.toNonIndexed() : g).map(g => { g.deleteAttribute('uv'); return g; })), role: 'petal', layer: 0});
    }
    parts.push({geo: new T.SphereGeometry(r * .08, 10, 8).translate(0, r * .05, 0), role: 'center'});
    return {parts, seat: [0, r * .05, 0]};
  },
};
// Largest flower radius (ft) whose biggest printed part (one petal, or the centre) still fits the bed, measured from the shape itself.
const TYPE_MAX = new Proxy({}, {get(c, type) {
  if (!(type in c)) {
    const spec = BLOOMS[type](1, rng(7)), size = new T.Vector3(); let big = 0;
    for (const part of spec.parts) { part.geo.computeBoundingBox(); big = Math.max(big, ...part.geo.boundingBox.getSize(size).toArray()); }
    c[type] = big ? BED_MM * .92 / FT_MM / big : Infinity;
  }
  return c[type];
}});
const TYPE_SCALE = {cup: 1, star: 1.1, orb: .85, calla: .85, spray: .9, hydrangea: 1.55, poppy: 1, ruffle: 1.05, lace: 1};
function pick(mix, R) {
  const entries = Object.entries(mix), total = entries.reduce((s, [, w]) => s + w, 0);
  let x = R() * total;
  for (const [k, w] of entries) if ((x -= w) <= 0) return k;
  return entries[0][0];
}

// Matte printed plastic whose milkiness comes from a per-vertex `milk` value (1 = milky white blend, 0 = clear colour).
const mats = new Map();
export function plastic(color, glow = 0, glowColor = color) {
  const key = `${color}|${glow.toFixed(2)}|${glowColor}`;
  if (mats.has(key)) return mats.get(key);
  const c = new T.Color(color);
  const m = new T.MeshPhysicalMaterial({color: c, side: T.DoubleSide, roughness: .82, metalness: 0, ior: 1.5,
    transmission: .88, thickness: .1, attenuationColor: c, attenuationDistance: .35, emissive: new T.Color(glowColor), emissiveIntensity: glow, sheen: .15, sheenRoughness: .9, sheenColor: new T.Color('#ffffff')});
  m.onBeforeCompile = sh => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float milk;\nvarying float vMilk;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvMilk = milk;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vMilk;')
      .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = mix(diffuseColor.rgb, mix(diffuseColor.rgb, vec3(1.0), .6), vMilk);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= .3 + .9 * vMilk;')
      .replace('#include <transmission_fragment>', '#include <transmission_fragment>\nmaterial.transmission *= 1.0 - .85 * vMilk;');
  };
  m.customProgramCacheKey = () => 'bloom-milk';
  m.name = `Matte printed ${color}`; m.userData.color = color;
  mats.set(key, m);
  return m;
}
const planterMats = new Map();
function planterMaterial(color) {
  if (!planterMats.has(color)) planterMats.set(color, new T.MeshStandardMaterial({color, roughness: .85, name: `Printed planter ${color}`}));
  return planterMats.get(color);
}

// Plan: deterministic positions only, so it is testable and cheap (also feeds the fuzzy preview).
export function plan(box, s, back = true) {
  const {W, H, D} = box, st = STYLES[s.style] ?? STYLES.abundant, R = rng(s.seed * 9973 + 17);
  const up = clamp(s.upright, 0, 1), pl = s.planter;
  const baseH = clamp(H * pl.height, .3, Math.max(.3, H * .45)), baseR = clamp(Math.min(W * .24, D * .42) * pl.width, .22, Math.min(W, D) / 2 - .02);
  const G = new T.Vector3(W / 2, baseH, back ? clamp(D * .42, baseR, D - baseR * .6) : D / 2);
  const r0 = clamp(Math.min(W, H * .8, D * 2.6) * .115, .2, 2.4);
  const n = Math.round(clamp(st.density * 22 * clamp(W * H / 30, .7, 3.4), 8, 90));
  const tMax = lerp(1.38, .42, up), side = R() < .5 ? -1 : 1;
  const blooms = [];
  for (let i = 0; i < n; i++) {
    const type = pick(st.mix, R), r = Math.min(r0 * lerp(.7, 1.3, R()) * TYPE_SCALE[type], TYPE_MAX[type]);
    const th = tMax * Math.sqrt(R());
    let ph = R() * Math.PI * 2; if (back && Math.sin(ph) < 0 && R() < .6) ph = -ph; // favour the open side
    const f = lerp(.5, 1, Math.pow(R(), .7)), hs = Math.sin(th) / Math.max(Math.sin(tMax), .4);
    const az = Math.sin(ph) > 0 ? D - G.z : G.z;
    let x = G.x + Math.cos(ph) * hs * (W / 2) * f, z = G.z + Math.sin(ph) * hs * az * f;
    let y = G.y + Math.cos(th) * (H - G.y) * f;
    y -= (1 - up) * Math.pow(Math.sin(th), 2) * (H - G.y) * .45 * f;
    if (st.low) { // lush low mound; the 'tall' kinds float above it on long thin stems
      if (st.tall?.includes(type)) y = G.y + (H - G.y) * lerp(.62, .95, R());
      else y = G.y + (y - G.y) * st.low * (type === 'hydrangea' ? .45 : 1);
      if (type === 'hydrangea') { x = G.x + (x - G.x) * .7; if (back) z = lerp(z, D * .7, .5); } // packed low and forward, the base of the mound
    }
    x += side * st.lean * .22 * (W / 2) * ((y - G.y) / Math.max(H - G.y, .1));
    blooms.push({type, r, p: new T.Vector3(x, y, z), seed: Math.floor(R() * 1e9), leaf: R() < st.leaves});
  }
  const keep = b => { const m = b.r * 1.05; b.p.set(clamp(b.p.x, m, W - m), clamp(b.p.y, Math.max(m, G.y + m * .5), H - m), clamp(b.p.z, Math.min(m, D / 2), Math.max(D - m, D / 2))); };
  for (let k = 0; k < 40; k++) {
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const a = blooms[i], b = blooms[j], d = a.p.distanceTo(b.p), need = (a.r + b.r) * (a.type === 'hydrangea' || b.type === 'hydrangea' ? .55 : .72);
      if (d < need && d > 1e-6) { const v = b.p.clone().sub(a.p).multiplyScalar((need - d) / d / 2); a.p.sub(v); b.p.add(v); }
    }
    blooms.forEach(keep);
  }
  return {box: {W, H, D}, back, G, baseH, baseR, r0, stemR: clamp(r0 * .07, .045, .18), blooms};
}

// Which flowers carry a light: forced on/off per flower, then the biggest front-most up to the counter.
export function litSet(P, s) {
  const n = P.blooms.length, want = s.lights == null ? n : clamp(Math.round(s.lights), 0, n);
  const forced = i => s.flowers[i]?.lit;
  const on = new Set(), order = [...Array(n).keys()].filter(i => forced(i) !== false)
    .sort((a, b) => (forced(b) === true) - (forced(a) === true) || (P.blooms[b].r + P.blooms[b].p.z * .05) - (P.blooms[a].r + P.blooms[a].p.z * .05));
  for (const i of order) { if (on.size >= want && forced(i) !== true) break; on.add(i); }
  return on;
}
const fadeFor = (s, i) => ({at: s.flowers[i]?.fadeAt ?? s.fadeAt, len: s.flowers[i]?.fadeLen ?? s.fadeLen});
const milkAt = (f, x) => 1 - smooth(f.at - f.len / 2, f.at + f.len / 2, x);

// Recompute milkiness in place (fade sliders stay instant).
export function applyFade(piece, s) {
  piece.traverse(o => {
    const a = o.geometry?.attributes, b = o.userData.bloom;
    if (!a?.milk || !a.path || b?.flower === undefined) return;
    const f = fadeFor(s, b.flower);
    for (let k = 0; k < a.milk.count; k++) a.milk.setX(k, a.path.getX(k) < 0 ? 1 : milkAt(f, a.path.getX(k)));
    a.milk.needsUpdate = true;
  });
}
function withPath(g, fn) { // path = 0 at the planter .. .8 at the flower base .. 1 at the petal tips; -1 = always milky
  const p = g.attributes.position, path = new Float32Array(p.count), v = new T.Vector3();
  for (let k = 0; k < p.count; k++) path[k] = fn(v.fromBufferAttribute(p, k), k);
  g.setAttribute('path', new T.BufferAttribute(path, 1)); g.setAttribute('milk', new T.BufferAttribute(new Float32Array(p.count).fill(1), 1));
  return g;
}

export function build(box, s, back = true) {
  const P = plan(box, s, back), pal = PALETTES[s.palette] ?? PALETTES.quartz, lit = litSet(P, s);
  const g = new T.Group(); g.name = 'Bloom sculpture';
  const R = rng(s.seed * 31 + 7), up = new T.Vector3(0, 1, 0), front = new T.Vector3(0, 0, 1);
  const stems = [], seats = [];
  // Planter (houses the controller and power).
  const shape = PLANTERS[s.planter.shape] ?? PLANTERS.urn, prof = [new T.Vector2(0, 0)];
  for (let i = 0; i <= 12; i++) { const t = i / 12; prof.push(new T.Vector2(P.baseR * shape.profile(t), P.baseH * t)); }
  prof.push(new T.Vector2(0, P.baseH * .97));
  const planter = new T.Mesh(new T.LatheGeometry(prof, 48), planterMaterial(PLANTER_COLORS[s.planter.color] ?? s.planter.color));
  planter.position.set(P.G.x, 0, P.G.z); planter.name = 'Planter'; planter.userData.bloom = {role: 'planter'}; g.add(planter);
  P.blooms.forEach((b, i) => {
    const on = lit.has(i), color = s.flowers[i]?.color ?? pal.byType?.[b.type] ?? pal.petals[i % pal.petals.length], glowCol = s.flowers[i]?.light ?? s.light;
    const start = P.G.clone().add(new T.Vector3((R() - .5) * P.baseR, 0, (R() - .5) * P.baseR * .6));
    const L = start.distanceTo(b.p);
    const c1 = start.clone().add(up.clone().multiplyScalar(L * .45));
    const c2 = b.p.clone().lerp(start, .25).add(up.clone().multiplyScalar(L * (.12 + (1 - s.upright) * .25)));
    const curve = new T.CubicBezierCurve3(start, c1, c2, b.p), len = curve.getLength(), pieces = Math.max(1, Math.ceil(len / BED));
    const stemColor = '#' + new T.Color(pal.leaves).lerp(new T.Color(color), .3).getHexString(), rad = P.stemR * (b.type === 'lace' ? .5 : b.type === 'spray' ? .7 : .85);
    const TS = 32, RS = 8, sg = withPath(new T.TubeGeometry(curve, TS, rad, RS), (_, k) => Math.floor(k / (RS + 1)) / TS * .8);
    const stem = new T.Mesh(sg, plastic(stemColor)); stem.name = `Stem ${i + 1}`; stem.userData.bloom = {role: 'stem', flower: i}; g.add(stem);
    stems.push({i, curve, len, pieces, rad, on, color: stemColor});
    if (b.leaf) {
      const t = .3 + R() * .3, at = curve.getPointAt(t), tan = curve.getTangentAt(t);
      const lg = withPath(petal(P.r0 * 1.4, P.r0 * .34, .2, .25), () => t * .8);
      const leaf = new T.Mesh(lg, plastic(pal.leaves));
      leaf.position.copy(at); leaf.lookAt(at.clone().add(tan)); leaf.rotateX(R() * Math.PI * 2); leaf.rotateY(-Math.PI / 2 + .6);
      leaf.name = `Leaf ${i + 1}`; leaf.userData.bloom = {role: 'leaf', flower: i, t}; g.add(leaf);
    }
    const spec = BLOOMS[b.type](b.r, rng(b.seed));
    const head = new T.Group(); head.name = `Flower ${i + 1} · ${b.type}`; head.userData.bloom = {role: 'flower', flower: i, type: b.type};
    const petals = [], centers = [];
    for (const part of spec.parts) (part.role === 'center' ? centers : petals).push(part.geo.index ? part.geo.toNonIndexed() : part.geo);
    const pg = withPath(mergeGeometries(petals), v => .8 + .2 * clamp(v.length() / (b.r * 1.1), 0, 1));
    const cg = withPath(mergeGeometries(centers), () => -1);
    const pm = new T.Mesh(pg, plastic(color, on ? .55 : 0, color)), cm = new T.Mesh(cg, plastic(pal.centers, on ? 2.4 : 0, glowCol));
    pm.userData.bloom = cm.userData.bloom = {role: 'flower', flower: i}; pm.name = `${head.name} petals`; cm.name = `${head.name} centre`;
    head.add(pm, cm);
    const face = curve.getTangentAt(1).multiplyScalar(.55).add(front.clone().multiplyScalar(P.back ? .45 : 0)).add(up.clone().multiplyScalar(.25)).normalize();
    head.quaternion.setFromUnitVectors(up, face); head.position.copy(b.p); g.add(head);
    if (on) seats.push({i, p: new T.Vector3(...spec.seat).applyQuaternion(head.quaternion).add(b.p)});
  });
  // Accents from the style: bare curling twigs rising out of the mound, ivy vines spilling over the planter rim.
  const accents = [], st = STYLES[s.style] ?? {}, RA = rng(s.seed * 131 + 3), inBox = v => v.set(clamp(v.x, .06, P.box.W - .06), clamp(v.y, .06, P.box.H - .06), clamp(v.z, .06, P.box.D - .06));
  const accentMesh = (geo, color, name, role, milk = .15) => { const pa = new Float32Array(geo.attributes.position.count).fill(-1); geo.setAttribute('path', new T.BufferAttribute(pa, 1)); geo.setAttribute('milk', new T.BufferAttribute(new Float32Array(pa.length).fill(milk), 1));
    const m = new T.Mesh(geo, plastic(color)); m.name = name; m.userData.bloom = {role}; g.add(m); return m; };
  for (let k = 0; k < (st.twigs ?? 0); k++) {
    const s0 = P.G.clone().add(new T.Vector3((RA() - .5) * P.baseR, 0, (RA() - .5) * P.baseR * .5)), top = P.box.H * lerp(.72, .97, RA()), sway = (RA() - .5) * P.box.W * .7, ph = RA() * 6, pts = [];
    for (let j = 0; j <= 10; j++) { const t = j / 10; pts.push(new T.Vector3(s0.x + sway * t * t + Math.sin(ph + t * 5) * .15 * t, lerp(s0.y, top, t), s0.z + Math.cos(ph + t * 4) * .1 * t + (P.back ? .08 * t : 0))); }
    const end = pts[pts.length - 1], cr = lerp(.18, .35, RA()), dirx = sway >= 0 ? 1 : -1; // tendril curl at the tip
    for (let j = 1; j <= 10; j++) { const a = j / 10 * Math.PI * 1.6, rr = cr * (1 - j / 14); pts.push(new T.Vector3(end.x + dirx * (Math.sin(a) * rr), end.y + (1 - Math.cos(a)) * rr * .9 - (j > 6 ? .05 * (j - 6) : 0), end.z + Math.sin(a * .5) * .06)); }
    pts.forEach(inBox);
    const curve = new T.CatmullRomCurve3(pts), rad = Math.max(P.stemR * .32, .018);
    accentMesh(new T.TubeGeometry(curve, 80, rad, 6), '#6b4a33', `Twig ${k + 1}`, 'twig');
    accents.push({kind: 'twig', k, curve, len: curve.getLength(), rad, leaves: []});
  }
  for (let k = 0; k < (st.vines ?? 0) * 2; k++) {
    const a = P.back ? lerp(.08, .92, (k + RA() * .8) / (st.vines * 2)) * Math.PI : (k / (st.vines * 2) + RA() * .2) * Math.PI * 2, dir = new T.Vector3(Math.cos(a), 0, Math.sin(a));
    const rim = P.G.clone().add(dir.clone().multiplyScalar(P.baseR * .9)), reach = lerp(.35, .7, RA());
    const pts = [rim.clone().add(new T.Vector3(0, -.02, 0)), rim.clone().add(dir.clone().multiplyScalar(reach * .45)).add(new T.Vector3(0, .12, 0)),
      rim.clone().add(dir.clone().multiplyScalar(reach * .8)).setY(P.baseH * .6), rim.clone().add(dir.clone().multiplyScalar(reach)).setY(Math.max(.06, P.baseH * lerp(0, .15, RA())))].map(inBox);
    const curve = new T.CatmullRomCurve3(pts), rad = Math.max(P.stemR * .3, .016);
    accentMesh(new T.TubeGeometry(curve, 40, rad, 6), pal.leaves, `Vine ${k + 1}`, 'vine');
    const leaves = [];
    for (let t = .08; t < .99; t += .09) {
      const at = curve.getPointAt(t), lg = place(petal(P.r0 * .7, P.r0 * .6, .1, .3, 4), {tilt: 0, turn: 0});
      const lm = accentMesh(lg, pal.leaves, `Vine ${k + 1} leaf`, 'vine-leaf', .1);
      lm.position.copy(at); lm.lookAt(at.clone().add(curve.getTangentAt(t))); lm.rotateX((t * 13 % 2) > 1 ? 1 : -1); lm.rotateY(-Math.PI / 2 + .4);
      leaves.push(lg);
    }
    accents.push({kind: 'vine', k, curve, len: curve.getLength(), rad, leaves});
  }
  // Light positions (toggle in the dialog).
  const markers = new T.Group(); markers.name = 'Light positions';
  const dot = new T.MeshBasicMaterial({color: '#fff3b0', toneMapped: false, depthTest: false, transparent: true, opacity: .95});
  const halo = new T.MeshBasicMaterial({color: '#ffd36b', toneMapped: false, depthTest: false, transparent: true, opacity: .25});
  const ms = clamp(P.r0 * .1, .05, .18);
  for (const {p} of seats) { const a = new T.Mesh(new T.SphereGeometry(ms, 10, 8), dot), h = new T.Mesh(new T.SphereGeometry(ms * 2.4, 12, 8), halo); a.position.copy(p); h.position.copy(p); a.renderOrder = h.renderOrder = 20; markers.add(a, h); }
  g.add(markers);
  if (seats.length) { // a few real lights so the glow spills onto the room
    const k = Math.min(3, seats.length);
    for (let c = 0; c < k; c++) {
      const part = seats.filter((_, j) => j % k === c), mid = part.reduce((a, x) => a.add(x.p), new T.Vector3()).divideScalar(part.length);
      const l = new T.PointLight(s.light, 5 * Math.max(1, P.box.H / 6) * Math.min(1, seats.length / 12 + .3), P.box.H * 2.2, 1.6);
      l.position.copy(mid).add(new T.Vector3(0, 0, .3)); l.name = 'Sculpture glow'; g.add(l);
    }
  }
  g.userData.bloom = {plan: P, stems, lit: [...lit], seats, accents};
  applyFade(g, s);
  return g;
}

// --- Shopping list -------------------------------------------------------
export function shopping(P, stems, PARTS) {
  const lit = stems.filter(x => x.on), lights = lit.length, M = 1 / 3.2808;
  const wireM = Math.ceil(lit.reduce((t, x) => t + x.len * M + .35, 0));
  const tubes = stems.reduce((t, x) => t + Math.ceil(x.len * 12 / 34), 0); // 36 in tubes, 2 in kept for sleeving
  const amps = lights * .075, small = amps <= 4;
  const rows = [
    {part: PARTS.pixel, qty: Math.max(1, Math.ceil(lights / 10)), note: `${lights} lights (${Math.ceil(lights / 10) * 10 - lights} spare)`},
    {part: PARTS.wire, qty: Math.max(1, wireM), note: `${wireM} m for ${lit.length} lit stems`},
    {part: PARTS.spine, qty: Math.max(1, Math.ceil(tubes / 5)), note: `${tubes} spine lengths for ${stems.length} stems`},
    {part: PARTS.plug, qty: lit.length, note: 'one per lit stem'},
    {part: PARTS.driver, qty: 1, note: 'controller'},
    small ? {part: PARTS.supplySmall, qty: 1, note: `${amps.toFixed(1)} A at full white`} : {part: PARTS.supplyBig, qty: Math.ceil(amps / 8.25), note: `${amps.toFixed(1)} A at full white`},
  ];
  return {rows, lights, amps, total: rows.reduce((t, r) => t + r.qty * r.part.each, 0)};
}

// --- Printable pieces (millimetres) ----------------------------------------
// Thicken an open indexed surface into a closed shell.
export function solidify(src, mm) {
  const g = src.index ? src : mergeVerticesSimple(src);
  const p = g.attributes.position, n = (g.attributes.normal ?? (g.computeVertexNormals(), g.attributes.normal)), idx = g.index.array, N = p.count, h = mm / 2;
  const pos = new Float32Array(N * 6);
  for (let k = 0; k < N; k++) for (let s = 0; s < 2; s++) { const d = s ? -h : h; for (let c = 0; c < 3; c++) pos[(k + s * N) * 3 + c] = p.array[k * 3 + c] + n.array[k * 3 + c] * d; }
  const out = [], edges = new Map();
  for (let t = 0; t < idx.length; t += 3) {
    const [a, b, c] = [idx[t], idx[t + 1], idx[t + 2]];
    out.push(a, b, c, c + N, b + N, a + N);
    for (const [x, y] of [[a, b], [b, c], [c, a]]) { const k = x < y ? `${x},${y}` : `${y},${x}`; edges.set(k, edges.has(k) ? null : [x, y]); }
  }
  for (const e of edges.values()) if (e) { const [x, y] = e; out.push(y, x, x + N, y, x + N, y + N); }
  const r = new T.BufferGeometry(); r.setAttribute('position', new T.BufferAttribute(pos, 3)); r.setIndex(out); r.computeVertexNormals();
  return r;
}
function mergeVerticesSimple(g) {
  const p = g.attributes.position, map = new Map(), verts = [], idx = [];
  for (let k = 0; k < p.count; k++) {
    const key = `${p.getX(k).toFixed(5)},${p.getY(k).toFixed(5)},${p.getZ(k).toFixed(5)}`;
    if (!map.has(key)) { map.set(key, verts.length / 3); verts.push(p.getX(k), p.getY(k), p.getZ(k)); }
    idx.push(map.get(key));
  }
  const r = new T.BufferGeometry(); r.setAttribute('position', new T.Float32BufferAttribute(verts, 3)); r.setIndex(idx); r.computeVertexNormals();
  return r;
}
// Hollow swept tube piece (closed solid): outer radius ro, bore ri, along curve from u0..u1.
export function tubePiece(curve, u0, u1, ro, ri, seg = 16, rad = 16) {
  const F = curve.computeFrenetFrames(64, false), pos = [], idx = [], ring = rad;
  const frameAt = u => { const k = Math.min(63, Math.round(u * 63)); return [F.normals[k], F.binormals[k]]; };
  for (let s = 0; s <= seg; s++) {
    const u = lerp(u0, u1, s / seg), c = curve.getPointAt(u), [Nn, B] = frameAt(u);
    for (const r of [ro, ri]) for (let j = 0; j < ring; j++) { const a = j / ring * Math.PI * 2, d = Nn.clone().multiplyScalar(Math.cos(a)).add(B.clone().multiplyScalar(Math.sin(a))); pos.push(c.x + d.x * r, c.y + d.y * r, c.z + d.z * r); }
  }
  const at = (s, w, j) => s * ring * 2 + w * ring + (j % ring);
  for (let s = 0; s < seg; s++) for (let j = 0; j < ring; j++) {
    idx.push(at(s, 0, j), at(s + 1, 0, j), at(s + 1, 0, j + 1), at(s, 0, j), at(s + 1, 0, j + 1), at(s, 0, j + 1));
    idx.push(at(s, 1, j), at(s + 1, 1, j + 1), at(s + 1, 1, j), at(s, 1, j), at(s, 1, j + 1), at(s + 1, 1, j + 1));
  }
  for (const [s, f] of [[0, 1], [seg, -1]]) for (let j = 0; j < ring; j++) {
    const a = at(s, 0, j), b = at(s, 0, j + 1), c = at(s, 1, j + 1), d = at(s, 1, j);
    if (f > 0) idx.push(a, b, c, a, c, d); else idx.push(a, c, b, a, d, c);
  }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
// Annular sector shell (planter wall section / lid ring / floor wedge), closed solid. r(y) gives outer radius.
export function annulus(rOut, wall, y0, y1, a0, a1, rows = 8, cols = 24) {
  const pos = [], idx = [], W = cols + 1;
  for (let k = 0; k < 2; k++) for (let i = 0; i <= rows; i++) { const y = lerp(y0, y1, i / rows), r = rOut(y) - (k ? wall : 0); for (let j = 0; j <= cols; j++) { const a = lerp(a0, a1, j / cols); pos.push(Math.cos(a) * r, y, Math.sin(a) * r); } }
  const at = (k, i, j) => k * (rows + 1) * W + i * W + j, quad = (a, b, c, d) => idx.push(a, b, c, a, c, d);
  for (let i = 0; i < rows; i++) for (let j = 0; j < cols; j++) { quad(at(0, i, j), at(0, i + 1, j), at(0, i + 1, j + 1), at(0, i, j + 1)); quad(at(1, i, j), at(1, i, j + 1), at(1, i + 1, j + 1), at(1, i + 1, j)); }
  for (let j = 0; j < cols; j++) { quad(at(0, 0, j), at(0, 0, j + 1), at(1, 0, j + 1), at(1, 0, j)); quad(at(0, rows, j), at(1, rows, j), at(1, rows, j + 1), at(0, rows, j + 1)); }
  const full = Math.abs(a1 - a0 - Math.PI * 2) < 1e-6;
  if (!full) for (let i = 0; i < rows; i++) { quad(at(0, i, 0), at(1, i, 0), at(1, i + 1, 0), at(0, i + 1, 0)); quad(at(0, i, cols), at(0, i + 1, cols), at(1, i + 1, cols), at(1, i, cols)); }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
