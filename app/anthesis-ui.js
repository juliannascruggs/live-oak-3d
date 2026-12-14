// Anthesis studio: wall pick → draw size → set depth → imagine → cycle → lights/plastic → build sheet.
import * as T from 'three';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';
import {build, defaults, sheetText} from './anthesis.js';
import {STYLES, PALETTES, LIGHT_SYSTEMS, PLASTICS} from './anthesis-data.js';

const KEY = 'anthesis-v1';

export function wireAnthesis({$, scene, root, camera, orbit, canvas, ray, visible, status, download, tab}) {
  let step = 'idle', wall = null, box = null, params = defaults(), piece = null, tapMode = 'plastic', kept = [];
  let drag = null;
  const frame = new T.Group(); frame.name = 'Anthesis placement'; scene.add(frame);
  const guide = new T.Group(); guide.name = 'Anthesis guide'; frame.add(guide);
  const handle = new T.Mesh(new T.SphereGeometry(.26, 20, 14), new T.MeshBasicMaterial({color: '#e2a640', depthTest: false, transparent: true, opacity: .95}));
  handle.renderOrder = 30; handle.name = 'Depth handle';
  const active = () => document.querySelector('[data-tab=anthesis]')?.getAttribute('aria-pressed') === 'true';
  const say = t => { $('an-step').textContent = t; status(t); };
  const hitsRoot = e => ray(e).intersectObject(root, true).filter(h => visible(h.object) && h.face);
  const worldNormal = h => h.face.normal.clone().transformDirection(h.object.matrixWorld).normalize();

  function down(point, n) {
    const r = new T.Raycaster(point.clone().add(n.clone().multiplyScalar(.6)).add(new T.Vector3(0, .2, 0)), new T.Vector3(0, -1, 0), 0, 40);
    const h = r.intersectObject(root, true).find(h => visible(h.object) && h.face && worldNormal(h).y > .7);
    return h ? h.point.y : 0;
  }
  function clearance(point, n) {
    const r = new T.Raycaster(point.clone().add(n.clone().multiplyScalar(.05)), n, 0, 60);
    const h = r.intersectObject(root, true).find(h => visible(h.object));
    return h ? h.distance : 30;
  }
  function setFrame() {
    const m = new T.Matrix4().makeBasis(wall.u, new T.Vector3(0, 1, 0), wall.n);
    m.setPosition(wall.o.clone().add(wall.n.clone().multiplyScalar(.04)));
    frame.matrixAutoUpdate = false; frame.matrix.copy(m); frame.updateMatrixWorld(true);
  }
  function snap() {
    const dist = Math.max(3.2, Math.min(13, wall.clear - .6));
    const target = wall.o.clone().setY(wall.floor + 4.2);
    if (box) target.add(wall.u.clone().multiplyScalar(box.x + box.W / 2)).setY(wall.floor + box.y + box.H / 2);
    orbit.target.copy(target); camera.position.copy(target.clone().add(wall.n.clone().multiplyScalar(dist))); orbit.update();
  }
  function local(e) { // pointer → wall-plane local coords (x along wall, y above floor)
    const r = ray(e), plane = new T.Plane().setFromNormalAndCoplanarPoint(wall.n, wall.o), p = new T.Vector3();
    if (!r.ray.intersectPlane(plane, p)) return null;
    return {x: p.clone().sub(wall.o).dot(wall.u), y: p.y - wall.floor};
  }
  function drawGuide() {
    guide.clear();
    if (!box) return;
    const g = new T.BoxGeometry(box.W, box.H, Math.max(box.D, .05)).translate(box.x + box.W / 2, box.y + box.H / 2, Math.max(box.D, .05) / 2);
    const edges = new T.LineSegments(new T.EdgesGeometry(g), new T.LineBasicMaterial({color: '#d58a2a', depthTest: false, transparent: true, opacity: step === 'design' ? .22 : 1}));
    edges.renderOrder = 25; guide.add(edges);
    if (step === 'draw' || step === 'depth') {
      const fill = new T.Mesh(new T.PlaneGeometry(box.W, box.H).translate(box.x + box.W / 2, box.y + box.H / 2, .02), new T.MeshBasicMaterial({color: '#f0b04a', transparent: true, opacity: .18, depthWrite: false, side: T.DoubleSide}));
      guide.add(fill);
    }
    if (step === 'depth' || step === 'design') { handle.position.set(box.x + box.W / 2, box.y + (step === 'design' ? .15 : box.H / 2), Math.max(box.D, .05)); guide.add(handle); }
    $('an-w').value = Math.round(box.W * 12); $('an-h').value = Math.round(box.H * 12); $('an-d').value = Math.round(box.D * 12);
  }
  function imagine() {
    if (piece) { piece.traverse(o => o.geometry?.dispose()); piece.removeFromParent(); piece = null; }
    if (!box || step === 'idle') return;
    piece = build({W: box.W, H: box.H, D: box.D}, params);
    piece.position.set(box.x, box.y, 0); frame.add(piece);
    const s = piece.userData.anthesis.sheet;
    $('an-sheet').textContent = `${s.blooms} flowers · ${s.pieces} printed pieces · ${s.leds} LEDs · about ${s.watts.toFixed(0)} W`;
    $('an-idea').textContent = `Idea ${params.seed}`;
    $('an-system-note').textContent = LIGHT_SYSTEMS[params.system].short;
    $('an-repair').textContent = `Repair: ${LIGHT_SYSTEMS[params.system].repair} Moving it: ${LIGHT_SYSTEMS[params.system].transport}`;
    save();
  }
  function save() { try { localStorage.setItem(KEY, JSON.stringify({wall: wall && {o: wall.o.toArray(), n: wall.n.toArray(), floor: wall.floor, clear: wall.clear}, box, params, step, kept})); } catch { /* storage off */ } }
  function show(s) {
    step = s;
    for (const id of ['an-place', 'an-size', 'an-design']) $(id).hidden = true;
    if (s === 'pick' || s === 'idle') $('an-place').hidden = false;
    if (s === 'draw' || s === 'depth') { $('an-place').hidden = false; $('an-size').hidden = false; }
    if (s === 'design') { $('an-size').hidden = false; $('an-design').hidden = false; }
    $('an-pick').setAttribute('aria-pressed', String(s === 'pick'));
    $('an-imagine').hidden = s !== 'depth';
    orbit.enabled = s !== 'draw';
    drawGuide();
  }
  function setWall(h) {
    let n = worldNormal(h); const dir = camera.getWorldDirection(new T.Vector3());
    if (n.dot(dir) > 0) n.negate();
    n.y = 0; n.normalize();
    const u = new T.Vector3().crossVectors(n.clone().negate(), new T.Vector3(0, 1, 0)).normalize();
    wall = {o: h.point.clone(), n, u, floor: down(h.point, n), clear: clearance(h.point, n)};
    wall.o.y = wall.floor; box = null; setFrame();
    if (piece) { piece.removeFromParent(); piece = null; }
    snap(); show('draw');
    say('Wall chosen. Drag on the wall to draw how wide and tall the piece is.');
  }

  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0 || !active() || !['pick', 'draw', 'depth', 'design'].includes(step) || !wall && step !== 'pick') return;
    if (step === 'pick') { drag = {kind: 'tap', x: e.clientX, y: e.clientY}; return; }
    if (step === 'draw') {
      const p = local(e); if (!p) return;
      drag = {kind: 'draw', a: p, id: e.pointerId}; canvas.setPointerCapture(e.pointerId);
      e.stopImmediatePropagation(); e.preventDefault(); return;
    }
    const hit = ray(e).intersectObject(handle, false)[0];
    if (hit && handle.parent) { drag = {kind: 'depth', id: e.pointerId}; orbit.enabled = false; canvas.setPointerCapture(e.pointerId); e.stopImmediatePropagation(); e.preventDefault(); return; }
    if (step === 'design') drag = {kind: 'flower', x: e.clientX, y: e.clientY};
  }, true);
  canvas.addEventListener('pointermove', e => {
    if (drag?.kind === 'draw') {
      const p = local(e); if (!p) return;
      const x0 = Math.min(drag.a.x, p.x), x1 = Math.max(drag.a.x, p.x), y0 = Math.max(0, Math.min(drag.a.y, p.y)), y1 = Math.max(drag.a.y, p.y);
      box = {x: x0, y: y0, W: Math.max(.5, x1 - x0), H: Math.max(.5, y1 - y0), D: 0};
      drawGuide(); e.stopImmediatePropagation();
    } else if (drag?.kind === 'depth') {
      const r = ray(e).ray, inv = frame.matrixWorld.clone().invert();
      const o = r.origin.clone().applyMatrix4(inv), d = r.direction.clone().transformDirection(inv);
      // Closest point on the local z axis through the box centre.
      const c = new T.Vector3(box.x + box.W / 2, handle.position.y, 0), zAxis = new T.Vector3(0, 0, 1);
      const w0 = c.clone().sub(o), b = zAxis.dot(d), den = 1 - b * b;
      if (den > 1e-4) {
        const t = (b * d.dot(w0) - zAxis.dot(w0)) / den;
        box.D = Math.max(.33, Math.min(wall.clear - .3, t)); drawGuide(); if (step === 'design') { clearTimeout(drag.timer); drag.timer = setTimeout(imagine, 60); }
      }
      e.stopImmediatePropagation();
    }
  }, true);
  canvas.addEventListener('pointerup', e => {
    const d = drag; drag = null;
    if (!d) return;
    if (d.kind === 'tap' && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 7) {
      const h = hitsRoot(e)[0];
      if (!h || Math.abs(worldNormal(h).y) > .35) { say('That is not a wall. Tap a wall.'); return; }
      setWall(h);
    } else if (d.kind === 'draw') {
      if (!box || box.W < .9 || box.H < .9) { box = null; drawGuide(); say('Drag a larger box on the wall (at least 1 ft each way).'); return; }
      if (box.y < 1.2) { box.H += box.y; box.y = 0; }
      box.x = Math.max(box.x, -40); box.D = Math.min(Math.max(.75, Math.min(box.W, box.H) * .45), wall.clear - .3);
      show('depth'); orbit.enabled = true;
      say('Now turn the view to a side angle, then drag the gold dot out from the wall to set the depth. Tap Imagine it when ready.');
    } else if (d.kind === 'depth') {
      orbit.enabled = true; if (step === 'design') imagine();
    } else if (d.kind === 'flower' && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 7 && piece) {
      const h = ray(e).intersectObject(piece, true).find(h => h.object.userData.anthesis?.bloom !== undefined && h.object.visible);
      if (!h) return;
      const i = h.object.userData.anthesis.bloom, o = params.overrides[i] ??= {};
      if (tapMode === 'plastic') { o.plastic = o.plastic === 'clear' ? 'cloudy' : 'clear'; say(`Flower ${i + 1} is now ${o.plastic}.`); }
      else { o.lit = !(o.lit ?? true); say(`Flower ${i + 1} light ${o.lit ? 'on' : 'off'}.`); }
      imagine();
    }
  }, true);

  // Controls
  const fill = (id, obj) => $(id).replaceChildren(...Object.entries(obj).map(([k, v]) => new Option(v.label, k)));
  fill('an-style', STYLES); fill('an-palette', PALETTES); fill('an-system', LIGHT_SYSTEMS);
  for (const id of ['an-pl-petals', 'an-pl-stems', 'an-pl-leaves']) fill(id, id === 'an-pl-petals' ? PLASTICS : {clear: PLASTICS.clear, cloudy: PLASTICS.cloudy});
  const sync = () => {
    $('an-style').value = params.style; $('an-palette').value = params.palette; $('an-system').value = params.system;
    $('an-upright').value = Math.round(params.upright * 100); $('an-lights').checked = params.showLights;
    $('an-pl-petals').value = params.plastic.petals; $('an-pl-stems').value = params.plastic.stems; $('an-pl-leaves').value = params.plastic.leaves;
  };
  $('an-pick').onclick = () => { if (step === 'pick') { show(wall && box ? (piece ? 'design' : 'depth') : 'idle'); return; } show('pick'); say('Tap any wall in the model. Tip: use Hide roof or Ground only to see inside rooms.'); };
  $('an-imagine').onclick = () => { show('design'); params.overrides = {}; imagine(); say('Here is an idea. Use Next idea to cycle, or change the shape, colours and lights below.'); };
  $('an-next').onclick = () => { params.seed++; params.overrides = {}; imagine(); };
  $('an-prev').onclick = () => { params.seed = Math.max(1, params.seed - 1); params.overrides = {}; imagine(); };
  $('an-more-up').onclick = () => { params.upright = Math.min(1, params.upright + .2); sync(); imagine(); };
  $('an-more-down').onclick = () => { params.upright = Math.max(0, params.upright - .2); sync(); imagine(); };
  $('an-upright').oninput = () => { params.upright = $('an-upright').value / 100; imagine(); };
  $('an-style').onchange = () => { params.style = $('an-style').value; imagine(); };
  $('an-palette').onchange = () => { params.palette = $('an-palette').value; imagine(); };
  $('an-system').onchange = () => { params.system = $('an-system').value; imagine(); };
  $('an-lights').onchange = () => { params.showLights = $('an-lights').checked; imagine(); };
  for (const [id, k] of [['an-pl-petals', 'petals'], ['an-pl-stems', 'stems'], ['an-pl-leaves', 'leaves']]) $(id).onchange = () => { params.plastic[k] = $(id).value; params.overrides = Object.fromEntries(Object.entries(params.overrides).map(([i, o]) => [i, {lit: o.lit}])); imagine(); };
  for (const b of document.querySelectorAll('[data-an-tap]')) b.onclick = () => { tapMode = b.dataset.anTap; for (const x of document.querySelectorAll('[data-an-tap]')) x.setAttribute('aria-pressed', String(x === b)); };
  $('an-size-form').onsubmit = e => {
    e.preventDefault(); if (!box) return;
    box.W = Math.max(12, +$('an-w').value) / 12; box.H = Math.max(12, +$('an-h').value) / 12; box.D = Math.max(4, Math.min(+$('an-d').value, (wall.clear - .3) * 12)) / 12;
    drawGuide(); if (step === 'design') imagine();
  };
  $('an-wall-view').onclick = () => wall && snap();
  $('an-keep').onclick = () => {
    kept = [{seed: params.seed, style: params.style, palette: params.palette, upright: params.upright, system: params.system}, ...kept.filter(k => k.seed !== params.seed || k.style !== params.style)].slice(0, 12);
    renderKept(); save(); say(`Kept idea ${params.seed}.`);
  };
  function renderKept() {
    $('an-kept').replaceChildren(...kept.map(k => { const li = document.createElement('li'), b = document.createElement('button'); b.type = 'button';
      b.textContent = `Idea ${k.seed} · ${STYLES[k.style].label} · ${PALETTES[k.palette].label}`;
      b.onclick = () => { Object.assign(params, k, {overrides: {}}); sync(); imagine(); }; li.append(b); return li; }));
  }
  $('an-sheet-dl').onclick = () => { if (!piece) return; download(new Blob([sheetText(box, params, piece.userData.anthesis.sheet)], {type: 'text/plain'}), `anthesis-idea-${params.seed}-build-sheet.txt`); };
  $('an-glb').onclick = async () => {
    if (!piece) return;
    const copy = piece.clone(true); copy.getObjectByName('Light positions')?.removeFromParent(); copy.scale.setScalar(.3048);
    const bytes = await new GLTFExporter().parseAsync(copy, {binary: true});
    download(new Blob([bytes], {type: 'model/gltf-binary'}), `anthesis-idea-${params.seed}.glb`); status('Sculpture model downloaded.');
  };
  $('an-clear').onclick = () => { if (piece) { piece.removeFromParent(); piece = null; } wall = null; box = null; params = {...defaults(), seed: params.seed}; sync(); show('idle'); save(); say('Cleared. Choose a wall to start again.'); };

  // Restore
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (s?.wall && s.box) {
      const n = new T.Vector3(...s.wall.n);
      wall = {o: new T.Vector3(...s.wall.o), n, u: new T.Vector3().crossVectors(n.clone().negate(), new T.Vector3(0, 1, 0)).normalize(), floor: s.wall.floor, clear: s.wall.clear};
      box = s.box; params = {...defaults(), ...s.params}; kept = s.kept ?? []; setFrame(); show(s.step === 'design' ? 'design' : 'depth'); if (step === 'design') imagine();
    } else show('idle');
  } catch { show('idle'); }
  sync(); renderKept();

  window.qaAnthesis = () => ({step, box, params: structuredClone(params), wall: wall && {n: wall.n.toArray(), u: wall.u.toArray(), floor: wall.floor},
    sheet: piece?.userData.anthesis.sheet, handle: handle.parent ? handle.getWorldPosition(new T.Vector3()).toArray() : null,
    frameInverse: frame.matrixWorld.clone().invert().toArray(), camDir: camera.getWorldDirection(new T.Vector3()).toArray()});
  window.qaAnthesisPiece = () => piece;
  return {busy: () => active() && ['pick', 'draw', 'depth', 'design'].includes(step), show};
}
