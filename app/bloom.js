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
  fadeAt: .62, fadeLen: .35, lights: null, light: '#ffd9a0', planter: {heightIn: 18}, flowers: {}});

// One petal lying along +X, width across Z, cupping toward +Y. Indexed grid (solidify relies on it).
// o.ruffle: rim wave (fraction of length), o.tip: 0 round .. 1 pointed, o.bend: tip rolls back, o.twist: radians along the petal.
function petal(len, wid, cup = .25, curl = .35, seg = 7, o = {}) {
  const {ruffle = 0, freq = 3, tip = 0, bend = 0, twist = 0, round = 0, notch = 0} = o, ph = len * 37.3 % 6.28;
  const g = new T.PlaneGeometry(1, 1, ruffle ? 8 : 4, seg), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const u = p.getX(i), v = p.getY(i) + .5;
    const prof = round ? Math.pow(Math.sin(Math.PI * Math.pow(v, .8)), lerp(1, .45, round)) : tip ? Math.sin(Math.PI * Math.pow(v, .62)) * (1 - tip * .5 * v * v) : Math.sin(Math.PI * Math.pow(v, .75)) * (v > .9 ? (1 - v) * 6 + .4 : 1);
    const w = prof * wid, rim = Math.min(1, Math.pow(Math.abs(u) * 2, 2) * .7 + Math.pow(v, 4) * .6) * v;
    let y = cup * len * v * v + u * u * wid * curl * 2 - bend * len * Math.pow(Math.max(0, v - .55), 2) * 2.5;
    y += ruffle * len * Math.sin(freq * Math.PI * u * 2 + v * 9 + ph) * rim;
    let z = u * w; const a = twist * v, cy = Math.cos(a), sy = Math.sin(a);
    p.setXYZ(i, v * len * (1 - notch * Math.exp(-u * u * 60) * Math.pow(v, 10)), y * cy - z * sy, y * sy + z * cy);
  }
  g.computeVertexNormals();
  // Keep the original length coordinate through rotation, translation and merging.
  g.setAttribute('petalT', new T.BufferAttribute(g.attributes.uv.array.filter((_, i) => i % 2), 1));
  return g;
}
function petalAxis(g, fn) {
  const p=g.attributes.position, values=new Float32Array(p.count);
  for(let i=0;i<p.count;i++) values[i]=fn(p,i);
  g.setAttribute('petalT',new T.BufferAttribute(values,1));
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
    return {parts: [{geo: petalAxis(new T.LatheGeometry(pts, 24, -.4, Math.PI * 1.75), (p,i)=>clamp(p.getY(i)/pts.at(-1).y,0,1)), role: 'petal', layer: 0},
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
    for (let i = 0; i < 4; i++) parts.push({geo: place(petal(r, r * 1.3, .18, .35, 8, {round: 1, ruffle: .05}), {tilt: .3, turn: (i + off) / 4 * Math.PI * 2}), role: 'petal', layer: 0});
    for (let i = 0; i < 4; i++) parts.push({geo: place(petal(r * .7, r * .95, .25, .4, 8, {round: 1, ruffle: .05}), {tilt: .42, turn: (i + off + .5) / 4 * Math.PI * 2}), role: 'petal', layer: 1});
    parts.push({geo: new T.SphereGeometry(r * .15, 12, 8).scale(1, .7, 1).translate(0, r * .14, 0), role: 'center'});
    for (let i = 0; i < 28; i++) { const a = i / 28 * Math.PI * 2, s = new T.CylinderGeometry(r * .012, r * .012, r * .24, 4).translate(0, r * .12, 0); s.rotateZ(.75 + (i % 3) * .12); s.rotateY(a); s.translate(0, r * .06, 0); parts.push({geo: s, role: 'center'});
      parts.push({geo: new T.SphereGeometry(r * .022, 5, 4).translate(Math.sin(.75 + (i % 3) * .12) * r * .24, r * .06 + Math.cos(.75 + (i % 3) * .12) * r * .24, 0).rotateY(a), role: 'center'}); }
    return {parts, seat: [0, r * .12, 0]};
  },
  ruffle(r, R) { // garden rose / ranunculus: many tight ruffled layers
    const parts = [];
    [[4, .35, .05, 1.1, 1.4], [6, .48, .3, 1, 1.2], [8, .62, .55, .85, 1], [10, .76, .85, .7, .85], [12, .9, 1.15, .55, .7], [13, 1, 1.4, .4, .6]].forEach(([n, s, tilt, cup, curl], layer) => {
      const off = R() * 3;
      for (let i = 0; i < n; i++) parts.push({geo: place(petal(r * s, r * s * .85, cup, curl, 7, {round: 1, ruffle: .02}), {tilt, turn: (i + off) / n * Math.PI * 2 + layer * .4, out: r * .04}), role: 'petal', layer: layer > 2 ? 1 : 0});
    });
    for (let i = 0; i < 9; i++) parts.push({geo: place(petal(r * (.22 + i * .025), r * (.3 + i * .03), 1.4, 1.8, 6, {round: 1}), {tilt: 1.45 - i * .02, turn: i * 2.39996, out: r * .01}).translate(0, r * .08, 0), role: 'petal', layer: 1});
    parts.push({geo: new T.SphereGeometry(r * .1, 10, 8).translate(0, r * .14, 0), role: 'center'});
    return {parts, seat: [0, r * .14, 0]};
  },
  lace(r, R) { // umbel (Queen Anne's lace): thin rays to small clusters of tiny florets
    const parts = [], n = 13;
    for (let k = 0; k < n; k++) {
      const a = k * 2.39996, d = r * (.25 + .7 * Math.sqrt((k + 1) / n)), h = r * (.55 - .35 * (d / r) ** 2), tip = new T.Vector3(Math.cos(a) * d, h, Math.sin(a) * d);
      const len = tip.length(), ray = new T.CylinderGeometry(r * .018, r * .018, len, 5).translate(0, len / 2, 0);
      ray.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), tip.clone().normalize()));
      const bits = [petalAxis(ray,()=>0)];
      for (let j = 0; j < 7; j++) { const u = R() * Math.PI * 2, w = j ? r * .07 : 0; bits.push(petalAxis(new T.SphereGeometry(r * .045, 7, 5),(p,i)=>.5+p.getY(i)/(r*.09)).translate(tip.x + Math.cos(u) * w, tip.y + r * .02 + R() * r * .03, tip.z + Math.sin(u) * w)); }
      parts.push({geo: mergeGeometries(bits.map(g => g.index ? g.toNonIndexed() : g).map(g => { g.deleteAttribute('uv'); return g; })), role: 'petal', layer: 0});
    }
    parts.push({geo: new T.SphereGeometry(r * .08, 10, 8).translate(0, r * .05, 0), role: 'center'});
    return {parts, seat: [0, r * .05, 0]};
  },
  // --- trend library (Dec 16 2026 research): species-true forms, every head can be a bud (o < .3), half open or open ---
  tulip(r, R, o = 1) { // two whorls of three pointed tepals, cupped and upright
    const parts = [], off = R() * .4;
    for (let layer = 0; layer < 2; layer++) for (let i = 0; i < 3; i++) {
      const len = r * (layer ? 1 : 1.1) * lerp(.9, 1.1, R()), kind = R();
      parts.push({geo: place(petal(len, len * lerp(.55, .75, kind), .55, .95, 7, {tip: kind > .75 ? lerp(.4, .8, kind) : 0, round: kind > .75 ? 0 : .7, bend: lerp(.02, .14, R()) * o, ruffle: kind > .8 ? .04 : .008, twist: (R() - .5) * .2}), {tilt: lerp(1.45, layer ? 1.08 : .86, o), turn: (i / 3 + layer / 6) * Math.PI * 2 + off, out: r * .04}), role: 'petal', layer});
    }
    parts.push({geo: new T.CylinderGeometry(r * .06, r * .08, r * .4, 8).translate(0, r * .2, 0), role: 'center'});
    for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2, st = new T.CylinderGeometry(r * .014, r * .014, r * .3, 5).translate(0, r * .15, 0); st.rotateZ(.25); st.rotateY(a); parts.push({geo: st, role: 'center'}); }
    return {parts, seat: [0, r * .18, 0]};
  },
  narcissus(r, R, o = 1) { // six pointed tepals around a glowing trumpet
    const parts = [], off = R();
    for (let i = 0; i < 6; i++) parts.push({geo: place(petal(r, r * .62, .1, .3, 6, {round: .6, tip: 0, twist: (R() - .5) * .3}), {tilt: lerp(1.35, .16, o), turn: (i + off) / 6 * Math.PI * 2}), role: 'petal', layer: 0});
    const pts = []; for (let i = 0; i <= 8; i++) { const t = i / 8; pts.push(new T.Vector2(r * (.12 + .12 * t + .2 * Math.pow(t, 5)), r * .65 * t * lerp(.5, 1, o))); }
    parts.push({geo: new T.LatheGeometry(pts, 20), role: 'center', open: true});
    return {parts, seat: [0, r * .12, 0]};
  },
  orchid(r, R, o = 1) { // three narrow sepals, two broad round petals, a cupped lip and the column
    const parts = [], t0 = lerp(1.2, .12, o);
    for (const a of [Math.PI / 2, Math.PI / 2 + 2.1, Math.PI / 2 - 2.1]) parts.push({geo: place(petal(r, r * .38, .12, .3, 6, {tip: .45, twist: (R() - .5) * .3}), {tilt: t0, turn: a}), role: 'petal', layer: 0});
    for (const a of [Math.PI / 2 + 1.05, Math.PI / 2 - 1.05]) parts.push({geo: place(petal(r * .92, r * .95, .18, .25, 6, {ruffle: .025}), {tilt: t0 + .05, turn: a}), role: 'petal', layer: 1});
    parts.push({geo: place(petal(r * .55, r * .5, 1.1, 1.3, 6, {ruffle: .03, freq: 4}), {tilt: t0 + .35, turn: -Math.PI / 2}), role: 'petal', layer: 1});
    parts.push({geo: new T.SphereGeometry(r * .1, 10, 8).scale(1, .8, 1.4).translate(0, r * .1, r * .05), role: 'center'});
    return {parts, seat: [0, r * .08, 0]};
  },
  peony(r, R, o = 1) { // broad guard petals, then a ruffled dome of many petals
    const parts = [], off = R() * 6;
    for (let i = 0; i < 6; i++) parts.push({geo: place(petal(r, r * 1.1, .7, .95, 9, {ruffle: .035, round: 1}), {tilt: lerp(1.3, .38, o), turn: (i + off) / 6 * Math.PI * 2, out: r * .05}), role: 'petal', layer: 0});
    [[10, .82, .75], [12, .68, 1.0], [13, .55, 1.2], [12, .42, 1.38], [8, .3, 1.5]].forEach(([n, s, tilt], k) => {
      const of2 = R() * 3;
      for (let i = 0; i < n; i++) parts.push({geo: place(petal(r * s * .8, r * s * 1.25, .6, 1.4, 9, {ruffle: .045, freq: 2, round: 1}), {tilt: lerp(1.5, tilt, o), turn: (i + of2) / n * Math.PI * 2, out: r * .05}), role: 'petal', layer: k > 1 ? 1 : 0});
    });
    for (let i = 0; i < 22; i++) parts.push({geo: place(petal(r * (.3 + (i % 4) * .04), r * .38, 1.1, 1.6, 6, {ruffle: .09, round: 1}), {tilt: 1.15 + (i % 3) * .12, turn: i * 2.39996, out: r * (.02 + (i % 5) * .02)}).translate(0, r * .2, 0), role: 'petal', layer: 1});
    parts.push({geo: new T.SphereGeometry(r * .13, 10, 8).translate(0, r * .18, 0), role: 'center'});
    return {parts, seat: [0, r * .18, 0]};
  },
  allium(r, R) { // a sphere of tiny six-pointed florets on radiating stalks around a lit core
    const sectors = Array.from({length: 8}, () => []), c = new T.Vector3(0, r, 0), q = new T.Quaternion(), Y = new T.Vector3(0, 1, 0), n = 80;
    for (let i = 0; i < n; i++) {
      const y = 1 - (i + .5) / n * 1.8, rr = Math.sqrt(Math.max(0, 1 - y * y)), a = i * 2.39996, dir = new T.Vector3(Math.cos(a) * rr, y, Math.sin(a) * rr).normalize();
      const fl = r * .24, bits = [0, 1, 2, 3, 4, 5].map(k => place(petal(fl, fl * .42, .35, .3, 3, {tip: .6}), {tilt: .7, turn: k / 6 * Math.PI * 2 + R()}));
      bits.push(petalAxis(new T.CylinderGeometry(r * .012, r * .012, r * .8, 4),()=>0).translate(0, -r * .4, 0));
      const f = mergeGeometries(bits.map(g => { g = g.index ? g.toNonIndexed() : g; g.deleteAttribute('uv'); return g; }));
      f.applyQuaternion(q.setFromUnitVectors(Y, dir)); f.translate(c.x + dir.x * r * .85, c.y + dir.y * r * .85, c.z + dir.z * r * .85);
      sectors[Math.floor(((Math.atan2(dir.z, dir.x) + Math.PI) / (Math.PI * 2)) * 8) % 8].push(f);
    }
    const parts = sectors.filter(x => x.length).map(x => ({geo: mergeGeometries(x), role: 'petal', layer: 0}));
    parts.push({geo: new T.SphereGeometry(r * .28, 14, 10).translate(c.x, c.y, c.z), role: 'center'});
    return {parts, seat: c.toArray()};
  },
  blossom(r, R, o = 1) { // cherry / magnolia: five rounded cupped petals and a tuft of stamens
    const parts = [], off = R();
    for (let i = 0; i < 5; i++) parts.push({geo: place(petal(r, r * 1.0, .18, .3, 7, {ruffle: .015, round: 1, notch: .12}), {tilt: lerp(1.38, .18, o), turn: (i + off) / 5 * Math.PI * 2}), role: 'petal', layer: 0});
    for (let i = 0; i < 10; i++) { const a = i / 10 * Math.PI * 2, st = new T.CylinderGeometry(r * .012, r * .012, r * .35, 4).translate(0, r * .17, 0); st.rotateZ(.4); st.rotateY(a); parts.push({geo: st, role: 'center'}); }
    parts.push({geo: new T.SphereGeometry(r * .1, 8, 6).translate(0, r * .08, 0), role: 'center'});
    return {parts, seat: [0, r * .08, 0]};
  },
  cosmos(r, R, o = 1) { // eight broad flat petals with notched tips around a disc
    const parts = [], off = R();
    for (let i = 0; i < 8; i++) parts.push({geo: place(petal(r, r * .62, .05, .2, 6, {ruffle: .03, freq: 5, round: .8, notch: .08, twist: (R() - .5) * .3}), {tilt: lerp(1.2, .08, o), turn: (i + off) / 8 * Math.PI * 2, out: r * .1}), role: 'petal', layer: 0});
    parts.push({geo: new T.SphereGeometry(r * .2, 12, 8).scale(1, .45, 1).translate(0, r * .04, 0), role: 'center'});
    return {parts, seat: [0, r * .05, 0]};
  },
  raceme(r, R) { // wisteria: a hanging chain of small cupped florets, wide at the shoulder, tapering to a bud tip (+Y = down the chain)
    const L = r * 3, parts = [];
    for (let s = 0; s < 4; s++) {
      const bits = [petalAxis(new T.CylinderGeometry(r * .025, r * .025, L / 4, 5),()=>0).translate(0, L * (s + .5) / 4, 0)];
      for (let k = 0; k < 8; k++) {
        const y = L * (s + (k + R() * .6) / 8) / 4, t = y / L, rad = r * (.42 * (1 - t) + .1), a = k * 2.39996 + s, fl = r * (.34 - .17 * t);
        for (let j = 0; j < 4; j++) bits.push(place(petal(fl, fl * .85, .6, .7, 3), {tilt: -.2, turn: j * 1.57}).translate(rad, 0, 0).rotateY(a).translate(0, y, 0));
      }
      parts.push({geo: mergeGeometries(bits.map(g => { g = g.index ? g.toNonIndexed() : g; g.deleteAttribute('uv'); return g; })), role: 'petal', layer: 0});
    }
    parts.push({geo: new T.SphereGeometry(r * .12, 10, 8).translate(0, r * .3, 0), role: 'center'});
    return {parts, seat: [0, r * .3, 0]};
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
const TYPE_SCALE = {cup: 1, star: 1.1, orb: .85, calla: .85, spray: .9, hydrangea: 1.55, poppy: 1, ruffle: 1.05, lace: 1,
  tulip: 1.1, narcissus: .85, orchid: .95, peony: 1.25, allium: .9, blossom: .8, cosmos: .75, raceme: .9};
function pick(mix, R) {
  const entries = Object.entries(mix), total = entries.reduce((s, [, w]) => s + w, 0);
  let x = R() * total;
  for (const [k, w] of entries) if ((x -= w) <= 0) return k;
  return entries[0][0];
}

// Matte printed plastic whose milkiness comes from a per-vertex `milk` value (1 = milky white blend, 0 = clear colour).
const mats = new Map();
export function plastic(color, glow = 0, glowColor = color, gradient = false, petalFade = false) {
  const key = `${color}|${glow.toFixed(2)}|${glowColor}|${gradient}|${petalFade}`;
  if (mats.has(key)) return mats.get(key);
  const c = new T.Color(color);
  const m = new T.MeshPhysicalMaterial({color: gradient?'#ffffff':c, vertexColors:gradient, side: T.DoubleSide, roughness: .82, metalness: 0, ior: 1.5,
    transmission: petalFade ? .36 : .88, thickness: .1, attenuationColor: c, attenuationDistance: .35, emissive: new T.Color(glowColor), emissiveIntensity: petalFade ? glow * .22 : glow, sheen: .15, sheenRoughness: .9, sheenColor: new T.Color('#ffffff')});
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
const STEEL = new T.MeshStandardMaterial({color: '#161617', metalness: .65, roughness: .42, name: 'Black steel base'});
const planterMats = new Map();
function planterMaterial(color) {
  if (!planterMats.has(color)) planterMats.set(color, new T.MeshStandardMaterial({color, roughness: .85, name: `Printed planter ${color}`}));
  return planterMats.get(color);
}

// Plan: deterministic positions only, so it is testable and cheap (also feeds the fuzzy preview).
export function plan(box, s, back = true) {
  const {W, H, D} = box, style = STYLES[s.style] ?? STYLES.garden, st = {...style,density:style.density*(s.densityScale??1)}, R = rng(s.seed * 9973 + 17);
  const up = clamp(s.upright, 0, 1), pl = s.planter;
  // Base: black steel, always the full W x D of the drawn box; only its height is chosen (inches).
  const baseH = clamp((pl.heightIn ?? 18) / 12, 1 / 12, Math.max(1 / 12, H - 1)), baseR = Math.min(W, D) / 2;
  const G = new T.Vector3(W / 2, baseH, D / 2);
  const r0 = clamp(Math.min(W, H * .8, D * 2.6) * .115, .2, 2.4);
  if (st.form && st.form !== 'mound') return planForm(box, s, back, st, R, {G, baseH, baseR, r0, up});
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
    blooms.push({type, r, p: new T.Vector3(x, y, z), seed: Math.floor(R() * 1e9), leaf: R() < st.leaves, open: stage(R, type)});
  }
  const keep = b => { const m = b.r * (REACH[b.type] ?? 1.05); b.p.set(clamp(b.p.x, m, W - m), clamp(b.p.y, Math.max(m, G.y + m * .5), H - m), clamp(b.p.z, Math.min(m, D / 2), Math.max(D - m, D / 2))); };
  for (let k = 0; k < 40; k++) {
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const a = blooms[i], b = blooms[j], d = a.p.distanceTo(b.p), need = (a.r + b.r) * (a.type === 'hydrangea' || b.type === 'hydrangea' ? .55 : .72);
      if (d < need && d > 1e-6) { const v = b.p.clone().sub(a.p).multiplyScalar((need - d) / d / 2); a.p.sub(v); b.p.add(v); }
    }
    blooms.forEach(keep);
  }
  if(s.heightScale!=null)for(const b of blooms)b.p.y=Math.min(H-b.r,G.y+(b.p.y-G.y)*s.heightScale);
  return {box: {W, H, D}, back, G, baseH, baseR, baseW: W, baseD: D, r0, stemR: clamp(r0 * .07, .045, .18), blooms};
}


// How far a head's petals reach past its radius (keeps open peonies and tulips inside the box).
const REACH = {peony: 1.35, tulip: 1.3, poppy: 1.3, hydrangea: 1.2};
// Bud / half-open / open mix (research: mixed stages read as grown, not manufactured).
const OPENS = new Set(['tulip', 'narcissus', 'orchid', 'peony', 'blossom', 'cosmos']);
const stage = (R, type) => { const x = R(); return !OPENS.has(type) ? 1 : x < (type === 'peony' ? .08 : .14) ? .12 : x < (type === 'peony' ? .2 : .36) ? .55 : 1; };
const inside = (v, W, H, D, m, floor) => v.set(clamp(v.x, m, W - m), clamp(v.y, floor, H - m), clamp(v.z, Math.min(m, D / 2), Math.max(D - m, D / 2)));

// Silhouette-first forms from the Dec 16 2026 trend research. The shape is built before any flower is placed.
function planForm(box, s, back, st, R, {G, baseH, baseR, r0, up}) {
  const {W, H, D} = box, blooms = [], branches = [], side = R() < .5 ? -1 : 1, top = H - G.y, zf = back ? D * .62 : D / 2;
  const add = (type, r, p, extra = {}) => blooms.push({type, r: Math.min(r * TYPE_SCALE[type], TYPE_MAX[type] * (st.oversize ?? 1)), p, seed: Math.floor(R() * 1e9), leaf: R() < st.leaves, open: stage(R, type), ...extra});
  const branch = (pts, rad = 1) => { const m = r0 * .9, c = new T.CubicBezierCurve3(pts[0], ...pts.slice(1).map(p => inside(p, W, H, D, m, G.y + .2))); branches.push({curve: c, rad}); return branches.length - 1; };
  const foot = () => new T.Vector3(G.x + (R() - .5) * W * .3, G.y, lerp(G.z, zf, .5) + (R() - .5) * D * .2);
  const V = (x, y, z) => new T.Vector3(x, y, z);
  const along = (k, t0, t1, n, type, rs, extra = {}) => { // flowers set along a branch, alternating sides, bigger near the base of the spray
    const c = branches[k].curve;
    for (let j = 0; j < n; j++) {
      const t = lerp(t0, t1, (j + R() * .5) / n), p = c.getPointAt(t), tan = c.getTangentAt(t), side2 = j % 2 ? 1 : -1;
      const out = new T.Vector3().crossVectors(tan, V(0, 0, 1)).normalize().multiplyScalar(side2).add(V(0, 0, back ? .7 : (R() - .5))).normalize();
      const r = r0 * rs * lerp(1.15, .7, (t - t0) / Math.max(t1 - t0, .01)) * lerp(.85, 1.1, R());
      add(type, r, p.clone().add(out.clone().multiplyScalar(r * .35)), {branch: k, t, face: out, ...extra});
    }
    const tip = c.getPointAt(1), tt = c.getTangentAt(1); add(type, r0 * rs * .6, tip.clone().add(tt.clone().multiplyScalar(r0 * rs * .2)), {branch: k, t: 1, face: tt, open: .12});
  };
  const mix = () => pick(st.mix, R);
  const dens = clamp(st.density * Math.sqrt(W * H / 20), .6, 2.6);
  // A packed bouquet mass (Julianna's reference, Dec 18 2026): heads touch and hide each other on a domed shell,
  // a second inner shell fills every gap, no stems or air visible. Low band = filler/hydrangea, crown = focal heads.
  const mound = ({cx = G.x, hf = .55, wf = .96, df = .95, mixIn = st.mix, scale = 1} = {}) => {
    const a = W / 2 * wf, c = Math.max(D / 2 * df, .35), h = top * hf, cz = D / 2;
    const rr = r0 * .78 * scale, area = 2 * Math.PI * (a * c + a * h + c * h) / 3, n = Math.round(clamp(area / (Math.PI * rr * rr) * 1.15, 14, 150));
    const low = mixIn.low ? {...mixIn.low} : null, top2 = mixIn.top ? {...mixIn.top} : null, mid = mixIn.mid ?? mixIn;
    for (const [shell, count] of [[1, n], [.74, Math.round(n * .5)], [.48, Math.round(n * .25)]]) for (let i = 0; i < count; i++) {
      const y = 1 - (i + .5) / count * 1.08, ring = Math.sqrt(Math.max(0, 1 - Math.min(y, 1) ** 2)), ang = i * 2.39996 + R() * .5;
      const yy = Math.max(y, -.08), dir = V(Math.cos(ang) * ring, yy, Math.sin(ang) * ring).normalize();
      const band = yy < .3 ? 'low' : yy > .7 ? 'top' : 'mid', m = band === 'low' && low ? low : band === 'top' && top2 ? top2 : mid;
      const type = pick(m, R), big = band !== 'low' && R() < .18 ? 1.35 : 1;
      const p = V(cx + dir.x * a * shell * lerp(.92, 1.04, R()), G.y + Math.max(0, dir.y) * h * shell * lerp(.92, 1.04, R()) + r0 * .25, cz + dir.z * c * shell);
      add(type, rr * lerp(.8, 1.15, R()) * big * (shell < 1 ? .9 : 1), p, {face: dir.clone().add(V(0, .45, back ? .35 : 0)).normalize(), packed: true, leaf: false});
    }
  };
  if (st.form === 'bouquet') { // the reference: one lush domed mass, airy tall flowers floating above it
    mound({hf: st.low ?? .55, mixIn: st.massMix ?? st.mix});
    for (const t of st.tall ?? []) for (let k = 0; k < Math.round(5 * dens); k++)
      add(t, r0 * lerp(.6, .85, R()), V(G.x + (R() - .5) * W * .7, G.y + top * lerp(.62, .92, R()), D / 2 + (R() - .5) * D * .5));
  } else if (st.form === 'plume') { // one foot, three unequal fans: leader, shoulder, sideways gesture
    const f0 = V(G.x + side * W * .05, G.y, zf);
    [[.0, .97, .06], [.33, .74, .1], [-.46, .52, .02]].forEach(([dx, hy, lean], fan) => {
      for (let k = 0; k < 3 + (fan === 0 ? 1 : 0); k++) {
        const tipx = G.x + side * (dx + (R() - .5) * .14) * W, tipy = G.y + top * (hy - k * .07 - R() * .05);
        const sw = (fan === 0 ? -side * W * (.12 + R() * .1) : 0); const b = branch([f0.clone().add(V((R() - .5) * .1, 0, 0)), V(G.x + side * dx * .2 * W + sw, G.y + top * .35, zf), V(tipx - side * dx * .15 * W, tipy + top * .05, zf + (R() - .5) * D * .3), V(tipx, tipy - (fan === 2 ? top * .12 : 0), zf + (R() - .5) * D * .3)]);
        along(b, .5, .99, Math.round(lerp(10, 13, R()) * dens), mix(), .62);
      }
    });
  } else if (st.form === 'branch') { // ink-wash: one thrown diagonal branch, a short counter-gesture, sparse blossom; big empty wedge of air
    const f0 = V(G.x - side * W * .18, G.y, zf);
    const main = branch([f0, V(f0.x + side * W * .05, G.y + top * .45, zf), V(G.x + side * W * .25, G.y + top * .8, zf - D * .15), V(G.x + side * W * .46, G.y + top * .97, zf)], 1.5);
    const counter = branch([f0.clone().add(V(side * .05, 0, 0)), V(f0.x - side * W * .1, G.y + top * .3, zf), V(f0.x - side * W * .25, G.y + top * .42, zf + D * .1), V(f0.x - side * W * .3, G.y + top * .36, zf + D * .15)], 1.1);
    const forks = [.45, .65, .8].map(t => { const c = branches[main].curve, p = c.getPointAt(t), dir = side * (t > .6 ? -1 : 1);
      return branch([p.clone(), p.clone().add(V(dir * W * .08, top * .1, 0)), p.clone().add(V(dir * W * .14, top * .15, D * .1)), p.clone().add(V(dir * W * .2, top * (.12 + R() * .1), D * .12))], .7); });
    for (const [k, t0, n] of [[main, .3, 22], [counter, .35, 8], ...forks.map(k => [k, .2, 9])]) {
      const c = branches[k].curve;
      for (let j = 0; j < Math.round(n * dens); j++) { // clustered, not evenly spaced
        const t = clamp(t0 + Math.pow(R(), .6) * (1 - t0), 0, 1), p = c.getPointAt(t), out = V(R() - .5, R() * .8, back ? .6 + R() * .4 : R() - .5).normalize();
        const r = r0 * lerp(.45, .7, R()); add(mix(), r, p.clone().add(out.clone().multiplyScalar(r * .4)), {branch: k, t, face: out});
      }
    }
  } else if (st.form === 'wisteria') { // arching canes that rise and bow over; racemes hang straight down from the arches
    const nb = Math.round(lerp(6, 8, R()) * clamp(W / 5, .8, 1.3));
    for (let k = 0; k < nb; k++) {
      const f = foot(), dir = (k / Math.max(nb - 1, 1) - .5) * 2 + (R() - .5) * .35, tipx = G.x + clamp(dir, -1, 1) * W * lerp(.3, .48, R()), peak = G.y + top * lerp(.7, .99, R());
      const b = branch([f, V(f.x + dir * W * .05, peak, zf), V(lerp(f.x, tipx, .7), peak + top * .05, zf + (R() - .5) * D * .3), V(tipx, G.y + top * lerp(.45, .8, R()), zf + (R() - .5) * D * .5)], .8);
      const c = branches[b].curve, n = Math.round(13 * dens);
      for (let j = 0; j < n; j++) {
        const t = lerp(.25, .98, (j + R() * .6) / n), p = c.getPointAt(t), r = r0 * lerp(.4, .85, R()) * (j % 3 ? 1 : .75);
        if (p.y - r * TYPE_SCALE.raceme * 3.2 < G.y + .3) { add('blossom', r0 * .35, p.clone(), {branch: b, t, face: V(0, 1, .5)}); continue; }
        add('raceme', r, p.clone().add(V(0, -r * .25, 0)), {branch: b, t, face: V(0, -1, 0)});
      }
      along(b, .15, .5, Math.round(2 * dens), 'blossom', .3);
    }
  } else if (st.form === 'cascade') { // a lifted shoulder on one upright that pours over and pools on the far side, the rest left open
    const f0 = V(G.x + side * W * .28, G.y, zf), sh = V(G.x + side * W * .18, G.y + top * .92, zf);
    for (let k = 0; k < Math.round(7 * clamp(dens, .8, 1.6)); k++) {
      const endx = G.x - side * W * lerp(.05, .47, R()), endy = G.y + top * lerp(.02, .45, R()), z = zf + (R() - .5) * D * .75;
      const b = branch([f0.clone().add(V((R() - .5) * .15, 0, 0)), V(sh.x + (R() - .5) * W * .15, sh.y + top * (R() - .5) * .16, z), V(lerp(sh.x, endx, .55), sh.y + top * .02, z), V(endx, endy, z)], 1.1);
      along(b, .2, .98, Math.round(lerp(15, 19, R()) * dens), mix(), .7);
      if (R() < .95) { const c = branches[b].curve, t = lerp(.55, .9, R()), p = c.getPointAt(t), r = r0 * .5; if (p.y - r * TYPE_SCALE.raceme * 3.2 > G.y + .3) add('raceme', r, p.clone().add(V(0, -r * .25, 0)), {branch: b, t, face: V(0, -1, 0)}); }
    }
  } else if (st.form === 'rise') { // a tight central rise that opens into a constellation, two lower arms reaching out and down
    const n = Math.round(clamp(11 * dens, 7, 30));
    for (let i = 0; i < n; i++) {
      const arm = i % 5 === 4, a = R() * Math.PI * 2, h = arm ? lerp(.35, .6, R()) : lerp(.45, 1, Math.sqrt(R()));
      const spread = arm ? lerp(.55, .95, R()) * (i % 10 === 4 ? 1 : -1) : Math.pow(h, 2.4) * .7 * Math.cos(a);
      const p = V(G.x + spread * W / 2, G.y + top * h - (arm ? Math.abs(spread) * top * .18 : 0), zf + (arm ? (R() - .5) * D * .3 : Math.sin(a) * Math.pow(h, 1.8) * D * .4));
      add(mix(), r0 * lerp(.95, 1.3, R()), p);
    }
  } else if (st.form === 'giant') { // a few overscale blooms at staggered heights, wide gaps between the big silhouettes
    const n = Math.round(lerp(3, 5, R())), hs = [.88, .66, .54, .44, .36];
    for (let i = 0; i < n; i++) { const x = G.x + (i ? ((i + .5) / n - .5) * W * .8 * (i % 2 ? -1 : 1) * side : side * W * .05); add(mix(), r0 * (i ? lerp(1.5, 1.9, R()) : 3.3), V(x, G.y + top * hs[i], zf + (R() - .5) * D * .25), {face: V((x - G.x) / W * .8, 1, back ? .5 : 0).normalize()}); }
    for (let i = 0; i < n * 2; i++) add(mix(), r0 * lerp(.7, 1, R()), V(G.x + (R() - .5) * W * .55, G.y + top * lerp(.2, .62, R()), zf + D * .15 + (R() - .5) * D * .3), {open: R() < .5 ? .12 : .55});
  } else if (st.form === 'clusters') { // three groups of unequal size and height, stems gathered then fanning out; a hero head in the tallest
    const groups = [[.32, .95, .45], [.72, .66, .33], [.12, .42, .22]].map(([cx, h, share]) => ({x: G.x + side * (cx - .5) * W * .9, h, share}));
    const n = Math.round(clamp(26 * dens, 12, 70));
    groups.forEach((gr, gi) => {
      const root = V(G.x + (gr.x - G.x) * .35, G.y, zf + (R() - .5) * D * .15), m = Math.round(n * gr.share);
      for (let j = 0; j < m; j++) {
        const a = R() * Math.PI * 2, rr = Math.sqrt(R()), hero = gi === 0 && j === 0;
        const p = V(gr.x + Math.cos(a) * rr * W * .17, G.y + top * gr.h * lerp(.62, 1, Math.pow(R(), .6)) - (hero ? 0 : top * .04), zf + Math.sin(a) * rr * D * .35);
        add(mix(), r0 * (hero ? 1.7 : lerp(.5, 1.15, Math.pow(R(), 1.5))), p, {root: root.clone().add(V((R() - .5) * .2, 0, (R() - .5) * .15))});
      }
    });
  } else if (st.form === 'drift') { // three unequal drifts low across the plate, one tall off-axis crest, dark gaps between
    const n = Math.round(clamp(60 * dens, 24, 130)), centres = [.15, .5, .82].map(c => c + (R() - .5) * .08), w = [.12, .16, .1];
    for (let i = 0; i < n; i++) {
      const d = i % 3, crest = i % 11 === 0, x = G.x + (centres[d] - .5 + (R() + R() - 1) * w[d]) * W;
      const u = (x - G.x) / W + .5, env = .2 + .14 * Math.sin(u * Math.PI * 1.6 + .4) * side + .07 * Math.sin(u * 9);
      const y = G.y + top * (crest ? lerp(.55, .8, R()) : env * lerp(.55, 1, Math.sqrt(R())));
      add(crest ? st.crest ?? mix() : mix(), r0 * lerp(.45, .75, R()), V(x, y, lerp(D * .15, D * .85, R())));
    }
  }
  if (st.form !== 'bouquet' && st.mass) mound({hf: st.mass, mixIn: st.massMix ?? st.mix, wf: st.massW ?? .96, scale: .9});
  const sy=s.heightScale??1, lean=(s.upright-.5)*.22;
  if(sy!==1||lean!==0){
    const reshape=p=>{p.y=clamp(G.y+(p.y-G.y)*(sy+lean*(1-Math.abs(p.x-G.x)/Math.max(W,.1))),G.y,H-.04);};
    for(const {curve} of branches){[curve.v0,curve.v1,curve.v2,curve.v3].forEach(reshape);curve.updateArcLengths();}
    for(const b of blooms)reshape(b.p);
  }
  // Gentle relaxation for free-standing heads only; branch heads stay on their branch.
  const keep = b => { const m = b.r * (REACH[b.type] ?? 1.05); b.p.set(clamp(b.p.x, m, W - m), clamp(b.p.y, Math.max(m, G.y + m * .5), H - m), clamp(b.p.z, Math.min(m, D / 2), Math.max(D - m, D / 2))); };
  const free = blooms.filter(b => b.branch === undefined);
  for (let k = 0; k < 30; k++) {
    for (let i = 0; i < free.length; i++) for (let j = i + 1; j < free.length; j++) {
      const a = free[i], b = free[j], d = a.p.distanceTo(b.p), need = (a.r + b.r) * (a.packed && b.packed ? .62 : .78);
      if (d < need && d > 1e-6) { const v = b.p.clone().sub(a.p).multiplyScalar((need - d) / d / 2); a.p.sub(v); b.p.add(v); }
    }
    free.forEach(keep);
  }
  for (const b of blooms) if (b.branch !== undefined && b.type !== 'raceme') keep(b);
  for (const b of blooms) if (b.packed) { // packed heads face outward: shrink any head that would poke through a box face
    const room = Math.min(b.p.x, W - b.p.x, b.p.z, D - b.p.z, H - b.p.y), need = b.r * (REACH[b.type] ?? 1.05) * 1.2;
    if (need > room) b.r = Math.max(room, .02) / ((REACH[b.type] ?? 1.05) * 1.2);
  }
  return {box: {W, H, D}, back, G, baseH, baseR, baseW: W, baseD: D, r0, stemR: clamp(r0 * .07, .045, .18), blooms, branches, form: st.form};
}

// Subtle by default: only a share of the heads glow (research: 5-20%, never every flower).
export const defaultLights = (P, s) => Math.max(1, Math.round(P.blooms.length * ((STYLES[s.style] ?? {}).lightShare ?? .25)));
// Which flowers carry a light: forced on/off per flower, then the biggest front-most up to the counter.
export function litSet(P, s) {
  const n = P.blooms.length, want = s.lights == null ? defaultLights(P, s) : clamp(Math.round(s.lights), 0, n);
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

function tintGradient(g, stops, tips=false){
  const axis=tips?g.attributes.petalT:g.attributes.path, rgb=new Float32Array(axis.count*3), a=new T.Color(stops[0]), b=new T.Color(stops[1]), c=new T.Color();
  // Let each stop occupy a visible band; interpolate across the middle 70%.
  for(let i=0;i<axis.count;i++)c.copy(a).lerp(b,clamp(tips?(axis.getX(i)-.15)/.7:axis.getX(i)/.8,0,1)).toArray(rgb,3*i);
  g.setAttribute('color',new T.BufferAttribute(rgb,3));
}
export function build(box, s, back = true) {
  const P = plan(box, s, back), pal = PALETTES[s.palette] ?? PALETTES.quartz, lit = litSet(P, s);
  const g = new T.Group(); g.name = 'Bloom sculpture';
  const R = rng(s.seed * 31 + 7), up = new T.Vector3(0, 1, 0), front = new T.Vector3(0, 0, 1);
  const stems = [], seats = [];
  // Planter (houses the controller and power).
  const planter = new T.Mesh(new T.BoxGeometry(P.baseW, P.baseH, P.baseD).translate(P.baseW / 2, P.baseH / 2, P.baseD / 2), STEEL);
  planter.name = 'Black steel base'; planter.userData.bloom = {role: 'planter'}; g.add(planter);
  P.blooms.forEach((b, i) => {
    const on = lit.has(i), color = s.flowers[i]?.color ?? pal.byType?.[b.type] ?? pal.petals[i % pal.petals.length], glowCol = s.flowers[i]?.light ?? s.light;
    let curve, wire = 0;
    if (b.branch !== undefined) { // short flower stalk off its branch; hanging racemes drop straight from the cane
      const br = P.branches[b.branch].curve, at = br.getPointAt(b.t), mid = b.type === 'raceme' ? at.clone().lerp(b.p, .5) : at.clone().lerp(b.p, .5).add(new T.Vector3(0, at.distanceTo(b.p) * .25, 0));
      curve = new T.QuadraticBezierCurve3(at, mid, b.p.clone().add(new T.Vector3(0, 1e-3, 0))); wire = br.getLength() * b.t;
    } else {
      const start = P.form === 'giant' ? new T.Vector3(lerp(P.G.x, b.p.x, .35), P.G.y, clamp(b.p.z, .1, P.baseD - .1))
        : P.form === 'drift' ? new T.Vector3(clamp(b.p.x + (R() - .5) * .3, .1, P.baseW - .1), P.G.y, clamp(b.p.z, .1, P.baseD - .1))
        : P.form === 'rise' ? P.G.clone().add(new T.Vector3((R() - .5) * .25, 0, (R() - .5) * .2))
        : b.packed ? b.p.clone().lerp(new T.Vector3(P.G.x, P.G.y, P.G.z), .3) // packed heads sit on the mass; their short stem is hidden inside it
        : b.root ? b.root.clone() : P.G.clone().add(new T.Vector3((R() - .5) * P.baseW * .6, 0, (R() - .5) * P.baseD * .5));
      const L = start.distanceTo(b.p);
      const c1 = start.clone().add(up.clone().multiplyScalar(L * .45));
      const c2 = b.p.clone().lerp(start, .25).add(up.clone().multiplyScalar(L * (.12 + (1 - s.upright) * .25)));
      curve = new T.CubicBezierCurve3(start, c1, c2, b.p);
    }
    const len = curve.getLength(), pieces = Math.max(1, Math.ceil(len / BED));
    const f=s.flowers[i], stemColor = f?.stemColor ?? ('#' + new T.Color(pal.leaves).lerp(new T.Color(color), .3).getHexString()), rad = P.stemR * (b.branch !== undefined ? .3 : P.form === 'rise' || P.form === 'drift' ? .3 : P.form === 'clusters' ? .3 : P.form === 'giant' ? .5 : b.type === 'lace' ? .5 : b.type === 'spray' ? .7 : .85);
    const TS = 32, RS = 8, sg = withPath(new T.TubeGeometry(curve, TS, rad, RS), (_, k) => Math.floor(k / (RS + 1)) / TS * .8);
    if(f?.stemFade)tintGradient(sg,f.stemFade);
    const stem = new T.Mesh(sg, plastic(stemColor,0,stemColor,!!f?.stemFade)); stem.name = `Stem ${i + 1}`; stem.userData.bloom = {role: 'stem', flower: i}; g.add(stem);
    stems.push({i, curve, len, pieces, rad, on, color: stemColor, wire: len + wire});
    if (b.leaf && b.branch === undefined) {
      const t = .3 + R() * .3, at = curve.getPointAt(t), tan = curve.getTangentAt(t);
      const lg = withPath(petal(P.r0 * 1.4, P.r0 * .34, .2, .25), () => t * .8);
      const leaf = new T.Mesh(lg, plastic(pal.leaves));
      leaf.position.copy(at); leaf.lookAt(at.clone().add(tan)); leaf.rotateX(R() * Math.PI * 2); leaf.rotateY(-Math.PI / 2 + .6);
      leaf.name = `Leaf ${i + 1}`; leaf.userData.bloom = {role: 'leaf', flower: i, t}; g.add(leaf);
    }
    const spec = BLOOMS[b.type](b.r, rng(b.seed), b.open ?? 1);
    const head = new T.Group(); head.name = `Flower ${i + 1} · ${b.type}`; head.userData.bloom = {role: 'flower', flower: i, type: b.type};
    const petals = [], centers = [];
    for (const part of spec.parts) (part.role === 'center' ? centers : petals).push(part.geo.index ? part.geo.toNonIndexed() : part.geo);
    const pg = withPath(mergeGeometries(petals), v => .8 + .2 * clamp(v.length() / (b.r * 1.1), 0, 1));
    const cg = withPath(mergeGeometries(centers), () => -1);
    if(f?.colorFade)tintGradient(pg,f.colorFade,true);
    const pm = new T.Mesh(pg, plastic(color, on ? .55 : 0, color, !!f?.colorFade, !!f?.colorFade)), cm = new T.Mesh(cg, plastic(pal.centers, on ? 2.4 : 0, glowCol));
    pm.userData.bloom = cm.userData.bloom = {role: 'flower', flower: i}; pm.name = `${head.name} petals`; cm.name = `${head.name} centre`;
    head.add(pm, cm);
    const face = b.face ? b.face.clone().normalize() : curve.getTangentAt(1).multiplyScalar(.55).add(front.clone().multiplyScalar(P.back ? .45 : 0)).add(up.clone().multiplyScalar(.25)).normalize();
    head.quaternion.setFromUnitVectors(up, face); head.position.copy(b.p); g.add(head);
    if (on) seats.push({i, p: new T.Vector3(...spec.seat).applyQuaternion(head.quaternion).add(b.p)});
  });
  // Accents from the style: bare curling twigs rising out of the mound, ivy vines spilling over the planter rim.
  const accents = [], st = STYLES[s.style] ?? {}, RA = rng(s.seed * 131 + 3), inBox = v => v.set(clamp(v.x, .06, P.box.W - .06), clamp(v.y, .06, P.box.H - .06), clamp(v.z, .06, P.box.D - .06));
  const accentMesh = (geo, color, name, role, milk = .15) => { const pa = new Float32Array(geo.attributes.position.count).fill(-1); geo.setAttribute('path', new T.BufferAttribute(pa, 1)); geo.setAttribute('milk', new T.BufferAttribute(new Float32Array(pa.length).fill(milk), 1));
    const m = new T.Mesh(geo, plastic(color)); m.name = name; m.userData.bloom = {role}; g.add(m); return m; };
  (P.branches ?? []).forEach(({curve, rad: rr}, k) => { // woody canes and branches from the base
    const rad = Math.max(P.stemR * (P.form === 'branch' ? .5 : .26) * rr, .02), geo = new T.TubeGeometry(curve, 48, rad, 8), pa = geo.attributes.position, c0 = curve.getPointAt(0);
    accentMesh(geo, st.wood ?? '#5a4636', `Branch ${k + 1}`, 'branch', .05);
    accents.push({kind: 'branch', k, curve, len: curve.getLength(), rad, leaves: []});
  });
  for (let k = 0; k < (st.twigs ?? 0); k++) {
    const s0 = P.G.clone().add(new T.Vector3((RA() - .5) * P.baseW * .5, 0, (RA() - .5) * P.baseD * .4)), top = P.box.H * lerp(.72, .97, RA()), sway = (RA() - .5) * P.box.W * .7, ph = RA() * 6, pts = [];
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
    const rim = P.G.clone().add(dir.clone().multiplyScalar(.97 * Math.min(P.baseW / 2 / Math.max(Math.abs(dir.x), 1e-3), P.baseD / 2 / Math.max(Math.abs(dir.z), 1e-3)))), reach = lerp(.35, .7, RA());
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
  const wireM = Math.ceil(lit.reduce((t, x) => t + (x.wire ?? x.len) * M + .35, 0));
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
