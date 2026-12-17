// Wall finishes studio: double-tap/double-click a wall face (Shift adds more faces), a chat
// pops up over the view. Say what you're after ("wallpaper", "venetian plaster", "a line of
// steel rods"), colours and a budget; it measures the selected area, does the take-off for
// real products from data/wall-finishes.json, and shows options in a strip like Bloom.
// Tap an option to see it on the wall. Anything it can't match goes to Ace to research.
import * as T from 'three';

const PURPLE = '#8b5cf6';
const COLOR = {white: '#f2efe8', 'warm white': '#efe7d8', 'off-white': '#ece6da', cream: '#efe3c8', ivory: '#f1ead6', bone: '#e7dfcf', beige: '#d9c8aa', tan: '#c8a77c', terracotta: '#b8664a', pink: '#e3b7b0', blush: '#e8c4bc', red: '#9c3b30', rust: '#a4502c', orange: '#d17a3a', yellow: '#e2c35a', gold: '#c9a24a', brass: '#b99245', green: '#5f7a56', sage: '#9caf88', olive: '#6f6d3d', forest: '#2f4a35', 'forest green': '#2f4a35', 'pine green': '#35513c', teal: '#2f6e6e', blue: '#4b6e95', navy: '#223452', 'blue-green': '#3e6f6a', gray: '#8c8d8a', grey: '#8c8d8a', charcoal: '#3b3c3d', black: '#222', brown: '#6e4b33', walnut: '#5b3f2c', oak: '#b88c5a', 'american oak': '#b6895a', 'honey wood': '#c08b4e', silver: '#c3c6c8', steel: '#6f7478', 'raw steel gray': '#6d7175', zinc: '#a4a9ad', mirror: '#d9dde0', 'clear silver': '#d9dde0', 'natural cork': '#b58b5c', mineral: '#a29e95', 'stone white': '#e9e5dc', 'mineral gray': '#9b9b96', lavender: '#b6a6cf', purple: '#6c4a8c'};
const colorOf = name => { const k = String(name).toLowerCase(); return COLOR[k] ?? COLOR[Object.keys(COLOR).find(c => k.includes(c))] ?? null; };

export function parseWallText(raw, cats) {
  const s = ' ' + raw.toLowerCase().replace(/[’']/g, '') + ' ';
  const hits = cats.map(c => ({c, score: c.keywords.reduce((n, k) => n + (s.includes(k.toLowerCase()) ? k.length : 0), 0) + (s.includes(c.label.toLowerCase()) ? 5 : 0)})).filter(x => x.score).sort((a, b) => b.score - a.score);
  // product-level words (e.g. "roman clay", "zellige", "mirror", "cork", "slat")
  const extra = [['venetian', 'specialty_plaster'], ['plaster', 'specialty_plaster'], ['clay', 'paint_limewash'], ['limewash', 'paint_limewash'], ['paint', 'paint_limewash'], ['rod', 'metal'], ['steel', 'metal'], ['metal', 'metal'], ['slat', 'wood_trim'], ['wood', 'wood_trim'], ['panel', 'wood_trim'], ['tile', 'tile_stone'], ['stone', 'tile_stone'], ['marble', 'tile_stone'], ['paper', 'wallpaper'], ['felt', 'acoustic'], ['sound', 'acoustic'], ['cork', 'specialty'], ['mirror', 'specialty']];
  const ids = [...new Set([...hits.map(x => x.c.id), ...extra.filter(([w]) => s.includes(w)).map(([, id]) => id)])];
  const colors = Object.keys(COLOR).filter(c => new RegExp(`\\b${c.replace('-', '[- ]')}\\b`).test(s)).filter((c, i, a) => !a.some(o => o !== c && o.includes(c)));
  let budget = null, perSqFt = false;
  const m = s.match(/\$\s?([\d,]+(?:\.\d+)?)\s*(k\b)?\s*(per|\/|a)?\s*(sq\.? ?ft|square f(?:oo|ee)t|sf)?/) || s.match(/\b([\d,]+)\s*(k)?\s*(dollars|bucks)\b/);
  if (m) { budget = parseFloat(m[1].replace(/,/g, '')) * (m[2] ? 1000 : 1); perSqFt = !!m[4]; }
  const diy = /\b(diy|myself|ourselves|i(ll| will) do it|we(ll| will) do it)\b/.test(s);
  const wet = /\b(shower|bath|wet|splash|backsplash)\b/.test(s);
  return {ids, colors, budget, perSqFt, diy, wet, raw};
}

// ---- take-off: how much to buy for this wall ----
export function takeoff(p, w, h, area) {
  const W = w * 12, H = h * 12, ceil = Math.ceil, notes = [];
  let qty = null;
  switch (p.takeoff) {
    case 'area': qty = p.coverageSqFt ? ceil(area * (1 + (p.waste ?? .1)) / p.coverageSqFt) : null; break;
    case 'coats': qty = ceil(area * (p.coats ?? 2) / (p.planningCoverageSqFt ?? p.coverageSqFt ?? 350)); break;
    case 'repeat_roll': {
      const drops = ceil(W / p.rollWidthIn), rep = p.repeatIn || 0, drop = rep ? ceil((H + 4) / rep) * rep + (p.match === 'drop' ? rep / 2 : 0) : H + 4;
      const per = Math.max(1, Math.floor(p.rollLengthFt * 12 / drop)); qty = ceil(drops / per); notes.push(`${drops} strips at ${Math.round(drop)} in, ${per} per roll`); break; }
    case 'fixed_mural': qty = ceil(W / p.widthIn) * ceil(H / p.heightIn); if (W > p.widthIn || H > p.heightIn) notes.push('mural repeats; the maker may size it to your wall'); break;
    case 'panel_layout': qty = p.widthIn && p.heightIn ? ceil(W / p.widthIn) * ceil(H / p.heightIn) : p.coverageSqFt ? ceil(area * 1.1 / p.coverageSqFt) : null; break;
    case 'slab_layout': qty = Math.max(p.minOrderQty ?? 1, ceil(W / p.widthIn) * ceil(H / p.heightIn)); break;
    case 'linear_layout': { const battens = Math.floor(W / 16) + 1, rails = 2, len = battens * h + rails * w; qty = ceil(len * 1.1 / (p.lengthFt ?? 8)); notes.push(`${battens} battens 16 in apart`); break; }
    case 'rod_screen': { const rods = Math.floor(W / 4) + 1, per = h <= (p.lengthFt ?? 8) ? 1 : ceil(h / (p.lengthFt ?? 8)); qty = rods * per; notes.push(`${rods} rods 4 in apart, ${h.toFixed(1)} ft tall`); break; }
  }
  const material = qty != null && p.priceUsd != null ? qty * p.priceUsd : null;
  const ins = p.installedPerSqFt ?? {}, low = ins.low != null ? Math.max(ins.low * area, material ?? 0) : null, high = ins.high != null ? Math.max(ins.high * area, (material ?? 0) * 1.3) : null;
  return {qty, material, low, high, notes};
}

export function recommend(data, q, sel) {
  const cats = data.categories, area = sel.area, w = sel.w, h = sel.h;
  const chosen = q.ids.length ? cats.filter(c => q.ids.includes(c.id)).sort((a, b) => q.ids.indexOf(a.id) - q.ids.indexOf(b.id)) : cats;
  let rows = [];
  for (const c of chosen) for (const p of c.products) {
    if (q.wet && p.wetUse === 'dry_only') continue;
    const t = takeoff(p, w, h, area), diy = q.diy && p.diy !== false;
    const cost = diy ? t.material : t.high, costLow = diy ? t.material : t.low;
    const cap = q.budget == null ? null : q.perSqFt ? q.budget * area : q.budget;
    const fit = cap == null || cost == null ? (p.quoteRequired ? 'quote' : 'unknown') : p.quoteRequired ? 'quote' : cost <= cap ? 'fits' : costLow != null && costLow <= cap ? 'maybe' : 'over';
    const colorHit = q.colors.length ? p.colors.some(pc => q.colors.some(qc => pc.toLowerCase().includes(qc) || (colorOf(pc) && colorOf(pc) === colorOf(qc)))) : false;
    const score = (q.ids.length ? 40 - q.ids.indexOf(c.id) * 8 : 0) + (colorHit ? 25 : 0) + ({fits: 30, maybe: 15, quote: 5, unknown: 8, over: -20}[fit]) - (cost ?? 0) / Math.max(area, 1) / 20;
    rows.push({c, p, t, fit, colorHit, score, diy});
  }
  rows.sort((a, b) => b.score - a.score);
  // up to 6 distinct options: at most 2 per category, varied
  const out = [], per = {};
  for (const r of rows) { if ((per[r.c.id] ?? 0) >= 2 && rows.length > 6) continue; per[r.c.id] = (per[r.c.id] ?? 0) + 1; out.push(r); if (out.length >= 6) break; }
  return out;
}

// ---- preview textures ----
function texFor(kind, colors, pattern) {
  const cv = document.createElement('canvas'); cv.width = cv.height = 256; const x = cv.getContext('2d'), c0 = colors[0] ?? '#ddd', c1 = colors[1] ?? shade(c0, -.18);
  x.fillStyle = c0; x.fillRect(0, 0, 256, 256);
  const R = (n => () => (n = (n * 16807) % 2147483647) / 2147483647)(7);
  if (kind === 'paper') { x.fillStyle = c1; for (let i = 0; i < 26; i++) { const px = R() * 256, py = R() * 256; x.beginPath(); x.ellipse(px, py, 10 + R() * 10, 4 + R() * 5, R() * 3, 0, 7); x.fill(); x.fillRect(px - .7, py, 1.4, 22); } }
  else if (kind === 'plaster' || kind === 'paint') { for (let i = 0; i < 90; i++) { x.fillStyle = shade(c0, (R() - .5) * (kind === 'plaster' ? .16 : .07)) + '55'; x.beginPath(); x.ellipse(R() * 256, R() * 256, 20 + R() * 50, 8 + R() * 20, R() * 3, 0, 7); x.fill(); } }
  else if (kind === 'slats') { for (let i = 0; i < 256; i += 16) { x.fillStyle = shade(c0, (R() - .5) * .08); x.fillRect(i, 0, 12, 256); x.fillStyle = '#1c1a18'; x.fillRect(i + 12, 0, 4, 256); } }
  else if (kind === 'tile') { for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { x.fillStyle = shade(c0, (R() - .5) * .12); x.fillRect(i * 64 + 1.5, j * 64 + 1.5, 61, 61); } x.fillStyle = shade(c0, -.25); for (let i = 0; i <= 4; i++) { x.fillRect(i * 64 - 1.5, 0, 3, 256); x.fillRect(0, i * 64 - 1.5, 256, 3); } }
  else if (kind === 'panel' || kind === 'metal' || kind === 'mirror') { x.strokeStyle = shade(c0, -.2); x.lineWidth = 3; for (let i = 0; i <= 256; i += 128) { x.beginPath(); x.moveTo(i, 0); x.lineTo(i, 256); x.moveTo(0, i); x.lineTo(256, i); x.stroke(); } if (/corrugat/i.test(pattern)) for (let i = 0; i < 256; i += 10) { x.fillStyle = shade(c0, -.15); x.fillRect(i, 0, 4, 256); } if (/clover|punch|perfor/i.test(pattern)) { x.fillStyle = shade(c0, -.35); for (let i = 8; i < 256; i += 16) for (let j = 8; j < 256; j += 16) { x.beginPath(); x.arc(i, j, 3, 0, 7); x.fill(); } } }
  const t = new T.CanvasTexture(cv); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; return t;
}
function shade(hex, f) { const c = new T.Color(hex); const hsl = {}; c.getHSL(hsl); c.setHSL(hsl.h, hsl.s, Math.max(0, Math.min(1, hsl.l + f))); return '#' + c.getHexString(); }
const SCALE = {paper: 2, plaster: 4, paint: 4, slats: 1.33, tile: 1.33, panel: 4, metal: 3, mirror: 2};

export function wireWallStudio({$, scene, root, camera, orbit, canvas, ray, visible, enabled, status, queue, download}) {
  let data = null, faces = [], options = [], cur = -1, tap = null, lastQ = null;
  const fx = new T.Group(); fx.name = 'Wall finish preview'; scene.add(fx);
  const hl = new T.Group(); hl.name = 'Wall finish selection'; scene.add(hl);
  const ready = import('./data/wall-finishes.data.js').then(m => { data = m.default; }).catch(e => console.error('wall finishes', e));
  const chat = $('wf-chat'), log = $('wf-log');
  const say = (t, who = 'ace') => { const p = document.createElement('p'); p.className = `wf-${who}`; p.innerHTML = t; log.append(p); log.scrollTop = log.scrollHeight; if (who === 'ace') status(p.textContent); };
  const esc = t => String(t ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const money = v => v == null ? '—' : `$${Math.round(v).toLocaleString('en-US')}`;

  // ---- face picking (same gesture as the editor: double-tap/double-click a face) ----
  function faceAt(e) {
    const h = ray(e).intersectObject(root, true).find(x => visible(x.object) && x.face); if (!h) return null;
    const m = h.object, g = m.geometry, P = g.attributes.position, nL = h.face.normal, v = new T.Vector3(), plane = v.fromBufferAttribute(P, h.face.a).dot(nL);
    const idx = i => g.index ? g.index.getX(i) : i, n = (g.index?.count ?? P.count) / 3, tris = [];
    m.updateWorldMatrix(true, false);
    for (let t = 0; t < n; t++) { const ids = [0, 1, 2].map(j => idx(t * 3 + j)); if (ids.every(i => Math.abs(v.fromBufferAttribute(P, i).dot(nL) - plane) < 3e-5)) tris.push(ids.map(i => new T.Vector3().fromBufferAttribute(P, i).applyMatrix4(m.matrixWorld))); }
    const N = nL.clone().transformDirection(m.matrixWorld).normalize(); if (N.dot(ray(e).ray.direction) > 0) N.negate();
    return {key: `${m.uuid}:${plane.toFixed(4)}:${nL.toArray().map(x => x.toFixed(3))}`, name: m.name || 'Surface', tris, n: N};
  }
  function measure(f) {
    const up = Math.abs(f.n.y) > .9 ? new T.Vector3(0, 0, 1) : new T.Vector3(0, 1, 0), u = new T.Vector3().crossVectors(up, f.n).normalize(), vv = new T.Vector3().crossVectors(f.n, u);
    let area = 0, lu = Infinity, hu = -Infinity, lv = Infinity, hv = -Infinity;
    for (const [a, b, c] of f.tris) { area += new T.Vector3().crossVectors(b.clone().sub(a), c.clone().sub(a)).length() / 2; for (const p of [a, b, c]) { const pu = p.dot(u), pv = p.dot(vv); lu = Math.min(lu, pu); hu = Math.max(hu, pu); lv = Math.min(lv, pv); hv = Math.max(hv, pv); } }
    return {area, w: hu - lu, h: hv - lv, u, v: vv, o: [lu, lv]};
  }
  const sel = () => { const ms = faces.map(f => f.m); return {area: ms.reduce((a, m) => a + m.area, 0), w: ms.reduce((a, m) => a + m.w, 0), h: Math.max(0, ...ms.map(m => m.h))}; };
  function drawSel() {
    hl.clear();
    for (const f of faces) { const g = new T.BufferGeometry().setFromPoints(f.tris.flat().map(p => p.clone().addScaledVector(f.n, .012))); const m = new T.Mesh(g, new T.MeshBasicMaterial({color: PURPLE, transparent: true, opacity: options.length && cur >= 0 ? 0 : .22, depthWrite: false, side: T.DoubleSide})); m.renderOrder = 20; hl.add(m);
      const e = new T.LineSegments(new T.EdgesGeometry(g, 30), new T.LineBasicMaterial({color: PURPLE, depthTest: false})); e.renderOrder = 26; hl.add(e); }
  }
  canvas.addEventListener('pointerup', e => {
    if (e.button !== 0 || !enabled() || !data || !addMode) return;
    const now = e.timeStamp, twice = tap && now - tap.t < 450 && Math.hypot(e.clientX - tap.x, e.clientY - tap.y) < 9; tap = twice ? null : {t: now, x: e.clientX, y: e.clientY};
    if (!twice) return;
    const f = faceAt(e); if (!f || !f.tris.length) return;
    if (Math.abs(f.n.y) > .9 && !faces.length && !e.shiftKey) { /* floors/ceilings allowed too */ }
    const i = faces.findIndex(x => x.key === f.key);
    if (e.shiftKey || e.metaKey || addMode) { if (i >= 0 && (e.metaKey)) faces.splice(i, 1); else if (i < 0) faces.push({...f, m: measure(f)}); }
    else { faces = i >= 0 && faces.length === 1 ? faces : [{...f, m: measure(f)}]; }
    open();
  });
  let addMode = false;
  function frameFaces() { // look square-on at the selected walls from the room side
    const b = new T.Box3(); for (const f of faces) for (const t of f.tris) for (const p of t) b.expandByPoint(p);
    const c = b.getCenter(new T.Vector3()), n = faces[0].n.clone(), r = b.getSize(new T.Vector3()).length() / 2;
    let dist = Math.max(6, r / Math.tan(camera.fov * Math.PI / 360) * 1.15);
    // stay inside the room: stop short of the first thing behind the camera's path
    const block = new T.Raycaster(c.clone().addScaledVector(n, .05), n, 0, dist).intersectObject(root, true).find(h => visible(h.object));
    if (block && block.distance < 5) { orbit.target.copy(c); orbit.update(); return; } // tight space: just turn to face it
    if (block) dist = Math.max(4, block.distance - .6);
    orbit.target.copy(c); camera.position.copy(c.clone().addScaledVector(n, dist).add(new T.Vector3(0, block ? 0 : r * .15, 0))); camera.updateMatrixWorld(); orbit.update();
  }
  function open() {
    chat.hidden = !faces.length; drawSel(); if (!faces.length) { clearPreview(); return; }
    const s = sel(); $('wf-area').textContent = `${faces.length} surface${faces.length > 1 ? 's' : ''} · ${Math.round(s.area)} sq ft (${s.w.toFixed(1)} × ${s.h.toFixed(1)} ft)`;
    if (!log.children.length) say('What are you looking for on this wall? Tell me the look, colours and what you want to spend. For example: <i>venetian plaster in warm white under $1,500</i>, <i>blue botanical wallpaper</i>, or <i>a line of steel rods</i>.');
    if (lastQ) run(lastQ);
  }
  $('wf-frame').onclick = () => faces.length && frameFaces();
  function clearPreview() { fx.clear(); cur = -1; }
  function run(q) {
    lastQ = q; const s = sel(); options = recommend(data, q, s); cur = -1; renderStrip();
    if (!options.length) { say(`I don’t have products for that in my list yet. I’ve sent it to Ace to research: “${esc(q.raw)}”.`); queue?.(`Wall finishes: ${q.raw} (${Math.round(s.area)} sq ft)`, 'Wall finish research'); return; }
    if (!q.ids.length && q.raw.trim()) queue?.(`Wall finishes (look for more options): ${q.raw} (${Math.round(s.area)} sq ft)`, 'Wall finish research');
    const cap = q.budget == null ? null : q.perSqFt ? q.budget * s.area : q.budget, fits = options.filter(o => o.fit === 'fits').length;
    say(`${options.length} options for ${Math.round(s.area)} sq ft${cap != null ? `, budget ${money(cap)}${q.diy ? ' in materials' : ' installed'}` : ''}. ${cap != null ? (fits ? `${fits} fit${fits > 1 ? '' : 's'} the budget.` : 'None clearly fits; the closest are first.') : ''} Tap one to see it on the wall.`);
    show(0);
  }
  function renderStrip() {
    $('wf-strip').replaceChildren(...options.map((o, i) => {
      const b = document.createElement('button'); b.type = 'button'; b.className = `wf-opt ${o.fit}`; b.setAttribute('aria-pressed', String(i === cur));
      const kind = (o.p.renderOverride ?? o.c.render).kind, cols = o.p.colors.map(colorOf).filter(Boolean), t = texFor(kind, cols.length ? cols : ['#ddd'], o.c.render.pattern);
      const sw = document.createElement('span'); sw.className = 'wf-swatch'; sw.style.backgroundImage = `url(${t.image.toDataURL()})`; if (kind === 'rods') sw.style.backgroundImage = 'repeating-linear-gradient(90deg,#55595c 0 5px,#eee 5px 14px)'; t.dispose();
      const fitTxt = {fits: 'Fits budget', maybe: 'Might fit', over: 'Over budget', quote: 'Needs a quote', unknown: ''}[o.fit];
      b.append(sw, Object.assign(document.createElement('b'), {textContent: o.p.name}), Object.assign(document.createElement('small'), {textContent: `${o.p.brand} · ${o.diy ? `${money(o.t.material)} materials` : o.t.low != null ? `${money(o.t.low)}–${money(o.t.high)} installed` : 'price on quote'}${fitTxt ? ' · ' + fitTxt : ''}`}));
      b.onclick = () => show(i); return b;
    }));
  }
  function show(i) {
    cur = i; renderStrip(); fx.clear(); drawSel(); const o = options[i]; if (!o) return;
    const r = o.p.renderOverride ?? o.c.render, cols = o.p.colors.map(colorOf).filter(Boolean), col = cols[0] ?? '#cfcac0';
    for (const f of faces) {
      if (r.kind === 'rods') { // real rods, 1/2 in round bar 4 in apart, 2 in off the wall
        const {u, w, h, o: org, v} = f.m, base = new T.Vector3().addScaledVector(u, org[0]).addScaledVector(v, org[1]).addScaledVector(f.n, f.tris[0][0].dot(f.n) + 2 / 12), n = Math.floor(w * 3) + 1;
        const geo = new T.CylinderGeometry(.25 / 12, .25 / 12, h, 10), mat = new T.MeshStandardMaterial({color: col === '#cfcac0' ? '#5c6064' : col, metalness: .85, roughness: .4}), im = new T.InstancedMesh(geo, mat, n);
        const q = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), v), M = new T.Matrix4();
        for (let k = 0; k < n; k++) { const p = base.clone().addScaledVector(u, Math.min(w, k / 3)).addScaledVector(v, h / 2); M.compose(p, q, new T.Vector3(1, 1, 1)); im.setMatrixAt(k, M); }
        im.castShadow = true; fx.add(im); continue;
      }
      const pts = f.tris.flat(), g = new T.BufferGeometry().setFromPoints(pts.map(p => p.clone().addScaledVector(f.n, .01)));
      const sc = SCALE[r.kind] ?? 3; g.setAttribute('uv', new T.Float32BufferAttribute(pts.flatMap(p => [p.dot(f.m.u) / sc, p.dot(f.m.v) / sc]), 2)); g.computeVertexNormals();
      const tex = texFor(r.kind, cols.length ? cols : [col], r.pattern ?? '');
      fx.add(new T.Mesh(g, new T.MeshStandardMaterial({map: tex, roughness: r.roughness ?? .8, metalness: r.kind === 'mirror' ? 1 : r.metalness ?? 0, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2})));
    }
    const t = o.t, caveat = o.p.quoteRequired ? 'Needs a quote from an installer or fabricator before it can be called a fit.' : (o.p.notes ?? '').split('. ')[0];
    $('wf-detail').innerHTML = `<b><a href="${esc(o.p.url)}" target="_blank" rel="noopener">${esc(o.p.brand)} · ${esc(o.p.name)}</a></b><br>${esc(o.p.colors.join(', '))} · ${money(o.p.priceUsd)} per ${esc(o.p.unit)}<br>Buy <b>${t.qty ?? '?'} ${esc(o.p.unit)}${t.qty === 1 ? '' : 's'}</b> = ${money(t.material)} materials${t.notes.length ? ` (${esc(t.notes.join('; '))})` : ''}<br>Installed planning range: <b>${t.low != null ? `${money(t.low)}–${money(t.high)}` : 'quote'}</b>${o.p.diy ? ' · DIY-friendly' : ''}<br><small>${esc(caveat)}. Prices from the seller’s page, ${esc(o.p.checkedAt ?? data.updated)}; not a quote.</small>`;
  }
  $('wf-form').onsubmit = e => {
    e.preventDefault(); const text = $('wf-text').value.trim(); if (!text || !data) return; say(esc(text), 'me'); $('wf-text').value = '';
    const q = parseWallText(text, data.categories);
    if (lastQ && !q.ids.length && (q.colors.length || q.budget != null || q.diy)) { q.ids = lastQ.ids; if (!q.colors.length) q.colors = lastQ.colors; if (q.budget == null) { q.budget = lastQ.budget; q.perSqFt = lastQ.perSqFt; } }
    run(q);
  };
  $('wf-add').onclick = () => { addMode = !addMode; $('wf-add').setAttribute('aria-pressed', String(addMode)); say(addMode ? 'Double-tap more walls to add them. Tap “Add walls” again when done.' : 'Done adding walls.'); };
  $('wf-close').onclick = () => { faces = []; addMode = false; $('wf-add').setAttribute('aria-pressed', 'false'); chat.hidden = true; hl.clear(); clearPreview(); };
  $('wf-more').onclick = () => { if (!lastQ) return; queue?.(`Wall finishes: find more options for “${lastQ.raw}” (${Math.round(sel().area)} sq ft)`, 'Wall finish research'); say('Asked Ace to research more options for this. They’ll show up in this list once added.'); };
  addEventListener('keydown', e => { if (e.key === 'Escape' && !chat.hidden && !['INPUT', 'TEXTAREA'].includes(e.target.tagName)) $('wf-close').click(); });
  return {ready, start: async picked=>{await ready;if(!data||!picked.length)return;tap=null;faces=picked.map(f=>({...f,m:measure(f)}));open();}, toggleFx: v => { fx.visible = v; }, open: () => !chat.hidden, qa: () => ({faces: faces.map(f => ({name: f.name, area: f.m.area, w: f.m.w, h: f.m.h})), options: options.map(o => ({id: o.p.id, cat: o.c.id, fit: o.fit, qty: o.t.qty, material: o.t.material, low: o.t.low, high: o.t.high})), cur, preview: fx.children.length, log: [...log.children].map(p => p.textContent)})};
}
