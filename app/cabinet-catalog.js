import trendData from './data/kitchen-fronts.data.js';

// Cabinet catalog: turns the researched supplier data (data/cabinet-catalog.json,
// data/cabinet-hardware.json) into buyable building blocks. Rule: the planner may only
// use a box or front size that exists as a real row here; anything else is flagged
// "custom / quote" and never silently priced.

// Height and depth presets (her words): counter, pantry, floor-to-ceiling;
// counter depth, top cabinet depth, extra deep.
export const HEIGHTS = {counter: 'Counter height', pantry: 'Pantry height', ceiling: 'Floor to ceiling'};
export const DEPTHS = {counter: 'Counter depth (24 in)', top: 'Top-cabinet depth (15 in)', deep: 'Extra deep (30 in top)'};
export const CFGS = {doors: 'Doors', d1: 'Drawer over doors', d2: '2 drawers', d3: '3 drawers', d4: '4 drawers', gap: 'Open space (appliance)'};
export const ACCESSORIES = {
  none: {label: 'None'},
  trash: {label: 'Valet pull-out trash', row: 'base', widths: {18: '4WCSC-1835DM-2', 15: '4WCSC-1535DM-1'}, cfg: 'doors'},
  sink: {label: 'Under-sink organizer', row: 'base', widths: {30: '4SBSU-15', 36: '4SBSU-15'}, cfg: 'doors'},
  tray: {label: 'Tray / cutting-board divider', row: 'base', widths: {15: '597-12-52', 18: '597-12-52', 24: '597-12-52', 30: '597-12-52', 36: '597-12-52'}, cfg: 'doors'},
  pegs: {label: 'Drawer peg organizer', row: 'base', widths: {36: '4DPS-3021'}, cfg: 'd2'},
  pantry: {label: 'Pull-out pantry', row: 'tall', widths: {15: '5373-13-MP', 18: '5373-13-MP'}, cfg: 'doors'},
};
export const LEGS_IN = 4.5, COUNTER_IN = 1.5, UPPER_AT_IN = 54;

export const slug = s => s.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '');

export async function loadCatalog() { // bundled with the app, so it also works in the single-file published page
  const [{default: cat}, {default: hw}] = await Promise.all([import('./data/cabinet-catalog.data.js'), import('./data/cabinet-hardware.data.js')]);
  const {applyLivePrices} = await import('./live-prices.js');
  return indexCatalog(applyLivePrices(cat), applyLivePrices(hw));
}

export function indexCatalog(cat, hw) {
  const boxes = {ikea: {base: [], wall: [], tall: [], vtop: []}, '27estore': {base: [], wall: [], tall: [], vtop: []}};
  for (const b of cat.boxes) {
    const sys = boxes[b.supplier]; if (!sys) continue;
    const row = b.type === 'wall' && b.subtype === 'ventilated_top' ? 'vtop' : ['standard', 'standard_door_opening'].includes(b.subtype) ? b.type : null;
    if (!row) continue;
    for (const e of b.priceExamples) sys[row].push({w: +e.widthIn, h: +e.heightIn, d: +e.depthIn, usd: e.usd, seen: e.seen ?? b.seen ?? cat.updated, url: e.url, sku: e.sku, desc: e.desc});
  }
  const lines = {};
  for (const f of cat.fronts) {
    const id = slug(`${f.supplier}-${f.series}`);
    lines[id] = {id, supplier: f.supplier, label: f.series, style: f.style, color: f.colors?.[0] ?? '', materials: f.materials ?? [], system: 'ikea',
      maker: f.supplier === 'ikea' ? 'IKEA' : f.supplier === 'semihandmade' ? 'Semihandmade' : f.supplier,
      rows: f.pricing.examples.map(e => ({kind: e.kind, w: +e.widthIn, h: +e.heightIn, ...e, seen: e.seen ?? cat.updated, pieces: e.piecesPerOrder ?? 1}))};
  }
  for (const f of trendData.fronts) {
    const id = `trend-${slug(f.series)}`, rows = f.examples.filter(e => e.fitStatus === 'vendor_listed_for_sektion' && ['door','drawer_front'].includes(e.kind));
    if (f.compatibilitySystem !== 'IKEA SEKTION' || !rows.length) continue;
    const maker = {ikea:'IKEA',semihandmade:'Semihandmade',modern_twig:'Modern Twig'}[f.supplier] ?? f.supplier;
    lines[id] = {id, supplier:f.supplier, maker, label:f.series, style:f.style, color:f.colors[0], materials:f.materials, trend:true, system:'ikea',
      rows:rows.map(e=>({...e,w:e.widthIn,h:e.heightIn,pieces:e.piecesPerOrder??1}))};
  }
  // Made-to-size makers from the research: any colour, any size, priced by quote only.
  for (const [id, label, style, url, lead, system] of [
    ['custom-shaker', 'Custom Shaker, any paint colour (Nieu)', 'shaker', 'https://www.nieucabinetdoors.com/ikea-cabinet-doors/', 'painted about 5–6 weeks', 'ikea'],
    ['custom-slab', 'Custom slab, any colour or wood (Nieu)', 'slab', 'https://www.nieucabinetdoors.com/ikea-cabinet-doors/', 'Supermatte about 4 weeks, wood grain 4–5', 'ikea'],
    ['custom-xpress', 'Custom fronts for plywood boxes (Xpress)', 'shaker', 'https://xpresscabinetdoors.com/products/1-door-base-cabinet', '7–17 business days production', '27estore'],
  ]) lines[id] = {id, supplier: 'custom', label, style, color: 'any', materials: ['made to order'], maker: label.match(/\((.+)\)/)[1], rows: null, url, lead, quote: true, system};
  return {boxes, lines, hardware: hw.items, suppliers: cat.suppliers, hwDefault: hw.defaultSupplier, updated: cat.updated};
}

// ---- what goes on the face of each box: slots top→bottom, each slot side-by-side fronts ----
export function frontSlots(row, w, h, cfg) {
  const across = fh => (w >= 30 ? [w / 2, w / 2] : [w]).map(fw => ({kind: 'door', w: fw, h: fh}));
  const drawer = fh => ({h: fh, items: [{kind: 'drawer_front', w, h: fh}]});
  if (cfg === 'gap') return [];
  if (row === 'base') {
    if (cfg === 'd1') return [drawer(10), {h: h - 10, items: across(h - 10)}];
    if (cfg === 'd2') return [drawer(h / 2), drawer(h / 2)];
    if (cfg === 'd3') return [drawer(10), drawer(10), drawer(10)];
    if (cfg === 'd4') return [drawer(5), drawer(5), drawer(10), drawer(10)];
  }
  if (row === 'tall') return (h >= 90 ? [40, 50] : h >= 80 ? [40, 40] : [h]).map(fh => ({h: fh, items: across(fh)}));
  return [{h, items: across(h)}];
}
export const frontsOf = slots => slots.flatMap(s => s.items);
export function frontPrice(line, f) { return line?.quote ? null : line?.rows.find(r => r.kind === f.kind && r.w === f.w && r.h === f.h) ?? null; }
export function frontsBuyable(line, row, w, h, cfg) { return !!line && (line.quote || frontsOf(frontSlots(row, w, h, cfg)).every(f => frontPrice(line, f))); }

// Frame (height/depth) for a row, given system, presets and ceiling height (inches).
export function rowFrame(system, row, sec) {
  const shallow = sec.depth === 'top', ceil = sec.ceil;
  if (system === 'ikea') {
    if (row === 'base') return {h: 30, d: shallow ? 14.75 : 24, legs: LEGS_IN};
    if (row === 'wall') return {h: ceil - UPPER_AT_IN >= 46 && sec.rows < 3 ? 40 : 30, d: 14.75, legs: 0};
    if (row === 'top') return {h: ceil - UPPER_AT_IN - 30 >= 20 ? 20 : 15, d: 14.75, legs: 0};
    if (row === 'tall') return {h: sec.height === 'ceiling' && ceil >= 98 ? 90 : 80, d: shallow ? 14.75 : 24, legs: LEGS_IN};
    if (row === 'ttop') { const room = ceil - LEGS_IN - rowFrame(system, 'tall', sec).h; return {h: room >= 20 ? 20 : 15, d: shallow ? 14.75 : 24, legs: 0}; }
  } else {
    if (row === 'base') return {h: 30.5, d: 23.75, legs: LEGS_IN};
    if (row === 'wall') return {h: ceil - UPPER_AT_IN >= 48 && sec.rows < 3 ? 42 : ceil - UPPER_AT_IN >= 42 ? 36 : 30, d: 11.75, legs: 0};
    if (row === 'top') return {h: 30, d: 11.75, legs: 0};
    if (row === 'tall') return {h: sec.height === 'ceiling' && ceil >= 104 ? 96 : sec.height === 'ceiling' && ceil >= 98 ? 90 : 84, d: 23.75, legs: LEGS_IN};
    if (row === 'ttop') return {h: 30, d: 11.75, legs: 0};
  }
  return null;
}
export function rowsFor(sec) {
  if (sec.height === 'counter') return ['base', sec.rows >= 2 ? 'wall' : null, sec.rows >= 3 ? 'top' : null].filter(Boolean);
  return ['tall', sec.height === 'ceiling' || sec.rows >= 2 ? 'ttop' : null].filter(Boolean);
}
const faceRow = row => row === 'top' || row === 'ttop' ? 'wall' : row;
function boxList(cat, system, row, fr) {
  // IKEA tops over deep talls use the 24-in-deep ventilated top boxes; shallow ones use wall boxes.
  if (system === 'ikea' && row === 'ttop' && fr.d === 24) return cat.boxes.ikea.vtop;
  return cat.boxes[system][faceRow(row)];
}
export function boxFor(cat, system, row, w, fr) { return boxList(cat, system, row, fr).find(b => b.w === w && b.h === fr.h && b.d === fr.d) ?? null; }
// Real widths for a row: a box exists at this frame AND the chosen fronts exist at that size.
export function validWidths(cat, system, row, fr, line, cfg = 'doors') {
  const ws = [...new Set(boxList(cat, system, row, fr).filter(b => b.h === fr.h && b.d === fr.d).map(b => b.w))];
  return ws.filter(w => frontsBuyable(line, faceRow(row), w, fr.h, cfg === 'gap' ? 'doors' : cfg)).sort((a, b) => a - b);
}

// Fill a length with real widths. Remainder (always < smallest step) becomes filler strips.
export function fillWidths(widths, lengthIn) {
  const unit = 3, T = Math.floor(lengthIn / unit + 1e-6), ws = [...new Set(widths)].filter(w => w % unit === 0 && w > 0).sort((a, b) => b - a);
  if (!ws.length || T <= 0) return {widths: [], filler: Math.max(0, lengthIn)};
  const cost = w => 10 + (w <= 12 ? 6 : 0) + (w === 21 || w === 27 || w === 33 ? 3 : 0) + (w === 15 ? 1 : 0) + (w > 36 ? 2 : 0);
  const best = Array(T + 1).fill(null); best[0] = {c: 0, pick: []};
  for (let s = 1; s <= T; s++) for (const w of ws) { const k = w / unit; if (k > s || !best[s - k]) continue; const c = best[s - k].c + cost(w); if (!best[s] || c < best[s].c) best[s] = {c, pick: [...best[s - k].pick, w]}; }
  for (let s = T; s >= 0; s--) if (best[s]) {
    const pick = best[s].pick.sort((a, b) => b - a), out = [];
    pick.forEach((w, i) => i % 2 ? out.push(w) : out.unshift(w)); // biggest in the middle
    return {widths: out, filler: Math.round((lengthIn - s * unit) * 8) / 8};
  }
  return {widths: [], filler: lengthIn};
}
export const money = v => v == null ? '—' : `$${Math.round(v).toLocaleString('en-US')}`;
