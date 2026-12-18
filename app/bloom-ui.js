// Bloom studio: draw a box anywhere → Bloom it → ideas generate one by one into a
// thumbnail strip (Genmoji-style) → tune the selected idea → paint-select flowers →
// Generate model (printable pieces + shopping list).
import * as T from 'three';
import {stageBloom} from './bloom-edits.js';
import {STLExporter} from 'three/addons/exporters/STLExporter.js';
import {zipSync, strToU8} from 'three/addons/libs/fflate.module.js';
import {build, plan, applyFade, ideaDefaults, shopping, solidify, tubePiece, annulus, clamp, PURPLE, BLOOMS, rng} from './bloom.js';
import {STYLES, STYLE_ORDER, PALETTES, PLANTERS, PLANTER_COLORS, PARTS, MAKING, BED_MM, FT_MM, SPINE_BORE_MM, PETAL_MM} from './bloom-data.js';

const FIRST_BATCH = 3;
export const BLOOM_ID = 'bloom:placed';
export function cleanPlacedBloom(s) {
  if (!s?.box || s.step !== 'studio') return null;
  const b=s.box, vec=(v,max)=>Array.isArray(v)&&v.length===3&&v.every(n=>Number.isFinite(n)&&Math.abs(n)<=max);
  if (!vec(b.o,100000)||!vec(b.u,1)||!vec(b.n,1)||![b.W,b.H,b.D].every(n=>Number.isFinite(n)&&n>0&&n<=100)||!Array.isArray(s.ideas)||!s.ideas.length||s.ideas.length>100) return null;
  const ideas=s.ideas.map(entry=>{
    const raw=entry?.s;
    const st={...ideaDefaults(),...raw};
    if(!Object.hasOwn(STYLES,st.style)){st.style=STYLE_ORDER[0];st.flowers={};}
    if(!Object.hasOwn(PALETTES,st.palette))st.palette=STYLES[st.style].palette??'quartz';
    for(const k of ['seed','upright','fadeAt','fadeLen'])if(!Number.isFinite(st[k]))st[k]=ideaDefaults()[k];
    if(st.densityScale!=null)st.densityScale=Number.isFinite(st.densityScale)?clamp(st.densityScale,.1,4):1;
    if(!st.flowers||typeof st.flowers!=='object')st.flowers={};
    if(!Number.isFinite(st.planter?.heightIn))st.planter={heightIn:18};
    return {s:st};
  });
  return {box:{...b,touch:Array.isArray(b.touch)?b.touch:[]},step:'studio',cur:Math.max(0,Math.min(Number.isInteger(s.cur)?s.cur:0,ideas.length-1)),ideas};
}

export function wireBloom({$, scene, root, camera, orbit, canvas, renderer, ray, visible, status, download, onChange, orbiting}) {
  // ---- state ----
  let step = 'idle', box = null, ideas = [], cur = -1, piece = null, drag = null, sel = new Set(), paintMode = 'new', genTimer = null, building = null;
  const frame = new T.Group(); frame.name = 'Bloom placement'; scene.add(frame);
  const guide = new T.Group(); guide.name = 'Bloom box'; frame.add(guide);
  const fuzz = new T.Group(); fuzz.name = 'Bloom preview'; frame.add(fuzz);
  const selFx = new T.Group(); selFx.name = 'Bloom selection'; frame.add(selFx);
  const handle = new T.Mesh(new T.SphereGeometry(.24, 20, 14), new T.MeshBasicMaterial({color: PURPLE, depthTest: false, transparent: true, opacity: .95}));
  handle.renderOrder = 31; handle.name = 'Bloom height handle';
  const brush = document.createElement('div'); brush.className = 'bl-brush'; brush.hidden = true; canvas.parentElement.append(brush);
  const active = () => !$('bloom').hidden;
  const syncOrbit = () => { if (orbiting()) orbit.enabled = !drag; };
  const growingNotice = 'Growing three variations. Pick a thumbnail to see it in the room.';
  const say = t => { const tip = $('bl-step'); tip.textContent = t; tip.hidden = false; status(t); };
  const worldNormal = h => h.face.normal.clone().transformDirection(h.object.matrixWorld).normalize();
  const hitRoot = e => ray(e).intersectObject(root, true).find(h => visible(h.object) && h.face);
  const idea = () => ideas[cur];

  // ---- box frame: origin at the box's back-left-bottom corner, x across, y up, z out from the back ----
  function setFrame() {
    const m = new T.Matrix4().makeBasis(box.u, new T.Vector3(0, 1, 0), box.n);
    m.setPosition(new T.Vector3(...box.o)); frame.matrixAutoUpdate = false; frame.matrix.copy(m); frame.updateMatrixWorld(true);
  }
  // Which box faces rest on the house: cast short rays out of each face.
  function contacts() {
    const out = [], o = new T.Vector3(...box.o), u = box.u, n = box.n, Y = new T.Vector3(0, 1, 0);
    const faces = {bottom: [Y.clone().negate(), [box.W / 2, 0, box.D / 2]], back: [n.clone().negate(), [box.W / 2, box.H / 2, 0]], left: [u.clone().negate(), [0, box.H / 2, box.D / 2]], right: [u.clone(), [box.W, box.H / 2, box.D / 2]], front: [n.clone(), [box.W / 2, box.H / 2, box.D]], top: [Y.clone(), [box.W / 2, box.H, box.D / 2]]};
    for (const [k, [dir, [x, y, z]]] of Object.entries(faces)) {
      const p = o.clone().add(u.clone().multiplyScalar(x)).add(Y.clone().multiplyScalar(y)).add(n.clone().multiplyScalar(z)).add(dir.clone().multiplyScalar(-.15));
      const h = new T.Raycaster(p, dir, 0, .45).intersectObject(root, true).find(h => visible(h.object));
      if (h) out.push(k);
    }
    return out;
  }
  function drawGuide() {
    guide.clear(); if (!box) return;
    const D = Math.max(box.D, .05), H = Math.max(box.H, .05);
    const g = new T.BoxGeometry(box.W, H, D).translate(box.W / 2, H / 2, D / 2);
    const edges = new T.LineSegments(new T.EdgesGeometry(g), new T.LineBasicMaterial({color: PURPLE, depthTest: false, transparent: true, opacity: step === 'studio' ? .55 : 1}));
    edges.renderOrder = 25; edges.name = 'Bloom box outline'; guide.add(edges);
    const tint = new T.MeshBasicMaterial({color: PURPLE, transparent: true, opacity: .22, depthWrite: false, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2});
    const faces = {bottom: [box.W, D, [box.W / 2, .01, D / 2], [-Math.PI / 2, 0, 0]], back: [box.W, H, [box.W / 2, H / 2, .01], [0, 0, 0]], left: [D, H, [.01, H / 2, D / 2], [0, Math.PI / 2, 0]], right: [D, H, [box.W - .01, H / 2, D / 2], [0, Math.PI / 2, 0]], front: [box.W, H, [box.W / 2, H / 2, D - .01], [0, 0, 0]], top: [box.W, D, [box.W / 2, H - .01, D / 2], [-Math.PI / 2, 0, 0]]};
    for (const k of box.touch ?? []) { const [w, h, p, r] = faces[k]; const m = new T.Mesh(new T.PlaneGeometry(w, h), tint); m.position.set(...p); m.rotation.set(...r); m.name = `Bloom contact ${k}`; guide.add(m); }
    if (step === 'height' || step === 'ready') { handle.position.set(box.W / 2, H, D / 2); guide.add(handle); }
    for (const [id, v] of [['bl-w', box.W], ['bl-h', box.H], ['bl-d', box.D]]) $(id).value = Math.round(v * 12);
  }
  function frameBox() { // camera sees the whole box from the open side
    const o = new T.Vector3(...box.o), c = o.clone().add(box.u.clone().multiplyScalar(box.W / 2)).add(new T.Vector3(0, box.H / 2, 0)).add(box.n.clone().multiplyScalar(box.D / 2));
    const rad = Math.hypot(box.W, box.H, box.D) / 2, fov = camera.fov * Math.PI / 180, aspect = camera.aspect;
    const dist = rad / Math.sin(Math.min(fov, 2 * Math.atan(Math.tan(fov / 2) * aspect)) / 2) * 1.08;
    const dir = box.n.clone().multiplyScalar(.86).add(box.u.clone().multiplyScalar(.32)).add(new T.Vector3(0, .38, 0)).normalize();
    orbit.target.copy(c); camera.position.copy(c.clone().add(dir.multiplyScalar(Math.max(dist, 4)))); camera.updateMatrixWorld(); orbit.update();
  }

  // ---- ideas: generate one at a time, fuzzy preview while working ----
  function newIdea(i) { const s = ideaDefaults(i), first = ideas[0]; if (first) { s.upright = first.s.upright; s.fadeAt = first.s.fadeAt; s.fadeLen = first.s.fadeLen; s.planter = {...first.s.planter}; } return {s, thumb: null, state: 'queued'}; }
  function preview(s) { // soft cloud of glowing points where the flowers will be
    fuzz.clear(); const P = plan(box, s, isBacked()), pts = [], cols = [], R = rng(s.seed), pal = PALETTES[s.palette];
    for (const [i, b] of P.blooms.entries()) { const c = new T.Color(pal.petals[i % pal.petals.length]); for (let k = 0; k < 40; k++) { const v = new T.Vector3(R() - .5, R() - .5, R() - .5).normalize().multiplyScalar(b.r * Math.cbrt(R()) * 1.2); pts.push(b.p.x + v.x, b.p.y + v.y, b.p.z + v.z); cols.push(c.r, c.g, c.b); } }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pts, 3)); g.setAttribute('color', new T.Float32BufferAttribute(cols, 3));
    const m = new T.Points(g, new T.PointsMaterial({size: clamp(P.r0 * .35, .08, .5), vertexColors: true, transparent: true, opacity: .55, depthWrite: false, blending: T.AdditiveBlending}));
    m.name = 'Fuzzy bloom preview'; fuzz.add(m); fuzz.visible = true;
  }
  const isBacked = () => (box?.touch ?? []).some(k => k !== 'bottom');
  function show(i) {
    if (i < 0 || !ideas[i]) return;
    cur = i; sel.clear(); drawSel(); const it = ideas[i];
    if (it.state !== 'done') { swap(null); preview(it.s); renderStrip(); syncDialog(); return; }
    fuzz.visible = false; swap(build(box, it.s, isBacked())); renderStrip(); syncDialog();
  }
  function swap(p) { if (piece) { piece.traverse(o => o.geometry?.dispose()); piece.removeFromParent(); } piece = p; if (p) { p.userData.surfaceId=BLOOM_ID;p.getObjectByName('Light positions').visible = $('bl-show-lights').checked; frame.add(p);p.updateWorldMatrix(true,true); } }
  function thumbnail(it) { // render the idea alone, then the room again
    const p = build(box, it.s, isBacked()), sc = new T.Scene(), cam = new T.PerspectiveCamera(32, 1, .05, 200);
    sc.background = new T.Color('#1d1b26'); sc.add(new T.HemisphereLight('#ffffff', '#3a3550', 1.4)); const d = new T.DirectionalLight('#ffffff', 1.6); d.position.set(3, 6, 8); sc.add(d, p);
    sc.environment = scene.environment;
    const bb = new T.Box3().setFromObject(p), c = bb.getCenter(new T.Vector3()), r = bb.getSize(new T.Vector3()).length() / 2;
    cam.position.copy(c.clone().add(new T.Vector3(.35, .25, 1).normalize().multiplyScalar(r / Math.sin(16 * Math.PI / 180) * 1.02))); cam.lookAt(c);
    const rt = new T.WebGLRenderTarget(160, 160, {samples: 4}), old = renderer.getRenderTarget(), px = new Uint8Array(160 * 160 * 4);
    renderer.setRenderTarget(rt); renderer.render(sc, cam); renderer.readRenderTargetPixels(rt, 0, 0, 160, 160, px); renderer.setRenderTarget(old); rt.dispose();
    p.traverse(o => o.geometry?.dispose());
    const cv = document.createElement('canvas'); cv.width = cv.height = 160; const cx = cv.getContext('2d'), im = cx.createImageData(160, 160);
    for (let y = 0; y < 160; y++) im.data.set(px.subarray((159 - y) * 640, (160 - y) * 640), y * 640);
    cx.putImageData(im, 0, 0); return cv.toDataURL('image/jpeg', .82);
  }
  function pump() { // Genmoji-style: one idea at a time, staying a few ahead of the selection
    clearTimeout(genTimer); if (step !== 'studio' || !active() || building || talkReview) return;
    const next = ideas.findIndex(x => x.state !== 'done' || !x.thumb);
    if (next < 0) return;
    const it = ideas[next]; if(it.state !== 'done'){it.state = 'working';if(next===cur) preview(it.s);}renderStrip();
    building = setTimeout(() => {
      building = null; if (step !== 'studio' || !ideas.includes(it)) return;
      const built=it.state==='done';it.thumb = thumbnail(it); it.state = 'done';
      if (ideas.every(x=>x.state==='done') && $('bl-step').textContent === growingNotice) $('bl-step').hidden = true;
      if (ideas.indexOf(it) === cur && !built) {show(cur);save();} else renderStrip(); genTimer = setTimeout(pump, 120);
    }, 650);
  }
  function regenerate(it) { it.state = 'queued'; it.thumb = null; if (ideas.indexOf(it) === cur) { swap(null); preview(it.s); } renderStrip(); if (!building) pump(); }
  const pendingThumbs=new Set();
  function queueThumb(it){
    clearTimeout(it.thumbTimer);pendingThumbs.add(it);
    if(talkReview)return;
    it.thumbTimer=setTimeout(()=>{
      if(talkReview)return;
      pendingThumbs.delete(it);
      if(!ideas.includes(it))return;
      it.thumb=thumbnail(it);renderStrip();
    },400);
  }
  function refreshCurrent() { // settings changed on the selected idea: rebuild now, re-thumb in the background
    const it = idea(); if (!it || it.state !== 'done') return;
    const keep = new Set(sel); swap(build(box, it.s, isBacked())); sel = new Set([...keep].filter(i => i < piece.userData.bloom.plan.blooms.length)); drawSel();
    queueThumb(it); syncDialog(); return save();
  }
  function renderStrip() {
    $('bl-strip').replaceChildren(...ideas.map((it, i) => {
      const b = document.createElement('button'); b.type = 'button'; b.className = `bl-thumb ${it.state}`; b.setAttribute('aria-pressed', String(i === cur));
      b.setAttribute('aria-label', `Idea ${i + 1}, ${STYLES[it.s.style].label}${it.state === 'done' ? '' : ', generating'}`);
      if (it.thumb) { const im = new Image(); im.src = it.thumb; im.alt = ''; b.append(im); } else b.append(Object.assign(document.createElement('span'), {className: 'bl-fuzz'}));
      const n = document.createElement('small'); n.textContent = i + 1; b.append(n);
      b.onclick = () => {
        show(i); pump();save();
        if (matchMedia('(max-width:740px)').matches) $('bl-see-room').click();
        else $('bl-strip').children[i]?.focus({preventScroll:true});
      };
      return b;
    }));
    $('bl-strip-count').textContent = `${ideas.filter(x => x.state === 'done').length} of ${ideas.length} ready`;
    $('bl-tell-ace').disabled=idea()?.state!=='done';
  }

  // ---- selection: paint over flowers ----
  function flowersUnder(x, y, r) {
    if (!piece) return [];
    const found = new Set(), rc = canvas.getBoundingClientRect(), v = new T.Vector3(), toWorld = frame.matrixWorld;
    for (const [i, b] of piece.userData.bloom.plan.blooms.entries()) {
      v.copy(b.p).applyMatrix4(toWorld).project(camera);
      const sx = rc.x + (v.x + 1) * rc.width / 2, sy = rc.y + (1 - v.y) * rc.height / 2;
      if (v.z < 1 && Math.hypot(sx - x, sy - y) < r + pxRadius(b) * .7) found.add(i);
    }
    return [...found];
  }
  function pxRadius(b) { const c = b.p.clone().applyMatrix4(frame.matrixWorld), d = c.distanceTo(camera.position); return b.r / (d * Math.tan(camera.fov * Math.PI / 360)) * canvas.clientHeight / 2; }
  function drawSel() {
    selFx.clear(); if (!piece || !sel.size) { renderSelectionDialog(); return; }
    const P = piece.userData.bloom.plan, mat = new T.LineBasicMaterial({color: PURPLE, depthTest: false, transparent: true, opacity: .95});
    for (const i of sel) {
      const b = P.blooms[i], ring = new T.LineLoop(new T.BufferGeometry().setFromPoints(Array.from({length: 40}, (_, k) => new T.Vector3(Math.cos(k / 40 * Math.PI * 2) * b.r * 1.12, Math.sin(k / 40 * Math.PI * 2) * b.r * 1.12, 0))), mat);
      ring.position.copy(b.p); ring.renderOrder = 32; ring.userData.billboard = true; selFx.add(ring);
    }
    renderSelectionDialog();
  }
  function billboard() { for (const r of selFx.children) { r.quaternion.copy(frame.getWorldQuaternion(new T.Quaternion()).invert().multiply(camera.quaternion)); } }
  function paint(e, first) {
    const r = 22, hits = flowersUnder(e.clientX, e.clientY, r), mode = drag.mode;
    if (first && mode === 'new') sel.clear();
    for (const i of hits) mode === 'remove' ? sel.delete(i) : sel.add(i);
    brush.style.left = `${e.clientX - canvas.getBoundingClientRect().x}px`; brush.style.top = `${e.clientY - canvas.getBoundingClientRect().y}px`; brush.dataset.mode = mode; brush.hidden = false;
    drawSel();
  }

  // ---- dialog ----
  const fill = (id, obj, lab = v => v.label) => $(id).replaceChildren(...Object.entries(obj).map(([k, v]) => new Option(lab(v, k), k)));
  fill('bl-style', STYLES); fill('bl-palette', PALETTES); 
  function target() { // what the sliders edit: selected flowers, or the whole bloom
    const it = idea(); if (!it) return null;
    if (!sel.size) return {get: k => it.s[k], set: (k, v) => { it.s[k] = v; for (const f of Object.values(it.s.flowers)) delete f[k]; }};
    return {get: k => it.s.flowers[[...sel][0]]?.[k] ?? it.s[k], set: (k, v) => { for (const i of sel) (it.s.flowers[i] ??= {})[k] = v; }};
  }
  function syncDialog() {
    const it = idea(); $('bl-dialog').hidden = !it; if (!it) return;
    const s = it.s, n = piece?.userData.bloom.plan.blooms.length ?? plan(box, s, isBacked()).blooms.length;
    $('bl-title').textContent = `Idea ${cur + 1} · ${STYLES[s.style].label}`;
    $('bl-style').value = s.style; $('bl-palette').value = s.palette; $('bl-upright').value = Math.round(s.upright * 100);
    $('bl-planter-h').value = Math.round(s.planter.heightIn ?? 18);
    $('bl-lights').max = n; $('bl-lights').value = piece ? piece.userData.bloom.lit.length : s.lights == null ? n : Math.min(s.lights, n);
    $('bl-light-n').textContent = piece ? piece.userData.bloom.lit.length : $('bl-lights').value;
    renderSelectionDialog();
  }
  function renderSelectionDialog() {
    const it = idea(); if (!it) return;
    const t = target();
    $('bl-scope').textContent = sel.size ? `${sel.size} flower${sel.size === 1 ? '' : 's'} selected` : 'Whole bloom';
    $('bl-scope-clear').hidden = !sel.size;
    $('bl-fade-at').value = Math.round(t.get('fadeAt') * 100); $('bl-fade-len').value = Math.round(t.get('fadeLen') * 100);
    $('bl-light-color').value = t.get('light');
    const pal = PALETTES[it.s.palette], first = [...sel][0];
    $('bl-flower-color').value = sel.size ? (it.s.flowers[first]?.color ?? pal.petals[first % pal.petals.length]) : pal.petals[0];
    $('bl-flower-color-row').hidden = !sel.size;
    const lit = piece ? new Set(piece.userData.bloom.lit) : new Set();
    $('bl-sel-lit').hidden = !sel.size; $('bl-sel-lit').textContent = [...sel].every(i => lit.has(i)) ? 'Turn their lights off' : 'Turn their lights on';
    drawFadeBar(t.get('fadeAt'), t.get('fadeLen'));
  }
  function drawFadeBar(at, len) {
    const a = clamp(at - len / 2, 0, 1) * 100, b = clamp(at + len / 2, 0, 1) * 100;
    $('bl-fade-bar').style.background = `linear-gradient(90deg, #f3eef8 0%, #f3eef8 ${a}%, ${PALETTES[idea()?.s.palette ?? 'quartz'].petals[0]}cc ${b}%, ${PALETTES[idea()?.s.palette ?? 'quartz'].petals[0]}cc 100%)`;
  }
  const onIdea = (fn, rebuild = 'now') => () => { const it = idea(); if (!it) return; fn(it); if (rebuild === 'regen') {regenerate(it);save();} else refreshCurrent(); };
  $('bl-style').onchange = onIdea(it => { it.s.style = $('bl-style').value; it.s.flowers = {}; it.s.palette = STYLES[it.s.style].palette ?? it.s.palette; it.s.lights = null; }, 'regen');
  $('bl-palette').onchange = onIdea(it => { it.s.palette = $('bl-palette').value; for (const f of Object.values(it.s.flowers)) { delete f.color; delete f.colorFade; } });
  $('bl-upright').onchange = onIdea(it => { it.s.upright = $('bl-upright').value / 100; });
  $('bl-more-up').onclick = onIdea(it => { it.s.upright = Math.min(1, it.s.upright + .2); });
  $('bl-more-down').onclick = onIdea(it => { it.s.upright = Math.max(0, it.s.upright - .2); });
  $('bl-next').onclick = () => { if (cur + 1 >= ideas.length) ideas.push(newIdea(ideas.length)); show(cur + 1); pump();save(); $('bl-strip').children[cur]?.scrollIntoView({block: 'nearest', inline: 'center'}); };
  $('bl-prev').onclick = () => { if (cur > 0) { show(cur - 1);save(); $('bl-strip').children[cur]?.scrollIntoView({block: 'nearest', inline: 'center'}); } };
  $('bl-again').onclick = onIdea(it => { it.s.seed += 101; it.s.flowers = {}; }, 'regen');
  for (const [id, k] of [['bl-fade-at', 'fadeAt'], ['bl-fade-len', 'fadeLen']]) $(id).oninput = () => {
    const it = idea(); if (!it) return; target().set(k, $(id).value / 100); if (piece) applyFade(piece, it.s); renderSelectionDialog();
    clearTimeout(it.thumbTimer); save();it.thumbTimer = setTimeout(() => { if(!ideas.includes(it))return;it.thumb = thumbnail(it); renderStrip(); }, 500);
  };
  $('bl-lights').oninput = () => { $('bl-light-n').textContent = $('bl-lights').value; };
  $('bl-lights').onchange = onIdea(it => { it.s.lights = +$('bl-lights').value; for (const f of Object.values(it.s.flowers)) delete f.lit; });
  $('bl-light-color').onchange = onIdea(() => target().set('light', $('bl-light-color').value));
  $('bl-flower-color').onchange = onIdea(it => { for (const i of sel) {const f=it.s.flowers[i]??={};f.color=$('bl-flower-color').value;delete f.colorFade;} });
  $('bl-sel-lit').onclick = onIdea(it => { const lit = new Set(piece.userData.bloom.lit), on = ![...sel].every(i => lit.has(i)); for (const i of sel) (it.s.flowers[i] ??= {}).lit = on; });
  $('bl-scope-clear').onclick = () => { sel.clear(); drawSel(); };
  $('bl-show-lights').onchange = () => { const m = piece?.getObjectByName('Light positions'); if (m) m.visible = $('bl-show-lights').checked; };
  $('bl-planter-h').onchange = onIdea(it => { const v = Math.round(Number($('bl-planter-h').value)); if (v > 0) it.s.planter = {heightIn: Math.min(96, v)}; });
  for (const b of document.querySelectorAll('[data-bl-paint]')) b.onclick = () => { paintMode = b.dataset.blPaint; for (const x of document.querySelectorAll('[data-bl-paint]')) x.setAttribute('aria-pressed', String(x === b)); };
  $('bl-size-form').onsubmit = e => {
    e.preventDefault(); if (!box) return;
    box.W = Math.max(12, +$('bl-w').value) / 12; box.H = Math.max(12, +$('bl-h').value) / 12; box.D = Math.max(6, +$('bl-d').value) / 12;
    box.touch = contacts(); drawGuide(); if (step === 'studio') { for (const it of ideas) { it.state = 'queued'; it.thumb = null; } show(cur); pump(); } save();
  };
  const startDraw = () => { reset();save(); step = 'draw'; $('bl-size').open=true; ui(); say('Drawing is on. Tap or click a surface to place the box, or drag on it to size the box.'); };
  $('bl-draw').onclick = startDraw;
  $('bl-go').onclick = () => {
    if (!box) return; $('bl-size').open=false; step = 'studio'; box.touch = contacts(); drawGuide(); frameBox();
    while(ideas.length<FIRST_BATCH) ideas.push(newIdea(ideas.length)); ui(); show(Math.max(cur, 0)); pump();
    say(growingNotice);
  };
  $('bl-fine-tune').onclick=e=>{e.preventDefault();$('bl-scope').scrollIntoView({block:'center'});};
  $('bl-frame').onclick = () => box && frameBox();
  $('bl-see-room').onclick = () => {
    if (!box) return;
    frameBox();
    $('view').scrollIntoView({block:'start'});
  };
  $('bl-clear').onclick = () => { reset(); ui(); save(); say('Cleared. Tap Draw bloom box to start again.'); };
  $('bl-generate').onclick = () => generate();
  function reset() { cancelTalk();clearTimeout(genTimer);clearTimeout(building);for(const it of ideas)clearTimeout(it.thumbTimer);pendingThumbs.clear();building=null;drag=null;brush.hidden=true; box = null; ideas = []; cur = -1; sel.clear(); swap(null); fuzz.clear(); drawSel(); drawGuide(); step = 'idle'; $('bl-made').hidden = true; }
  const viewOptions=$('view-options');
  viewOptions.onclick=()=>viewOptions.setAttribute('aria-expanded',String(viewOptions.getAttribute('aria-expanded')!=='true'));
  function ui() {
    $('bl-start').hidden = step === 'studio'; $('bl-go').hidden = step !== 'ready'; $('bl-size').hidden = !box;
    const drawing=step==='draw'||step==='height';
    $('bl-draw').setAttribute('aria-pressed',String(drawing));
    $('bl-draw').textContent=drawing?'Drawing on':step==='ready'?'Redraw bloom box':'Draw bloom box';
    $('bloom').toggleAttribute('data-drawing',drawing);
    if(!drawing||!active())viewOptions.setAttribute('aria-expanded','false');
    $('bl-studio').hidden = step !== 'studio'; $('budget-preview').hidden = step !== 'studio'; syncOrbit();guide.visible=active()&&!talkReview;selFx.visible=active()&&!talkReview;
    $('bl-tray').hidden = !(step === 'studio' && active()); drawGuide();
  }

  // ---- pointer: draw footprint → pull height → paint ----
  function surfacePoint(e) { const h = hitRoot(e); return h ? {p: h.point.clone(), n: worldNormal(h).multiplyScalar(worldNormal(h).dot(ray(e).ray.direction) > 0 ? -1 : 1)} : null; }
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0 || !active()) return;
    if (step === 'draw') {
      const s = surfacePoint(e); if (!s) { say('Start the box on a surface in the model.'); return; }
      const floor = Math.abs(s.n.y) > .7;
      // Footprint plane: floors draw W×D on the ground; walls draw W×H on the wall.
      let n = floor ? camera.getWorldDirection(new T.Vector3()).setY(0).negate().normalize() : s.n.clone().setY(0).normalize();
      if (!floor && n.lengthSq() < .01) return;
      const u = new T.Vector3().crossVectors(new T.Vector3(0, 1, 0), n).normalize();
      const plane = floor ? new T.Plane(new T.Vector3(0, 1, 0), -s.p.y) : new T.Plane().setFromNormalAndCoplanarPoint(s.n.clone().setY(0).normalize(), s.p);
      drag = {kind: 'draw', floor, n, u, plane, a: s.p.clone(), id: e.pointerId}; syncOrbit(); canvas.setPointerCapture(e.pointerId); e.stopImmediatePropagation(); e.preventDefault(); return;
    }
    if ((step === 'ready' || step === 'height') && ray(e).intersectObject(handle, false)[0] && handle.parent) {
      drag = {kind: 'height', id: e.pointerId}; syncOrbit(); canvas.setPointerCapture(e.pointerId); e.stopImmediatePropagation(); e.preventDefault(); return;
    }
    if (step === 'studio' && piece) {
      const mode = e.metaKey || e.ctrlKey ? 'remove' : e.shiftKey ? 'add' : paintMode;
      const onFlower = flowersUnder(e.clientX, e.clientY, 4).length || e.shiftKey || e.metaKey || e.ctrlKey || e.pointerType !== 'mouse' && paintMode !== 'orbit';
      if (paintMode === 'orbit' && e.pointerType !== 'mouse') return;
      if (!onFlower) return;
      drag = {kind: 'paint', mode, id: e.pointerId, moved: false, x: e.clientX, y: e.clientY}; syncOrbit(); canvas.setPointerCapture(e.pointerId);
      paint(e, true); e.stopImmediatePropagation(); e.preventDefault();
    }
  }, true);
  canvas.addEventListener('pointermove', e => {
    if (!drag) { if (step === 'studio' && active() && piece && e.pointerType === 'mouse') { const n = flowersUnder(e.clientX, e.clientY, 4).length; canvas.style.cursor = n ? (e.metaKey ? 'zoom-out' : 'cell') : ''; } return; }
    if (drag.kind === 'draw') {
      const p = new T.Vector3(); if (!ray(e).ray.intersectPlane(drag.plane, p)) return;
      const d = p.clone().sub(drag.a), x = d.dot(drag.u), y = drag.floor ? 0 : d.y, z = drag.floor ? d.dot(drag.n) : 0;
      const x0 = Math.min(0, x), W = Math.abs(x);
      if (drag.floor) {
        const z0 = Math.min(0, z), D = Math.abs(z);
        const o = drag.a.clone().add(drag.u.clone().multiplyScalar(x0)).add(drag.n.clone().multiplyScalar(z0));
        box = {o: o.toArray(), u: drag.u, n: drag.n, W: Math.max(.3, W), D: Math.max(.3, D), H: .05, floorDrawn: true};
      } else {
        const y0 = Math.min(0, y), H = Math.abs(y);
        const o = drag.a.clone().add(drag.u.clone().multiplyScalar(x0)).add(new T.Vector3(0, y0, 0)).add(drag.n.clone().multiplyScalar(.02));
        box = {o: o.toArray(), u: drag.u, n: drag.n, W: Math.max(.3, W), H: Math.max(.3, H), D: .05, floorDrawn: false};
      }
      setFrame(); step = 'draw'; drawGuide(); e.stopImmediatePropagation();
    } else if (drag.kind === 'height') {
      // Closest point on the handle's axis (up for floor boxes, out for wall boxes).
      const inv = frame.matrixWorld.clone().invert(), r = ray(e).ray, o = r.origin.clone().applyMatrix4(inv), d = r.direction.clone().transformDirection(inv);
      const axis = box.floorDrawn ? new T.Vector3(0, 1, 0) : new T.Vector3(0, 0, 1), c = box.floorDrawn ? new T.Vector3(box.W / 2, 0, box.D / 2) : new T.Vector3(box.W / 2, box.H / 2, 0);
      const w0 = c.clone().sub(o), b = axis.dot(d), den = 1 - b * b;
      if (den > 1e-4) { const t = (b * d.dot(w0) - axis.dot(w0)) / den; if (box.floorDrawn) box.H = clamp(t, 1, 30); else box.D = clamp(t, .33, 20); drawGuide(); }
      e.stopImmediatePropagation();
    } else if (drag.kind === 'paint') { drag.moved = true; paint(e, false); e.stopImmediatePropagation(); }
  }, true);
  canvas.addEventListener('pointerup', e => {
    const d = drag; drag = null; brush.hidden = true; if (!d) return;
    if (d.kind === 'draw') {
      if (!box || box.W < .9 || (box.floorDrawn ? box.D : box.H) < .9) { // a click (or tiny drag): drop a ready-made box centred where they clicked
        const W = 3, S = drag0Size(d), c = d.a.clone();
        const o = d.floor ? c.clone().sub(d.u.clone().multiplyScalar(W / 2)).sub(d.n.clone().multiplyScalar(S / 2)) : c.clone().sub(d.u.clone().multiplyScalar(W / 2)).sub(new T.Vector3(0, S / 2, 0)).add(d.n.clone().multiplyScalar(.02));
        box = d.floor ? {o: o.toArray(), u: d.u, n: d.n, W, D: S, H: .05, floorDrawn: true} : {o: o.toArray(), u: d.u, n: d.n, W, H: S, D: .05, floorDrawn: false};
        setFrame();
      }
      if (box.floorDrawn) { box.H = clamp(Math.max(box.W, box.D) * 1.3, 2, 12); }
      else { box.D = clamp(Math.min(box.W, box.H) * .45, .75, 6); const o = new T.Vector3(...box.o); if (o.y - floorBelow(o) < 1.2) { box.H += o.y - floorBelow(o); o.y = floorBelow(o); box.o = o.toArray(); } setFrame(); }
      box.touch = contacts(); step = 'ready'; syncOrbit(); ui(); frameBox();
      say(box.floorDrawn ? 'Drag the purple dot up to set how tall it grows, then tap Bloom it.' : 'Drag the purple dot to set how far it reaches out from the wall, then tap Bloom it.');
    } else if (d.kind === 'height') { syncOrbit(); box.touch = contacts(); drawGuide(); frameBox(); save(); }
    else if (d.kind === 'paint') { syncOrbit(); drawSel(); }
  }, true);
  function drag0Size(d) { return d.floor ? 2 : 4; }
  function floorBelow(p) { const h = new T.Raycaster(p.clone().add(new T.Vector3(0, .2, 0)), new T.Vector3(0, -1, 0), 0, 30).intersectObject(root, true).find(h => visible(h.object) && h.face && worldNormal(h).y > .7); return h ? h.point.y : p.y; }
  addEventListener('keydown', e => { if (e.key === 'Escape' && active() && step === 'studio' && sel.size) { sel.clear(); drawSel(); say('Whole bloom selected.'); } });

  // ---- Generate model: printable pieces + shopping list ----
  async function generate() {
    const it = idea(); if (!it || it.state !== 'done' || !piece) { say('Wait for this idea to finish growing first.'); return; }
    say('Making the printable pieces…'); await new Promise(r => setTimeout(r, 30));
    const S = FT_MM, files = {}, rows = [], P = piece.userData.bloom.plan, stems = piece.userData.bloom.stems, exp = new STLExporter();
    const add = (name, geo, what, fits = true) => {
      geo.scale(S, S, S); geo.computeBoundingBox(); const sz = geo.boundingBox.getSize(new T.Vector3());
      const m = new T.Mesh(geo); files[`pieces/${name}.stl`] = new Uint8Array(exp.parse(m, {binary: true}).buffer);
      rows.push({name, what, mm: [sz.x, sz.y, sz.z].map(v => Math.round(v)), fits: Math.max(sz.x, sz.y, sz.z) <= BED_MM + .5 && fits}); geo.dispose();
    };
    const pal = PALETTES[it.s.palette], bore = SPINE_BORE_MM / 2 / S;
    for (const st of stems) {
      const id = String(st.i + 1).padStart(2, '0'), ro = Math.max(st.rad, (SPINE_BORE_MM / 2 + 1.6) / S);
      for (let k = 0; k < st.pieces; k++) add(`stem-${id}-part-${k + 1}-of-${st.pieces}`, tubePiece(st.curve, k / st.pieces, (k + 1) / st.pieces, ro, bore), `Stem ${st.i + 1}, piece ${k + 1} (slides onto the spine)`);
    }
    for (const a of piece.userData.bloom.accents ?? []) { // twigs and vines: printed solid, ends glued into the planter lid
      const id = String(a.k + 1).padStart(2, '0'), n = Math.max(1, Math.ceil(a.len / (BED_MM * .9 / S))), ro = Math.max(a.rad, 2.2 / S);
      const label = a.kind === 'twig' ? 'Bare twig' : a.kind === 'branch' ? 'Branch' : 'Ivy vine';
      for (let k = 0; k < n; k++) add(`${a.kind}-${id}-part-${k + 1}-of-${n}`, tubePiece(a.curve, k / n, (k + 1) / n, ro, a.kind === 'branch' ? SPINE_BORE_MM / 2 / S : .4 / S), `${label} ${a.k + 1}, piece ${k + 1} (printed solid; glue end to end, base into the planter lid)`);
      a.leaves.forEach((lg, j) => add(`${a.kind}-${id}-leaf-${j + 1}`, solidify(lg.clone().deleteAttribute('milk').deleteAttribute('path'), PETAL_MM / S), `${label} ${a.k + 1}, leaf ${j + 1} (glue onto the vine)`));
    }
    piece.updateMatrixWorld(true);
    piece.traverse(o => {
      const b = o.userData.bloom; if (!o.isMesh || !b || b.flower === undefined || !o.geometry.attributes.milk) return;
      if (b.role === 'flower' && o.name.endsWith('petals')) {
        const b0 = P.blooms[b.flower], spec = BLOOMS[b0.type](b0.r, rng(b0.seed), b0.open ?? 1), id = String(b.flower + 1).padStart(2, '0');
        const petals = spec.parts.filter(x => x.role === 'petal').map(x => solidify(x.geo, PETAL_MM / S));
        const whole = petals.length > 1 ? mergeAll(petals) : petals[0];
        whole.computeBoundingBox(); const big = Math.max(...whole.boundingBox.getSize(new T.Vector3()).toArray()) * S > BED_MM;
        if (!big) add(`flower-${id}-head`, whole, `Flower ${b.flower + 1} head, all petals in one print`);
        else petals.forEach((g, k) => add(`flower-${id}-petal-${String(k + 1).padStart(2, '0')}`, g, `Flower ${b.flower + 1}, petal ${k + 1} (glue or clip to the centre)`));
        const center = mergeAll(spec.parts.filter(x => x.role === 'center').map(x => x.geo.index ? x.geo.toNonIndexed() : x.geo));
        add(`flower-${id}-centre`, center, `Flower ${b.flower + 1} centre: milky, holds the light, presses onto the spine`);
      } else if (b.role === 'leaf') add(`leaf-${String(b.flower + 1).padStart(2, '0')}`, solidify(o.geometry.clone().deleteAttribute('milk').deleteAttribute('path'), PETAL_MM / S), `Leaf on stem ${b.flower + 1}`);
    });
    const shop = shopping(P, stems, PARTS);
    const sheet = buildSheet(it, P, stems, rows, shop);
    files['steel-base.txt'] = strToU8(sheet.base);
    files['build-sheet.html'] = strToU8(sheet.html); files['build-sheet.txt'] = strToU8(sheet.txt);
    const zip = zipSync(files, {level: 6});
    download(new Blob([zip], {type: 'application/zip'}), `bloom-idea-${cur + 1}-pieces.zip`);
    lastMade = {rows, shop, files: Object.keys(files)};
    $('bl-made').hidden = false; $('bl-made').innerHTML = sheet.summary;
    $('bl-sheet-dl').onclick = () => download(new Blob([sheet.html], {type: 'text/html'}), `bloom-idea-${cur + 1}-build-sheet.html`);
    say(`Made ${rows.length} printable pieces and the shopping list.`);
  }
  let lastMade = null;
  function mergeAll(list) {
    const pos = [], idx = []; let off = 0;
    for (const g0 of list) { const g = g0.index ? g0 : g0; const p = g.attributes.position; for (let k = 0; k < p.count; k++) pos.push(p.getX(k), p.getY(k), p.getZ(k)); if (g.index) for (const v of g.index.array) idx.push(v + off); else for (let k = 0; k < p.count; k++) idx.push(k + off); off += p.count; }
    const r = new T.BufferGeometry(); r.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); r.setIndex(idx); r.computeVertexNormals(); return r;
  }
  function buildSheet(it, P, stems, rows, shop) {
    const s = it.s, inch = v => `${Math.round(v * 12)} in`, money = v => `$${v.toFixed(2)}`, esc = t => String(t).replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));
    const counts = {stem: rows.filter(r => r.name.startsWith('stem')).length, flower: rows.filter(r => r.name.startsWith('flower')).length, leaf: rows.filter(r => r.name.startsWith('leaf')).length, planter: rows.filter(r => r.name.startsWith('planter')).length, accent: rows.filter(r => /^(twig|vine|branch)/.test(r.name)).length};
    const baseTxt = `Black steel base: ${inch(P.baseW)} wide × ${inch(P.baseD)} deep × ${inch(P.baseH)} tall, the full footprint of the bloom box. Made by a local metal fabricator (get a quote): welded steel box, matte black powder coat, removable top plate with one hole per stem (positions on the base drawing). The light controller and power supply sit inside it; add a small vent and a cord exit at the back.`;
    const fade = `Milky at the base, turning to clear colour ${Math.round(s.fadeAt * 100)}% of the way up each stem, over ${Math.round(s.fadeLen * 100)}% of its length.`;
    const petalFades = P.blooms.flatMap((_,i) => {
      const stops = s.flowers[i]?.colorFade;
      return stops ? [`Flower ${i+1}: ${stops[0]} base fading to ${stops[1]} tips.`] : [];
    });
    const txt = [`BLOOM — idea ${cur + 1} build sheet`, '', `Size: ${inch(box.W)} wide × ${inch(box.H)} tall × ${inch(box.D)} deep`, `Style: ${STYLES[s.style].label} · Colours: ${PALETTES[s.palette].label}`,
      `Printed pieces: ${rows.length} (${counts.stem} stem, ${counts.flower} flower, ${counts.leaf} leaf, ${counts.accent ? `, ${counts.accent} branch, twig and vine` : ''}). Every piece is ${BED_MM} mm or less unless marked.`, fade, ...(petalFades.length ? ['', 'PETAL COLOUR GUIDE (STL files contain geometry only)', ...petalFades] : []), '', 'BASE', baseTxt, '',
      'SHOPPING LIST', ...shop.rows.map(r => `${r.qty} × ${r.part.name} — ${money(r.part.each)} each — ${r.note}\n   ${r.part.url}\n   ${r.part.why}`), `Parts total about ${money(shop.total)} before tax and shipping. Printing is quoted separately by the print service.`, '',
      'HOW TO PRINT', ...MAKING.print.map(x => `• ${x}`), MAKING.plastic, '', 'HOW IT GOES TOGETHER', ...MAKING.assembly.map((x, i) => `${i + 1}. ${x}`), '', MAKING.click, '', `Repair: ${MAKING.repair}`, `Moving it: ${MAKING.transport}`, '', `Test first: ${MAKING.risk}`, '',
      'PIECES', ...rows.map(r => `${r.name}.stl — ${r.what} — ${r.mm.join(' × ')} mm${r.fits ? '' : ' — LARGER THAN THE PRINTER, print at a service bureau or split'}`), '',
      'Planning file. Petals are 1.6 mm thick; have the print service check thin areas before printing. Have an electrician look over the power and wiring before install.'].join('\n');
    const html = `<!doctype html><meta charset="utf-8"><title>Bloom idea ${cur + 1} build sheet</title><style>body{font:15px/1.5 Georgia,serif;max-width:860px;margin:32px auto;padding:0 20px;color:#2a2530}h1{font-weight:400}h2{font:600 12px system-ui;letter-spacing:.12em;color:#6d4bd1;margin-top:28px}table{border-collapse:collapse;width:100%;font:13px system-ui}td,th{border-bottom:1px solid #e5e0ec;padding:6px 4px;text-align:left;vertical-align:top}.warn{color:#a3361f}</style>
<h1>Bloom · idea ${cur + 1}</h1><p>${inch(box.W)} wide × ${inch(box.H)} tall × ${inch(box.D)} deep · ${esc(STYLES[s.style].label)} · ${esc(PALETTES[s.palette].label)}<br>${rows.length} printed pieces · ${shop.lights} lights · ${esc(fade)}</p>
${petalFades.length ? `<h2>PETAL COLOUR GUIDE</h2><p>STL files contain geometry only.</p><ul>${petalFades.map(line=>`<li>${esc(line)}</li>`).join('')}</ul>` : ''}
<h2>BASE</h2><p>${esc(baseTxt)}</p><h2>SHOPPING LIST</h2><table><tr><th>Qty</th><th>Part</th><th>Each</th><th>Why</th></tr>${shop.rows.map(r => `<tr><td>${r.qty}</td><td><a href="${r.part.url}">${esc(r.part.name)}</a><br><small>${esc(r.note)}</small></td><td>${money(r.part.each)}</td><td>${esc(r.part.why)}</td></tr>`).join('')}</table><p>Parts total about <b>${money(shop.total)}</b> before tax and shipping. Printing is quoted separately.</p>
<h2>HOW TO PRINT</h2><ul>${MAKING.print.map(x => `<li>${esc(x)}</li>`).join('')}</ul><p>${esc(MAKING.plastic)}</p>
<h2>HOW IT GOES TOGETHER</h2><ol>${MAKING.assembly.map(x => `<li>${esc(x)}</li>`).join('')}</ol><p>${esc(MAKING.click)}</p><p><b>Repair:</b> ${esc(MAKING.repair)}<br><b>Moving it:</b> ${esc(MAKING.transport)}</p><p class="warn"><b>Test first:</b> ${esc(MAKING.risk)}</p>
<h2>PIECES (${rows.length})</h2><table><tr><th>File</th><th>What</th><th>Size (mm)</th></tr>${rows.map(r => `<tr><td>${esc(r.name)}.stl</td><td>${esc(r.what)}</td><td class="${r.fits ? '' : 'warn'}">${r.mm.join(' × ')}${r.fits ? '' : ' (too big for a desktop printer)'}</td></tr>`).join('')}</table>
<p><small>Planning file. Petals are 1.6 mm thick; have the print service check thin areas. Have an electrician look over the power and wiring before install.</small></p>`;
    const summary = `<p class="eyebrow">MODEL MADE</p><p><b>${rows.length} printable pieces</b> (${counts.stem} stem, ${counts.flower} flower, ${counts.leaf} leaf) plus a black steel base to have made, and a shopping list for <b>${shop.lights} lights</b>, about <b>${money(shop.total)}</b> in parts. The download has every piece and the build sheet.</p><button id="bl-sheet-dl" type="button">Open build sheet</button>`;
    return {txt, html, summary, base: baseTxt};
  }

  // ---- persistence ----
  const snapshot = () => step==='studio'&&box ? structuredClone({box:{...box,u:box.u.toArray(),n:box.n.toArray()},step,cur,ideas:ideas.map(({s})=>({s}))}) : null;
  function save() { return onChange(snapshot()); }
  function restore(s) {
    if(JSON.stringify(snapshot())===JSON.stringify(s))return;
    reset();
    if(s){
      box={...s.box,u:new T.Vector3(...s.box.u),n:new T.Vector3(...s.box.n)};setFrame();
      ideas=structuredClone(s.ideas).map(({s})=>({s,thumb:null,state:'done'}));
      step='studio';$('bl-size').open=false;$('bl-step').hidden=true;show(s.cur);
    }else if(active()){$('bl-step').textContent='Tap Draw bloom box to start again.';$('bl-step').hidden=false;}
    ui();renderStrip();pump();
  }
  let talkReview=false,talkPreview=null;
  // A separate stage means neither walls nor foreground objects can obscure the idea.
  // Display locally in the same renderer, keeping the editor camera and model intact.
  const talkStage=new T.Scene(), talkCamera=new T.OrthographicCamera(-1,1,1,-1,.01,1000);
  talkStage.background=new T.Color('#393842');
  const talkMaterials=new Map(); let reviewModel;
  function renderTalk(){
    const model=talkPreview?.display??piece;
    if(!talkReview||!model)return false;
    const label=$('pt-bloom-unplaced'), rect=canvas.getBoundingClientRect();
    const w=rect.width,h=rect.height;
    const top=8,bottom=h-8;
    label.style.top=`${top}px`;
    const upper=top+label.offsetHeight+6, lower=Math.max(upper+1,bottom);
    if(reviewModel!==model){
      reviewModel=model;
      talkStage.clear();
      for(const material of talkMaterials.values())material.dispose();
      talkMaterials.clear();
    }
    // Review the palette without the studio's translucent plastic and room lighting.
    const parent=model.parent;
    talkStage.add(model);
    try{
      model.traverse(o=>{if(!o.isMesh||!o.userData.bloom)return;
        const original=o.material;
        if(o.userData.bloom.role==='planter'||o.userData.bloom.role==='flower'&&!o.name.endsWith('centre')||!original.emissiveIntensity){
          if(!talkMaterials.has(o))talkMaterials.set(o,new T.MeshBasicMaterial({color:original.color,vertexColors:!!o.geometry.attributes.color,side:original.side,toneMapped:false}));
        }else if(!talkMaterials.has(o))talkMaterials.set(o,new T.MeshBasicMaterial({color:original.color.clone().lerp(original.emissive,.65),side:original.side,toneMapped:false}));
        talkMaterials.get(o).userData.original=original;o.material=talkMaterials.get(o);
      });
      const H=Math.max(box.H,talkPreview?.display?.userData.bloom.plan.box.H??box.H);
      const bounds=new T.Box3(new T.Vector3(),new T.Vector3(box.W,H,box.D));
      const center=bounds.getCenter(new T.Vector3());
      const radius=Math.max(.1,bounds.getSize(new T.Vector3()).length()*.5);
      talkCamera.position.copy(center).add(new T.Vector3(.24,.12,1).normalize().multiplyScalar(radius*3));
      talkCamera.lookAt(center);
      talkCamera.updateMatrixWorld(true);
      const cameraBounds=bounds.clone().applyMatrix4(talkCamera.matrixWorldInverse);
      const size=cameraBounds.getSize(new T.Vector3()), midpoint=cameraBounds.getCenter(new T.Vector3());
      const perPixel=Math.max(1.06*size.x/Math.max(w-24,1),1.06*size.y/(lower-upper));
      const dy=midpoint.y+((upper+lower)/2-h/2)*perPixel;
      talkCamera.left=midpoint.x-w*perPixel/2;talkCamera.right=midpoint.x+w*perPixel/2;
      talkCamera.top=h*perPixel/2+dy;talkCamera.bottom=-h*perPixel/2+dy;
      talkCamera.updateProjectionMatrix();
      renderer.render(talkStage,talkCamera);
    }finally{
      for(const [mesh,mat] of talkMaterials)mesh.material=mat.userData.original;
      parent.add(model);
    }
    return true;
  }
  function setTalkReview(on){
    if(talkReview===on)return;
    talkReview=on;guide.visible=selFx.visible=active()&&!on;
    if(!on){for(const material of talkMaterials.values())material.dispose();talkMaterials.clear();reviewModel=null;}
    // Thumbnail readbacks flush the same GPU queue as the live preview. Keep
    // them out of the decision flow; resume the strip when it is visible again.
    if(on){
      clearTimeout(genTimer);clearTimeout(building);building=null;
      for(const it of ideas)if(it.state==='working')it.state='queued';
    }else{
      for(const it of pendingThumbs)queueThumb(it);
      pump();
    }
  }
  ui(); renderStrip();

  const talkToken=()=>JSON.stringify([cur,box,idea()?.s,[...sel]]);
  function talkSubject(){return active()&&step==='studio'&&idea()?.state==='done'?[{id:`bloom:${cur}`,name:`Floral arrangement${sel.size?` · ${sel.size} flowers selected`:''}`,revision:talkToken()}]:[];}
  function stageTalk(request){
    const it=idea();if(!talkSubject().length||!piece)throw Error('Wait for this idea to finish generating.');
    const {state,summary,changes}=stageBloom(box,it.s,sel,request.ops,isBacked());
    return {bloom:true,token:talkToken(),state,changes:[`Idea ${cur+1}`,...changes],summary:`Idea ${cur+1} · ${summary}`,label:`Bloom idea ${cur+1} · ${summary}`};
  }
  function previewTalk(p){
    if(p.token!==talkToken())throw Error('The Bloom idea changed. Preview it again.');
    const display=build(box,p.state,isBacked());talkPreview={original:piece,display};piece.visible=false;frame.add(display);
    display.getObjectByName('Light positions').visible=$('bl-show-lights').checked;
  }
  function cancelTalk(){if(!talkPreview)return;const {original,display}=talkPreview;talkPreview=null;
    original.visible=true;display.removeFromParent();display.traverse(o=>o.geometry?.dispose());
  }
  function commitTalk(p){
    if(p.token!==talkToken())throw Error('The Bloom idea changed. Preview it again.');
    const before=idea().s;idea().s=p.state;
    if(!refreshCurrent()){idea().s=before;refreshCurrent();throw Error('Couldn’t save the Bloom in this browser. Your request is still here.');}
    return {bloom:true,token:talkToken(),before};
  }
  function undoTalk(r){if(r.token!==talkToken())return false;const after=idea().s;idea().s=r.before;if(refreshCurrent())return true;idea().s=after;refreshCurrent();return false;}
  return {
    restore,talkSubject,stageTalk,previewTalk,cancelTalk,commitTalk,undoTalk,setTalkReview,renderTalk,
    busy: () => active() && ['draw', 'height', 'ready', 'studio'].includes(step),
    tabShown: () => { if (active() && step === 'idle') startDraw(); ui(); if (active() && step === 'studio') pump(); },
    frame: () => { if (selFx.visible && selFx.children.length) billboard();  },
    qa: () => ({step, box: box && {...box, u: box.u.toArray(), n: box.n.toArray()}, cur, ideas: ideas.map(x => ({state: x.state, s: structuredClone(x.s), thumb: !!x.thumb})), sel: [...sel],
      handle: handle.parent ? handle.getWorldPosition(new T.Vector3()).toArray() : null, frameInverse: frame.matrixWorld.clone().invert().toArray(), frameMatrix: frame.matrixWorld.toArray(),
      lit: piece?.userData.bloom.lit.length ?? null, flowers: piece?.userData.bloom.plan.blooms.length ?? null, made: lastMade && {count: lastMade.rows.length, rows: lastMade.rows, shop: {lights: lastMade.shop.lights, total: lastMade.shop.total, rows: lastMade.shop.rows.map(r => ({name: r.part.name, qty: r.qty, url: r.part.url}))}, files: lastMade.files}}),
    piece: () => piece,
  };
}
