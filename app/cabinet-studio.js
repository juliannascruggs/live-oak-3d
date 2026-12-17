// Cabinet studio: draw a section anywhere (floor line or along a wall), say what you
// want in plain words, and it fills the section with boxes and fronts that are real,
// buyable sizes from the researched catalog (cabinet-catalog.js). Tap any box to change
// it. "Make cabinet plan" downloads every box, front, drawer and part with links.
import {wireKitchenIdeas} from './kitchen-ideas-ui.js';
import {chooseIdeaLine, ideaOptions} from './kitchen-ideas.js';
import {specHardware, tradeFor, hardwareProduct} from './kitchen-hardware.js';
import {makeFront} from './kitchen-front.js';
import * as T from 'three';
import {zipSync, strToU8} from 'three/addons/libs/fflate.module.js';
import {loadCatalog, HEIGHTS, DEPTHS, CFGS, ACCESSORIES, COUNTER_IN, UPPER_AT_IN, rowFrame, rowsFor, boxFor, validWidths, fillWidths, frontSlots, frontsOf, frontPrice, frontsBuyable, money} from './cabinet-catalog.js';

const KEY = 'cabinet-studio-v1', PURPLE = '#8b5cf6', IN = 1 / 12;
const ROW_LABEL = {base: 'Lower', wall: 'Upper', top: 'Top', tall: 'Tall', ttop: 'Above tall'};
const WORDS = {one: 1, two: 2, three: 3, single: 1, double: 2, triple: 3};

export function parseCabinetText(raw, sec) {
  const s = ' ' + raw.toLowerCase().replace(/[’']/g, '') + ' ', out = {}, used = [];
  const hit = (re, fn) => { const m = s.match(re); if (m) { fn(m); used.push(m[0]); } return !!m; };
  hit(/\b(floor[ -]to[ -]ceiling|to the ceiling|ceiling height|full height)\b/, () => { out.height = 'ceiling'; });
  if (!out.height) hit(/\b(pantry|tall cabinets?|tall)\b/, () => { out.height = 'pantry'; });
  hit(/\b(counter height|base cabinets?|lowers? only|countertop)\b/, () => { out.height = 'counter'; });
  hit(/\b(shallow|top[- ]cabinet depth|upper depth|15 ?(in|inch|")? deep)\b/, () => { out.depth = 'top'; });
  hit(/\b(extra[- ]deep|deeper|30 ?(in|inch|")? deep)\b/, () => { out.depth = 'deep'; });
  hit(/\b(counter[- ]depth|standard depth|24 ?(in|inch|")? deep)\b/, () => { out.depth = 'counter'; });
  hit(/\b(\d|one|two|three|single|double|triple) (rows?|tiers?|levels?)\b/, m => { out.rows = Math.min(3, +m[1] || WORDS[m[1]]); });
  hit(/\b(with uppers|upper cabinets|uppers)\b/, () => { out.rows = Math.max(out.rows ?? 1, 2); });
  hit(/\b(stacked|to the ceiling uppers|stacked uppers)\b/, () => { out.rows = 3; });
  hit(/\b(no uppers|lowers only|one row)\b/, () => { out.rows = 1; });
  hit(/\b(all drawers|drawers only|only drawers)\b/, () => { out.cfg = 'd3'; });
  if (!out.cfg) hit(/\b(drawers?)\b/, () => { out.cfg = 'mix'; });
  hit(/\b(all doors|doors only|just doors)\b/, () => { out.cfg = 'doors'; });
  hit(/\b(no (trash|garbage|bin))\b/, () => { out.trash = false; });
  if (out.trash === undefined) hit(/\b(valet|trash|garbage|bins?|recycling)\b/, () => { out.trash = true; });
  hit(/\b(pull[- ]?out pantry|pantry pull[- ]?out)\b/, () => { out.pantry = true; });
  hit(/\b(sink)\b/, () => { out.sink = true; });
  hit(/\b(shaker)\b/, () => { out.style = 'shaker'; });
  hit(/\b(slab|flat|flat[- ]panel|modern|handleless|european)\b/, () => { out.style = 'slab'; });
  hit(/\b(cheap|cheapest|budget|inexpensive|low cost)\b/, () => { out.tier = 'budget'; });
  hit(/\b(premium|nicer|best|high end|luxury|thick)\b/, () => { out.tier = 'premium'; });
  hit(/\b(matte)\b/, () => { out.tier = out.tier ?? 'matte'; });
  hit(/\b(wood ?grain|wood look|oak|walnut|any colou?r|custom colou?r|navy|green|blue|black|sage|gray|grey|pink|red|painted)\b/, m => { out.custom = m[1]; });
  hit(/\b(plywood)\b/, () => { out.plywood = true; });
  hit(/(\d+(?:\.\d+)?)\s*(ft|feet|foot|')\s*(?:(\d+(?:\.\d+)?)\s*(in|inch|inches|")?)?\s*(long|wide|run)?/, m => { out.len = +m[1] * 12 + (+m[3] || 0); });
  if (out.len == null) hit(/(\d+(?:\.\d+)?)\s*(in|inch|inches|")\s*(long|wide)/, m => { out.len = +m[1]; });
  let rest = s; for (const u of used) rest = rest.replace(u, ' ');
  rest = rest.replace(/\b(i|want|would|like|make|it|this|these|the|a|an|and|with|of|to|in|on|for|please|cabinets?|section|some|me|give|use|fronts?|style|boxes?|style|ones?|my|row)\b/g, ' ').replace(/[^a-z0-9]+/g, ' ').trim();
  return {out, rest};
}

export function pickLine(cat, {style = 'shaker', tier, custom, plywood} = {}) {
  if (plywood) return 'custom-xpress';
  if (custom) return style === 'slab' ? 'custom-slab' : 'custom-shaker';
  if (style === 'slab') return tier === 'premium' || tier === 'matte' ? 'semihandmade-white-supermatte-slab' : tier === 'budget' ? 'ikea-vallstena-white' : 'ikea-veddinge-white';
  return tier === 'premium' ? 'semihandmade-white-supermatte-shaker' : tier === 'matte' ? 'ikea-axstad-matte-white' : 'ikea-enkoping-white-wood-effect';
}

export function wireCabinetStudio({$, scene, root, camera, orbit, canvas, ray, visible, status, download, queue, projectKey, onChange}) {
  const storage = projectKey && projectKey !== 'live-oak-design-v1' ? `${KEY}:${projectKey}` : KEY;
  let ideasUI, beforeIdea = null;
  let cat = null, sections = [], cur = -1, picked = null, step = 'idle', drag = null;
  const world = new T.Group(); world.name = 'Cabinet studio'; scene.add(world);
  const ghost = new T.Group(); ghost.name = 'Cabinet section guide'; scene.add(ghost);
  const active = () => document.querySelector('[data-tab=cabinets]')?.getAttribute('aria-pressed') === 'true';
  const say = t => { $('cs-step').textContent = t; status(t); };
  const sec = () => sections[cur];
  const hitRoot = e => ray(e).intersectObject(root, true).find(h => visible(h.object) && h.face);
  const wn = h => h.face.normal.clone().transformDirection(h.object.matrixWorld).normalize();
  const ready = loadCatalog().then(c => { cat = c; fillSelects(); restore(); ideasUI = wireKitchenIdeas({$,cat,target:ideaTarget,apply:applyIdea,undo:undoIdea,canUndo:()=>!!beforeIdea,pickLine:useLine}); }).catch(e => { say('Could not load the cabinet catalog.'); console.error(e); });

  function ideaIndices() { return $('ki-scope').value === 'all' || !sec() ? sections.map((_,i)=>i) : [cur]; }
  function ideaTarget() {
    const ids=ideaIndices();
    return {ready:ids.length>0,label:!ids.length?'Draw a cabinet section below to apply an idea.':ids.length===1?`Applies to section ${ids[0]+1} only.`:`Applies to ${ids.length} cabinet sections.`};
  }
  $('ki-scope').onchange=()=>ideasUI?.sync();
  function applyIdea(idea) {
    const ids=ideaIndices(), choices=ids.map(i=>chooseIdeaLine(cat,idea,sections[i]));
    if (!ids.length || choices.some(c=>!c)) return 'No matching front sizes for this selection. Try a different idea or adjust the section.';
    beforeIdea=structuredClone({sections,cur});
    const look=ideaOptions(cat,idea);
    for(const [idx,i] of ids.entries()) {
      const s=sections[i], {line,keep}=choices[idx];
      s.line=line.id; s.idea=idea.id; s.ideaName=idea.name; s.color=look.color; s.counterColor=look.counterColor;
      s.pull=line.style==='integrated_pull'?'':look.pull||'BP36557BBR';
      s.counterLabel=s.island?idea.materials.island:idea.materials.counter;
      s.counterUrl=look.stock?.url??''; s.counterSeen=look.stock?.seen??'';
      if(!keep)layout(s);
    }
    picked=null;syncForm();render();save();
    const names=[...new Set(choices.map(c=>c.line.label))].join(', ');
    return `Applied ${idea.name} · ${names}${choices.some(c=>!c.keep)?' · section re-filled with listed sizes':''}.`;
  }
  function undoIdea() {
    if(!beforeIdea)return false;
    ({sections,cur}=beforeIdea); beforeIdea=null; picked=null;syncForm();render();save();return true;
  }
  function useLine(id) {
    if(!sec())return 'Draw a cabinet section first, then choose its fronts.';
    editSec(s=>{s.line=id;delete s.color;});
    return `Section ${cur+1} uses ${cat.lines[id].label}.`;
  }
  function invalidateIdeaUndo(){beforeIdea=null;ideasUI?.sync();}

  // ---------- layout ----------
  function frameOf(s) { const u = new T.Vector3(...s.u), n = new T.Vector3(...s.n), m = new T.Matrix4().makeBasis(u, new T.Vector3(0, 1, 0), n); m.setPosition(new T.Vector3(...s.o)); return m; }
  function rowCfg(s, row, i, n, w) {
    if (row !== 'base') return 'doors';
    if (s.cfg === 'mix') return (i === 0 || i === n - 1) && w <= 24 ? 'd3' : 'd1';
    return s.cfg;
  }
  function layout(s) {
    // Fill each row with real boxes whose fronts exist in the chosen line.
    const line = cat.lines[s.line], sys = line.system === 'any' ? '27estore' : line.system;
    s.system = sys; s.rows_ = {};
    for (const row of rowsFor(s)) {
      const fr = rowFrame(sys, row, s); if (!fr) continue;
      const doorWidths = validWidths(cat, sys, row, fr, line, 'doors');
      const cfg = row==='base' ? s.cfg : 'doors';
      const ws = cfg==='mix' ? doorWidths : validWidths(cat,sys,row,fr,line,cfg);
      if (!ws.length) { s.rows_[row] = {fr, mods: [], filler: s.len, none: true}; continue; }
      let reserve = [];
      if (row === 'base' && s.trash && fr.d>=23) { const tw = [18, 15].find(w => doorWidths.includes(w) && w<=s.len); if (tw) reserve.push({w: tw, acc: 'trash'}); }
      if (row === 'base' && s.sink) { const sw = [36, 30].find(w => doorWidths.includes(w) && w + reserve.reduce((a,r)=>a+r.w,0)<=s.len); if (sw) reserve.push({w: sw, acc: 'sink'}); }
      if (row === 'tall' && s.pantry) { const pw = [18, 15].find(w => ws.includes(w)); if (pw) reserve.push({w: pw, acc: 'pantry'}); }
      const base = row !== 'base' && s.rows_.base && !s.rows_.base.none && s.rows_.base.mods.every(m => ws.includes(m.w)) && (row === 'wall' || row === 'top') ? s.rows_.base.mods.map(m => m.w) : null;
      let widths, filler;
      if (base) { widths = base; filler = s.rows_.base.filler; }
      else { const f = fillWidths(ws, s.len - reserve.reduce((a, r) => a + r.w, 0)); widths = f.widths; filler = f.filler; }
      const mods = widths.map(w => ({w, acc: 'none'}));
      if (!base) { // trash next to the sink when both, else at the start
        for (const r of reserve) { if (r.acc === 'sink') mods.splice(Math.floor(mods.length / 2), 0, r); else mods.unshift(r); }
        const si = mods.findIndex(m => m.acc === 'sink'), ti = mods.findIndex(m => m.acc === 'trash');
        if (si > -1 && ti > -1) { const [t] = mods.splice(ti, 1); mods.splice(mods.findIndex(m => m.acc === 'sink') + 1, 0, t); }
      }
      mods.forEach((m, i) => { m.cfg = m.acc !== 'none' ? ACCESSORIES[m.acc].cfg : rowCfg(s, row, i, mods.length, m.w); if (!frontsBuyable(line, row === 'top' || row === 'ttop' ? 'wall' : row, m.w, fr.h, m.cfg)) m.cfg = 'doors'; });
      s.rows_[row] = {fr, mods, filler: Math.max(0, filler)};
    }
  }
  const rowOf = (s, row) => s.rows_?.[row];
  const fillerOf = (s, row) => { const r = rowOf(s, row); return r ? Math.round((s.len - r.mods.reduce((a, m) => a + m.w, 0)) * 8) / 8 : 0; };

  // ---------- 3D ----------
  const lineColors = {'natural oak':'#9e7854','brown':'#78543c','deep green':'#4f5942','gray-green':'#767d69','dark gray-brown':'#635853'};
  function mats(s) {
    const line = cat.lines[s.line], col = s.color || lineColors[line.color] || (/walnut/i.test(line.label)?'#6c442e':line.trend?'#a88868':line.quote?'#7d8b78':'#f4f3ef');
    const pull=hardwareProduct(s.pull), finish=pull?.attributes?.finish ?? '';
    const pullColor=/brass/i.test(finish)?'#ad8a55':/black|bronze/i.test(finish)?'#483d36':'#b8b6ae';
    const metal = /stainless/i.test(line.label), brushed = /stainless|steel|mirror/i.test(s.counterLabel??'');
    return {front:new T.MeshStandardMaterial({color:metal?'#b0b3b4':col,roughness:/gloss/.test(line.label)?.24:metal?.36:.68,metalness:metal?.75:0}), box:new T.MeshStandardMaterial({color:'#e9e7e1',roughness:.8}), dark:new T.MeshStandardMaterial({color:'#2b2b2b',roughness:.5}),
      metal:new T.MeshStandardMaterial({color:pullColor,roughness:.35,metalness:.85}), counter:new T.MeshStandardMaterial({color:s.counterColor||'#e4e0d8',roughness:brushed?.3:.45,metalness:brushed?.6:0}), gap:new T.MeshBasicMaterial({color:PURPLE,transparent:true,opacity:.12,depthWrite:false})};
  }
  const bx = (g, w, h, d, x, y, z, m, name) => { const o = new T.Mesh(new T.BoxGeometry(w, h, d), m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; if (name) o.name = name; g.add(o); return o; };
  function front(g,f,x0,y0,z,M,line,pull,horiz) {
    const product=frontPrice(line,f), gFront=makeFront(T,f,product,line.style,M), cx=x0+f.w*IN/2, cy=y0+f.h*IN/2;
    gFront.position.set(cx,cy,z);g.add(gFront);
    if(!pull || line.style==='integrated_pull')return;
    const attrs=hardwareProduct(pull)?.attributes;
    const lng=Math.min(horiz?f.w*.82:f.h*.82,attrs?.overallLengthIn ?? (attrs?.holeCentersMm?.[0] ? attrs.holeCentersMm[0]/25.4+.75 : (attrs?.holeCentersIn?.[0]??1)+.75))*IN;
    const pz=z+((product?.thicknessIn??.75)+(attrs?.projectionIn??.95)/2)*IN;
    if(horiz)bx(g,lng,.45*IN,.45*IN,cx,cy+Math.max(0,f.h/2-2)*IN,pz,M.metal,'Pull');
    else bx(g,.45*IN,lng,.45*IN,cx+(f.side==='r'?-1:1)*(f.w/2-1.6)*IN,cy,pz,M.metal,'Pull');
  }
  function dispose(group) {
    const materials=new Set();
    group.traverse(o=>{o.geometry?.dispose();if(o.material)materials.add(o.material);});
    for(const m of materials)m.dispose();
    group.clear();
  }
  function render() {
    dispose(world);
    for (const [si, s] of sections.entries()) {
      if (!s.rows_) continue;
      const g = new T.Group(); g.name = `Cabinet section ${si + 1}`; g.matrixAutoUpdate = false; g.matrix.copy(frameOf(s)); world.add(g);
      const M = mats(s), line = cat.lines[s.line], off = s.depth === 'deep' ? 6 * IN : 0;
      for (const [row, R] of Object.entries(s.rows_)) {
        if (R.none) continue;
        const fr = R.fr, y0 = row === 'base' || row === 'tall' ? fr.legs * IN : row === 'wall' ? UPPER_AT_IN * IN : row === 'top' ? (UPPER_AT_IN + rowFrame(s.system, 'wall', s).h) * IN : (rowFrame(s.system, 'tall', s).h + rowFrame(s.system, 'tall', s).legs) * IN;
        let x = (fillerOf(s, row) / 2) * IN; const D = fr.d * IN, zb = (row === 'base' || row === 'tall' || row === 'ttop') ? off : 0;
        if (fr.legs) bx(g, s.len * IN, fr.legs * IN - .02, D - 3 * IN, s.len * IN / 2, fr.legs * IN / 2, zb + (D - 3 * IN) / 2, M.dark, 'Toe kick');
        for (const [mi, m] of R.mods.entries()) {
          const mg = new T.Group(); mg.name = `${ROW_LABEL[row]} box ${mi + 1} · ${m.w} in`; mg.userData.cab = {si, row, mi}; g.add(mg);
          if (m.cfg === 'gap') { bx(mg, m.w * IN - .01, fr.h * IN, D, x + m.w * IN / 2, y0 + fr.h * IN / 2, zb + D / 2, M.gap); x += m.w * IN; continue; }
          bx(mg, m.w * IN - .01, fr.h * IN, D, x + m.w * IN / 2, y0 + fr.h * IN / 2, zb + D / 2, M.box);
          let y = y0 + fr.h * IN;
          for (const slot of frontSlots(row === 'top' || row === 'ttop' ? 'wall' : row, m.w, fr.h, m.cfg)) {
            y -= slot.h * IN; let fx = x;
            slot.items.forEach((f, k) => { front(mg, {...f, side: slot.items.length > 1 && k === 1 ? 'r' : 'l'}, fx, y, zb + D, M, line, s.pull, f.kind === 'drawer_front' || m.acc === 'trash'); fx += f.w * IN; });
          }
          x += m.w * IN;
        }
        if (row === 'base' && R.mods.length) bx(g, s.len * IN, COUNTER_IN * IN, D + 1.75 * IN, s.len * IN / 2, (fr.legs + fr.h + COUNTER_IN / 2) * IN, zb + (D + 1.75 * IN) / 2, M.counter, s.island?'Island top':'Countertop');
        const fl = fillerOf(s, row);
        if (fl > 0) for (const fx of [fl / 4, s.len - fl / 4]) bx(g, fl / 2 * IN, fr.h * IN, .75 * IN, fx * IN, y0 + fr.h * IN / 2, zb + D + .375 * IN, M.front, 'Filler strip');
      }
    }
    drawPick(); drawGhost();
  }
  function drawPick() {
    const previous=world.getObjectByName('Cabinet pick'); if(previous){dispose(previous);previous.removeFromParent();}
    if (!picked) return; const s = sections[picked.si]; const g = world.children[picked.si]; if (!s || !g) return;
    const mg = g.children.find(c => c.userData.cab && c.userData.cab.row === picked.row && c.userData.cab.mi === picked.mi); if (!mg) return;
    g.updateMatrixWorld(true); const b = new T.Box3().setFromObject(mg); const h = new T.Box3Helper(b.expandByScalar(.03), PURPLE); h.name = 'Cabinet pick'; h.material.depthTest = false; h.renderOrder = 30; world.add(h);
  }
  function drawGhost() {
    dispose(ghost); const s = drag?.s ?? (step !== 'idle' ? sec() : null); if (!s || !active()) return;
    const g = new T.Group(); g.matrixAutoUpdate = false; g.matrix.copy(frameOf(s)); ghost.add(g);
    const H = (s.height === 'counter' ? (s.rows >= 2 ? s.ceil - 6 : 36) : s.height === 'pantry' ? 84.5 : s.ceil) * IN, D = (s.depth === 'top' ? 15 : s.depth === 'deep' ? 30 : 24) * IN;
    const geo = new T.BoxGeometry(s.len * IN, H, D).translate(s.len * IN / 2, H / 2, D / 2);
    const edges=new T.EdgesGeometry(geo); geo.dispose();
    const e = new T.LineSegments(edges, new T.LineBasicMaterial({color: PURPLE, depthTest: false, transparent: true, opacity: .9})); e.renderOrder = 25; g.add(e);
  }
  function frameView(s) {
    const m = frameOf(s), c = new T.Vector3(s.len * IN / 2, 4, 1).applyMatrix4(m), n = new T.Vector3(...s.n), u = new T.Vector3(...s.u);
    const dist = Math.max(8, s.len * IN * 1.05 + 4); orbit.target.copy(c); camera.position.copy(c.clone().add(n.multiplyScalar(dist * .9)).add(u.multiplyScalar(dist * .15)).add(new T.Vector3(0, dist * .25, 0))); camera.updateMatrixWorld(); orbit.update();
  }

  // ---------- pricing / plan ----------
  function bom(s) {
    const line = cat.lines[s.line], rows = [], warn = [];
    let doors = 0, drawers = 0;
    for (const [row, R] of Object.entries(s.rows_ ?? {})) {
      if (R.none) { warn.push(`${ROW_LABEL[row]} row: no buyable boxes for these settings in ${line.label}.`); continue; }
      for (const [mi, m] of R.mods.entries()) {
        const tag = `${ROW_LABEL[row]} ${mi + 1}`;
        if (m.cfg === 'gap') { rows.push({group: 'Open space', tag, item: `${m.w} in opening for an appliance`, qty: 1, each: null, url: ''}); continue; }
        const b = boxFor(cat, s.system, row, m.w, R.fr);
        rows.push({group: 'Boxes', tag, item: b ? b.desc : `${m.w} × ${R.fr.d} × ${R.fr.h} in box`, sku: b?.sku ?? '', qty: 1, each: b?.usd ?? null, url: b?.url ?? '', seen:b?.seen, supplier:s.system==='ikea'?'IKEA':'27estore', size: `${m.w} W × ${R.fr.d} D × ${R.fr.h} H`});
        if (!b) warn.push(`${tag}: no listed box at ${m.w} in.`);
        for (const slot of frontSlots(row === 'top' || row === 'ttop' ? 'wall' : row, m.w, R.fr.h, m.cfg)) for (const f of slot.items) {
          const p = frontPrice(line, f);
          if (f.kind === 'door') doors++; else drawers++;
          rows.push({group: 'Fronts', tag, item: p ? p.desc : `${line.label} ${f.kind === 'door' ? 'door' : 'drawer front'} ${f.w} × ${f.h} in${line.quote ? ' (made to size, quote)' : ''}`, sku: p?.sku ?? '', qty: 1, each: p?.usd ?? null, url: p?.url ?? line.url ?? '', supplier:line.maker, seen:p?.seen, size: `${f.w} × ${f.h}`});
        }
      }
      const fl = fillerOf(s, row); if (fl > 0) rows.push({group: 'Fillers', tag: ROW_LABEL[row], item: `Filler strips, ${fl} in total (cut from a matching cover panel)`, qty: 1, each: null, url: ''});
      if (fl < 0) warn.push(`${ROW_LABEL[row]} row is ${-fl} in longer than the section.`);
    }
    const hardware=specHardware(s,line);rows.push(...hardware.rows);warn.push(...hardware.warnings);
    const base=s.rows_?.base;
    if(s.counterLabel && base?.mods.length) rows.push({group:s.island?'Island':'Counter',tag:'Worktop',item:s.counterLabel,qty:1,each:null,url:s.counterUrl,seen:s.counterSeen,size:`${s.len} W × ${base.fr.d+1.75} D × ${COUNTER_IN} thick`,note:'Finish preview only. Quote fabrication and installed dimensions; linked stock is a starting point, not a ready-to-order top.'});
    if (s.rows_?.base || s.rows_?.tall) rows.push({group: 'Hardware', tag: 'all', item: s.system === 'ikea' ? 'Legs and toe kick for SEKTION (count from IKEA planner)' : 'Leveling legs and toe kick', qty: 1, each: null, url: s.system === 'ikea' ? 'https://www.ikea.com/us/en/cat/legs-plinths-39191/' : ''});
    if (s.depth === 'deep') rows.push({group: 'Hardware', tag: 'base', item: '6 in wall spacer rail behind boxes (2×4 ripped, site-built) for the extra-deep top', qty: 1, each: null, url: ''});
    const priced = rows.filter(r => r.each != null), total = priced.reduce((a, r) => a + r.each * r.qty, 0);
    return {rows, warn, total, unpriced: rows.length - priced.length, doors, drawers};
  }
  function summary() {
    const s = sec(); if (!s?.rows_) { $('cs-total').textContent = ''; return; }
    const b = bom(s), boxes = b.rows.filter(r => r.group === 'Boxes').length, line = cat.lines[s.line];
    $('cs-total').innerHTML = `<b>${boxes} boxes</b>, ${b.doors} doors, ${b.drawers} drawer fronts · about <b>${money(b.total)}</b> in listed parts${b.unpriced ? ` + ${b.unpriced} items to price` : ''}${line.quote ? ' · fronts are made to size, priced by quote' : ''}${b.warn.length ? `<br><span class="cs-warn">${b.warn.join('<br>')}</span>` : ''}`;
  }
  const dollars = n => n.toLocaleString('en-US',{style:'currency',currency:'USD'});
  function plan() {
    const all = sections.filter(s => s.rows_).map((s, i) => ({s, i, b: bom(s)})); if (!all.length) { say('Draw a section first.'); return; }
    const esc = t => String(t ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
    const csv = [['Section','Seller','Group','Where','Item','Size','SKU','Order qty','Order unit','Each USD','Line USD','Product link','Seen','Notes','Trade program','Trade application']];
    let html = `<!doctype html><meta charset="utf-8"><title>Cabinet plan</title><style>body{font:14px/1.45 system-ui;max-width:980px;margin:28px auto;padding:0 18px;color:#24342d}h1{font-weight:500}h2{margin-top:30px;border-bottom:1px solid #ccd;padding-bottom:4px}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border-bottom:1px solid #e3e3e3;padding:5px 6px;text-align:left;vertical-align:top}.n{text-align:right;white-space:nowrap}.w{color:#a33}.row{font-family:ui-monospace,monospace;font-size:12px;background:#f6f4ff;padding:6px 8px;border-radius:6px}</style><h1>Cabinet plan</h1><p>Dated catalog prices, not live quotes. Confirm clear openings, door boring, freight and availability before ordering. Trade savings are not deducted.</p>`;
    let grand = 0;
    for (const {s, i, b} of all) {
      const line = cat.lines[s.line]; grand += b.total;
      html += `<h2>Section ${i + 1}: ${(s.len / 12).toFixed(1)} ft · ${esc(HEIGHTS[s.height])} · ${esc(DEPTHS[s.depth])}${s.island?' · Island':''}</h2>${s.ideaName?`<p>Kitchen idea: ${esc(s.ideaName)}</p>`:''}<p>Fronts: <b>${esc(line.maker)} ${esc(line.label)}</b> (${esc(line.style)})${line.quote ? ` — made to size, lead time ${esc(line.lead)}` : ''}. Boxes: ${s.system === 'ikea' ? 'IKEA SEKTION' : '27estore'}.</p>`;
      for (const [row, R] of Object.entries(s.rows_)) if (!R.none) html += `<p class="row">${ROW_LABEL[row]} (${R.fr.h} in tall boxes, ${R.fr.d} in deep): ${R.mods.map((m, k) => `[${k + 1}: ${m.w}" ${CFGS[m.cfg]}${m.acc !== 'none' ? ', ' + ACCESSORIES[m.acc].label : ''}]`).join(' ')}${fillerOf(s, row) ? ` + ${fillerOf(s, row)}" filler` : ''}</p>`;
      if (b.warn.length) html += `<p class="w">${b.warn.map(esc).join('<br>')}</p>`;
      const sellers = new Map();
      for(const r of b.rows) {const key=r.supplier || 'Confirm supplier'; if(!sellers.has(key))sellers.set(key,[]); sellers.get(key).push(r);}
      for(const [seller,items] of sellers) {
        const trade=tradeFor(seller);
        html+=`<h3>${esc(seller)}</h3>${trade?`<p><a href="${esc(trade.application_url)}">Trade program: ${esc(trade.program)} — apply or view terms</a><br>${esc(trade.discount)} ${esc(trade.eligibility)}</p>`:''}<table><tr><th>Group</th><th>Where</th><th>Item</th><th>Size</th><th>Order qty</th><th>Each</th><th>Line</th></tr>`;
        for (const r of items) {
          const tot=r.each!=null&&r.qty!=null ? r.each*r.qty : null;
          html+=`<tr><td>${esc(r.group)}</td><td>${esc(r.tag)}</td><td>${r.url?`<a href="${esc(r.url)}">${esc(r.item)}</a>`:esc(r.item)}<br><small>${esc([r.sku,r.seen&&`Seen ${r.seen}`,r.note].filter(Boolean).join(' · '))}</small></td><td>${esc(r.size)}</td><td>${esc(r.qty??'Confirm')}${r.unit?' '+esc(r.unit):''}</td><td>${r.each!=null?dollars(r.each):'To price'}</td><td>${tot!=null?dollars(tot):'—'}</td></tr>`;
          csv.push([i+1,seller,r.group,r.tag,r.item,r.size??'',r.sku??'',r.qty??'',r.unit??'',r.each??'',tot?.toFixed(2)??'',r.url??'',r.seen??'',r.note??'',trade?.program??'',trade?.application_url??'']);
        }
        html+='</table>';
      }
      html+=`<p><b>Listed parts: ${dollars(b.total)}</b>${b.unpriced?` + ${b.unpriced} items to confirm or price`:''}. Fabrication, delivery, tax and installation excluded.</p>`;
    }
    html += `<h2>Total listed parts: ${dollars(grand)}</h2>`;
    const files = {'cabinet-plan.html': strToU8(html), 'cabinet-shopping-list.csv': strToU8(csv.map(r => r.map(v => /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v).join(',')).join('\n')), 'cabinet-plan.json': strToU8(JSON.stringify(all.map(({s:{rows_,...s},b})=>({...s,rows:rows_,shoppingList:b.rows,warnings:b.warn})),null,1))};
    download(new Blob([zipSync(files)], {type: 'application/zip'}), 'cabinet-plan.zip');
    $('cs-made').hidden = false; $('cs-made').innerHTML = `<b>Plan made:</b> ${all.length} section${all.length > 1 ? 's' : ''}, about ${money(grand)} in listed parts. Downloaded as a plan page and shopping list.`;
    lastPlan = {sections: all.length, total: grand, rows: all.reduce((a, x) => a + x.b.rows.length, 0)}; say('Cabinet plan downloaded.');
  }
  let lastPlan = null;

  // ---------- UI ----------
  function fillSelects() {
    const opt = (el, obj) => $(el).replaceChildren(...Object.entries(obj).map(([k, v]) => new Option(v, k)));
    opt('cs-height', HEIGHTS); opt('cs-depth', DEPTHS); opt('cs-cfg', Object.fromEntries(Object.entries(CFGS).filter(([k]) => k !== 'gap').concat([['mix', 'Mix: drawer stacks at the ends']]))); opt('cs-rows', {1: '1 row', 2: '2 rows', 3: '3 rows'});
    const sel=$('cs-line');sel.replaceChildren();
    for(const [label,lines] of [['Trend fronts',Object.values(cat.lines).filter(l=>l.trend)],['Classic & made-to-size',Object.values(cat.lines).filter(l=>!l.trend)]]) {
      const group=document.createElement('optgroup');group.label=label;
      for(const l of lines)group.append(new Option(`${l.maker}: ${l.label}`,l.id));sel.append(group);
    }
    $('cs-pull').replaceChildren(...cat.hardware.filter(h => h.kind === 'pull' || h.kind === 'knob').filter(h => !/U1$/.test(h.sku)).map(h => new Option(`${h.name} — ${money(h.priceUsd)}`, h.sku)));
    $('cs-mod-acc').replaceChildren(...Object.entries(ACCESSORIES).map(([k, v]) => new Option(v.label, k)));
    $('cs-mod-cfg').replaceChildren(...Object.entries(CFGS).map(([k, v]) => new Option(v, k)));
  }
  function syncForm() {
    const s = sec(); $('cs-form').hidden = !s; ideasUI?.sync(); $('cs-list').replaceChildren(...sections.map((x, i) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = `Section ${i + 1} · ${(x.len / 12).toFixed(1)} ft`; b.setAttribute('aria-pressed', String(i === cur)); b.onclick = () => { cur = i; picked = null; syncForm(); render(); frameView(x); }; return b; }));
    if (!s) { $('cs-mod').hidden = true; return; }
    $('cs-height').value = s.height; $('cs-depth').value = s.depth; $('cs-rows').value = String(s.rows); $('cs-cfg').value = s.cfg; $('cs-line').value = s.line; $('cs-pull').value = s.pull; $('cs-trash').checked = !!s.trash; $('cs-len').value = Math.round(s.len * 8) / 8;
    $('ki-section-kind').value=s.island?'island':'run';
    $('cs-rows').disabled = s.height !== 'counter';
    const line = cat.lines[s.line]; $('cs-line-note').innerHTML = line.quote ? `Made to any size and colour by ${line.maker}. Priced by quote; lead time ${line.lead}. <a href="${line.url}" target="_blank" rel="noopener">Their site</a>` : `${line.maker} · ${line.materials.join(', ')} · ${line.color}. Real stock sizes only.`;
    $('cs-line-note').append(document.createTextNode(' Shape built from catalog size; fit preview where exact part dimensions aren’t published.'));
    syncMod(); summary();
  }
  function syncMod() {
    const s = sec(), p = picked && picked.si === cur ? picked : null; $('cs-mod').hidden = !p; if (!p) return;
    const R = s.rows_[p.row], m = R.mods[p.mi], line = cat.lines[s.line], fr = R.fr;
    $('cs-mod-title').textContent = `${ROW_LABEL[p.row]} box ${p.mi + 1}`;
    const ws = validWidths(cat, s.system, p.row, fr, line, m.cfg === 'gap' ? 'doors' : m.cfg);
    $('cs-mod-w').replaceChildren(...[...new Set([...ws, m.w])].sort((a, b) => a - b).map(w => new Option(`${w} in`, w))); $('cs-mod-w').value = m.w;
    $('cs-mod-cfg').value = m.cfg; $('cs-mod-acc').value = m.acc;
    for (const o of $('cs-mod-cfg').options) o.disabled = o.value !== 'gap' && !frontsBuyable(line, p.row === 'top' || p.row === 'ttop' ? 'wall' : p.row, m.w, fr.h, o.value) || (p.row !== 'base' && /^d/.test(o.value));
    for (const o of $('cs-mod-acc').options) o.disabled = o.value !== 'none' && (ACCESSORIES[o.value].row !== p.row || !ACCESSORIES[o.value].widths[m.w]);
    const fl = fillerOf(s, p.row); $('cs-mod-fit').textContent = fl < 0 ? `This row is now ${-fl} in too long for the section.` : fl >= 3 ? `${fl} in left over in this row: add a box or widen one.` : fl > 0 ? `${fl} in of filler strips.` : 'Row fits exactly.';
  }
  function editSec(fn, relayout = true) { const s = sec(); if (!s) return; invalidateIdeaUndo(); fn(s); if (relayout) layout(s); picked = null; syncForm(); render(); save(); }
  function editMod(fn) { const s = sec(); if (!s || !picked) return; invalidateIdeaUndo(); const m = s.rows_[picked.row].mods[picked.mi]; fn(m, s.rows_[picked.row]); syncForm(); render(); save(); }

  $('cs-draw').onclick = () => { step = 'draw'; picked = null; $('cs-draw').setAttribute('aria-pressed', 'true'); orbit.enabled = false; say('Drag along the floor or a wall where the cabinets go. The drag sets the length.'); };
  for (const [id, key, num] of [['cs-height', 'height'], ['cs-depth', 'depth'], ['cs-rows', 'rows', 1], ['cs-cfg', 'cfg'], ['cs-line', 'line'], ['cs-pull', 'pull']]) $(id).onchange = e => editSec(s => { s[key] = num ? +e.target.value : e.target.value; if(key==='line')delete s.color; }, key !== 'pull');
  $('ki-section-kind').onchange=e=>editSec(s=>{s.island=e.target.value==='island';if(s.island){s.height='counter';s.rows=1;}},true);
  $('cs-trash').onchange = e => editSec(s => { s.trash = e.target.checked; });
  $('cs-len').onchange = e => editSec(s => { s.len = Math.max(9, Math.min(600, +e.target.value || s.len)); });
  $('cs-regen').onclick = () => editSec(() => {});
  $('cs-delete').onclick = () => { if (!sec()) return; invalidateIdeaUndo(); sections.splice(cur, 1); cur = sections.length - 1; picked = null; syncForm(); render(); save(); say('Section removed.'); };
  $('cs-mod-w').onchange = e => editMod(m => { m.w = +e.target.value; });
  $('cs-mod-cfg').onchange = e => editMod(m => { m.cfg = e.target.value; });
  $('cs-mod-acc').onchange = e => editMod(m => { m.acc = e.target.value; if (m.acc !== 'none') m.cfg = ACCESSORIES[m.acc].cfg; });
  $('cs-mod-del').onclick = () => editMod((m, R) => { R.mods.splice(picked.mi, 1); picked = null; });
  $('cs-mod-left').onclick = () => editMod((m, R) => { if (picked.mi > 0) { R.mods.splice(picked.mi, 1); R.mods.splice(--picked.mi, 0, m); } });
  $('cs-mod-right').onclick = () => editMod((m, R) => { if (picked.mi < R.mods.length - 1) { R.mods.splice(picked.mi, 1); R.mods.splice(++picked.mi, 0, m); } });
  $('cs-mod-add').onclick = () => editMod((m, R) => { R.mods.splice(picked.mi + 1, 0, {...m, acc: 'none'}); });
  $('cs-plan').onclick = plan;
  $('cs-ask').onsubmit = e => {
    e.preventDefault(); const text = $('cs-text').value.trim(); if (!text) return;
    const {out, rest} = parseCabinetText(text);
    if (!sec()) { if (out.len) { say('Draw where this section goes first, then I\u2019ll fill it.'); } else say('Draw a section first, then tell me what you want in it.'); pending = out; return; }
    applyWords(out, text);
    if (rest.length > 2) { queue?.(`Cabinet studio: ${text}`, 'Cabinet request needs Ace'); say(`Done what I could. I\u2019ve passed "${rest}" to Ace to work out.`); }
    $('cs-text').value = '';
  };
  let pending = null;
  function applyWords(out, text) {
    editSec(s => {
      for (const k of ['height', 'depth', 'rows', 'cfg', 'trash', 'pantry', 'sink', 'len']) if (out[k] !== undefined) s[k] = out[k];
      if (out.height && out.height !== 'counter' && out.rows === undefined) s.rows = 1;
      const cur = cat.lines[s.line]; if (out.style || out.tier || out.custom || out.plywood) s.line = pickLine(cat, {style: out.style ?? cur.style, tier: out.tier, custom: out.custom, plywood: out.plywood});
      if (out.custom) s.color = {navy: '#2c3a55', green: '#5d6f55', sage: '#9caf88', blue: '#4f6d8c', black: '#272727', gray: '#8a8d8a', grey: '#8a8d8a', pink: '#d9a7a0', red: '#8f3b33', oak: '#b8895a', walnut: '#674736'}[out.custom] ?? s.color;
      s.said = text;
    });
    say(`Updated: ${describe(sec())}.`);
  }
  const describe = s => `${(s.len / 12).toFixed(1)} ft, ${HEIGHTS[s.height].toLowerCase()}, ${DEPTHS[s.depth].toLowerCase()}, ${s.height === 'counter' ? s.rows + ' row' + (s.rows > 1 ? 's' : '') : 'tall'}, ${cat.lines[s.line].maker} ${cat.lines[s.line].label}`;

  // ---------- pointer: draw a section, tap a box ----------
  function floorBelow(p) { const h = new T.Raycaster(p.clone().add(new T.Vector3(0, .3, 0)), new T.Vector3(0, -1, 0), 0, 30).intersectObject(root, true).find(h => visible(h.object) && h.face && wn(h).y > .7); return h ? h.point.y : p.y; }
  function ceilingAbove(p) { // first downward-facing surface at least 7 ft up (skips counters, shelves, uppers)
    const h = new T.Raycaster(p.clone().add(new T.Vector3(0, 7, 0)), new T.Vector3(0, 1, 0), 0, 30).intersectObject(root, true).find(h => visible(h.object) && h.face && wn(h).y < -.7); return h ? Math.min(240, Math.round((h.point.y - p.y) * 12)) : 108; }
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0 || !active()) return;
    if (step === 'draw') {
      const h = hitRoot(e); if (!h) { say('Start on the floor or a wall in the model.'); return; }
      const n = wn(h); if (n.dot(ray(e).ray.direction) > 0) n.negate(); const floor = n.y > .7;
      const wallN = floor ? null : n.clone().setY(0).normalize();
      const y = floor ? h.point.y : floorBelow(h.point), a = h.point.clone().setY(y);
      drag = {id: e.pointerId, floor, a, wallN, plane: floor ? new T.Plane(new T.Vector3(0, 1, 0), -y) : new T.Plane().setFromNormalAndCoplanarPoint(wallN, h.point)};
      canvas.setPointerCapture(e.pointerId); e.stopImmediatePropagation(); e.preventDefault(); return;
    }
    // Tap a box to edit it.
    const hits = ray(e).intersectObject(world, true); const h = hits.find(x => { for (let o = x.object; o; o = o.parent) if (o.userData.cab) return true; return false; });
    if (h) { let o = h.object; while (!o.userData.cab) o = o.parent; drag = {id: e.pointerId, tap: o.userData.cab, x: e.clientX, y: e.clientY}; }
  }, true);
  canvas.addEventListener('pointermove', e => {
    if (!drag || drag.id !== e.pointerId || !drag.plane) return;
    const p = new T.Vector3(); if (!ray(e).ray.intersectPlane(drag.plane, p)) return;
    let d = p.clone().sub(drag.a).setY(0); if (d.length() < .2) return;
    const u = d.clone().normalize(), camN = camera.position.clone().sub(drag.a).setY(0);
    let n = drag.wallN ?? new T.Vector3(-u.z, 0, u.x); if (!drag.wallN && n.dot(camN) < 0) n.negate();
    if (drag.wallN) { // keep the run horizontal along the wall
      const along = new T.Vector3().crossVectors(new T.Vector3(0, 1, 0), drag.wallN).normalize(); const t = d.dot(along); d = along.multiplyScalar(t); }
    let o = drag.a.clone(), dir = d.clone().normalize(), len = d.length();
    // frame: x along the run with the back on the drag line and boxes facing n
    let U = dir; if (new T.Vector3().crossVectors(U, new T.Vector3(0, 1, 0)).dot(n) > 0) { o = o.add(d); U = dir.clone().negate(); }
    drag.s = {o: o.toArray(), u: U.toArray(), n: n.toArray(), len: Math.round(len * 12 * 8) / 8, height: 'counter', depth: 'counter', rows: 2, cfg: 'mix', trash: true, line: 'ikea-enkoping-white-wood-effect', pull: 'BP36557BBR', ceil: 108};
    drawGhost(); $('cs-step').textContent = `${Math.floor(drag.s.len / 12)} ft ${Math.round(drag.s.len % 12)} in`; e.stopImmediatePropagation();
  }, true);
  canvas.addEventListener('pointerup', e => {
    const d = drag; drag = null; if (!d || d.id !== e.pointerId) return;
    if (d.tap) { if (Math.hypot(e.clientX - d.x, e.clientY - d.y) < 7) { cur = d.tap.si; picked = d.tap; syncForm(); drawPick(); say(`${ROW_LABEL[picked.row]} box ${picked.mi + 1} selected.`); e.stopImmediatePropagation(); } return; }
    step = 'idle'; orbit.enabled = true; $('cs-draw').setAttribute('aria-pressed', 'false');
    if (!d.s || d.s.len < 9) { drawGhost(); say('Drag a longer line (at least 9 in).'); return; }
    const s = d.s, mid = new T.Vector3(...s.o).add(new T.Vector3(...s.u).multiplyScalar(s.len * IN / 2)).add(new T.Vector3(...s.n).multiplyScalar(1));
    s.ceil = ceilingAbove(mid); if (pending) { for (const k of ['height', 'depth', 'rows', 'cfg', 'trash', 'pantry', 'sink']) if (pending[k] !== undefined) s[k] = pending[k]; if (pending.style || pending.tier || pending.custom) s.line = pickLine(cat, {style: pending.style, tier: pending.tier, custom: pending.custom, plywood: pending.plywood}); pending = null; }
    invalidateIdeaUndo(); sections.push(s); cur = sections.length - 1; layout(s); picked = null; syncForm(); render(); frameView(s); save();
    say(`Filled ${(s.len / 12).toFixed(1)} ft with real boxes. Tap any box to change it, or tell me what you want.`); e.stopImmediatePropagation();
  }, true);
  addEventListener('keydown', e => { if (!active() || ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return; if (e.key === 'Escape') { picked = null; syncForm(); drawPick(); if (step === 'draw') { step = 'idle'; orbit.enabled = true; $('cs-draw').setAttribute('aria-pressed', 'false'); drawGhost(); } } if ((e.key === 'Delete' || e.key === 'Backspace') && picked) { e.preventDefault(); $('cs-mod-del').click(); } });

  // ---------- persistence ----------
  function save() { try { localStorage.setItem(storage, JSON.stringify({cur, sections: sections.map(({rows_, ...s}) => ({...s, mods: Object.fromEntries(Object.entries(rows_ ?? {}).map(([k, r]) => [k, r.mods]))}))})); } catch { /* storage off */ } onChange?.(); }
  function restore() {
    try { const d = JSON.parse(localStorage.getItem(storage) || 'null'); if (d?.sections) { sections = d.sections.filter(s => cat.lines[s.line]).map(({mods, ...s}) => { layout(s); for (const [k, m] of Object.entries(mods ?? {})) if (s.rows_[k] && !s.rows_[k].none) s.rows_[k].mods = m; return s; }); cur = Math.min(d.cur ?? 0, sections.length - 1); } } catch { sections = []; }
    syncForm(); render(); onChange?.();
  }

  return {
    busy: () => active(),
    tabShown: () => { ghost.visible = active(); drawGhost(); if (!active() && step === 'draw') { step = 'idle'; orbit.enabled = true; } },
    ready,
    estimate: () => sections.flatMap((s,i)=>bom(s).rows.filter(r=>r.group!=='Open space').map((r,j)=>({id:`cabinet-studio:${i}:${r.group}:${r.sku||r.tag}:${j}`,category:'Cabinets',item:`Section ${i+1} · ${r.item}`,qty:r.qty??1,unit:r.unit??'ea',price:r.each,url:r.url,source:r.url,date:r.seen,benchmark:r.group==='Boxes'?'cabinet':undefined}))),
    qa: () => ({step, cur, picked, lastPlan, sections: sections.map(s => ({len: s.len, height: s.height, depth: s.depth, rows: s.rows, idea:s.idea, color:s.color, counterColor:s.counterColor, meshColors:world.children[sections.indexOf(s)]?.children.flatMap(g=>g.name==='Countertop'||g.name==='Island top'?[g.material.color.getHexString()]:g.children.filter(x=>x.name==='Parametric front').slice(0,1).map(x=>x.children[0].material.color.getHexString())), line: s.line, system: s.system, ceil: s.ceil, cfg: s.cfg,
      rowsOut: Object.fromEntries(Object.entries(s.rows_ ?? {}).map(([k, r]) => [k, {h: r.fr.h, d: r.fr.d, widths: r.mods.map(m => m.w), cfgs: r.mods.map(m => m.cfg), accs: r.mods.map(m => m.acc), filler: fillerOf(s, k), none: !!r.none}])), bom: (() => { const b = bom(s); return {total: b.total, unpriced: b.unpriced, warn: b.warn, n: b.rows.length, boxes: b.rows.filter(r => r.group === 'Boxes').map(r => [r.sku, r.each]), fronts: b.rows.filter(r => r.group === 'Fronts').map(r => [r.size, r.each])}; })()}))}),
    boxCenter: (si, row, mi) => { const g = world.children[si]; const mg = g?.children.find(c => c.userData.cab?.row === row && c.userData.cab?.mi === mi); if (!mg) return null; g.updateMatrixWorld(true); return new T.Box3().setFromObject(mg).getCenter(new T.Vector3()).toArray(); },
  };
}
