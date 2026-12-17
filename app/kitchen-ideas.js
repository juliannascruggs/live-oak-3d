import trends from './data/kitchen-trends.data.js';
import rawProducts from './data/kitchen-fronts.data.js';
import {applyLivePrices} from './live-prices.js';
const products = applyLivePrices(rawProducts);
import {slug, frontsBuyable, rowsFor, rowFrame, validWidths, fillWidths} from './cabinet-catalog.js';

const classics = [
  {id:'white-shaker', name:'White Shaker', pitch:'A crisp painted frame and a quiet, warm worktop.', palette:['#f4f3ef','#d5c8b5','#817b70'], materials:{fronts:'White Shaker', counter:'Warm quartz', hardware:'Satin nickel', island:'Painted base with warm quartz'}},
  {id:'farmhouse', name:'Modern farmhouse', pitch:'Framed fronts, a warm island and practical task lighting.', palette:['#eee8db','#927150','#615147'], materials:{fronts:'Painted Shaker', counter:'Warm quartz', hardware:'Black bronze', island:'Furniture-style painted island'}},
  {id:'warm-minimal-oak', name:'Warm minimal oak', pitch:'Pale oak and a matte worktop with restrained details.', palette:['#c5a07a','#e8e0d1','#8e8c81'], materials:{fronts:'Pale oak slab', counter:'Honed quartz', hardware:'Satin nickel', island:'Simple oak island'}},
];
const aliases = {moody:['dark','walnut','burgundy'], warm:['tobacco','walnut','oak'], steel:['stainless','metal'], flutes:['fluted','reeded'], scullery:['prep','pantry','work'], red:['oxblood','burgundy'], ribs:['fluted','reeded']};
const words = s => s.toLowerCase().match(/[a-z0-9]+/g) ?? [];
export function rankIdeas(query = '') {
  const list = [...trends];
  for (const classic of classics) if (new RegExp(`\\b${classic.id.replaceAll('-', '[ -]')}\\b`, 'i').test(query)) list.unshift(classic);
  const tokens = [...new Set(words(query))].filter(w => !['i','a','the','with','and','in','for','kitchen'].includes(w));
  function score(c) {
    if (classics.includes(c)) return 1000;
    const high = new Set(words(`${c.name} ${Object.values(c.materials).join(' ')} ${c.hardware_finish} ${c.door_styles}`));
    const low = new Set(words(`${c.pitch} ${c.show_kitchen} ${c.back_kitchen}`));
    return tokens.reduce((sum, t) => sum + (high.has(t) ? 6 : low.has(t) ? 2 : 0) + (aliases[t] ?? []).filter(a => high.has(a)).length, 0);
  }
  return list.sort((a,b) => score(b) - score(a));
}

const oak = 'trend-vedhamn-oak', slabOak = 'trend-sinarp-oak-veneer', walnut = 'trend-walnut-slab-vertical-grain';
const white = 'ikea-enkoping-white-wood-effect', skinny = 'trend-custom-painted-quarterline';
const nickel = 'H076702-SN', bronze = 'BP36557BBR', brass = '265847';
// Listed product translations, not claims that the inspiration projects used these SKUs.
const looks = {
  'two-kitchen-plan': [[oak,slabOak], '#9e7854','#d9cdba',nickel,'Dekton large-format countertop slab'],
  'curved-stone-island': [[slabOak,oak], '#ab8056','#d6c5b1',nickel,'Dekton large-format countertop slab'],
  'warm-stainless': [[walnut,slabOak,oak], '#6c442e','#b6b8b4',nickel,'Standard island countertop'],
  'mirror-monolith': [[walnut,slabOak], '#795943','#c4c0ae',nickel,'304 stainless — Super No. 8 mirror'],
  'fluted-timber': [[slabOak,oak], '#a5754c','#d8cbb9',nickel,'Timeline unfinished solid-oak fluted scallop'],
  'metal-fronts': [['trend-voxtorp-high-gloss-dark-gray-brown',walnut], '#605650','#494747',null,'T22 Quartz Bronze Mirror'],
  'light-timber': [['trend-rift-white-oak-for-sektion',oak], '#c5a079','#eeeadc',nickel,'Dekton large-format countertop slab'],
  'thick-stone-wet-zone': [[slabOak,oak], '#a58c6c','#d2c6b9',nickel,'Dekton large-format countertop slab'],
  'pocket-door-wall': [[slabOak,oak], '#8c6848','#b9bcb8',bronze,'Standard island countertop'],
  'cool-metal-hardware': [[walnut,slabOak], '#977158','#d3c6b1',nickel,'Dekton large-format countertop slab'],
  'patina-craft': [[oak,slabOak], '#9e724f','#d7cec1',brass,'Dekton large-format countertop slab'],
  'burgundy-stone': [[walnut,slabOak], '#6a4934','#795759',nickel,'Dekton large-format countertop slab'],
  'skinny-shaker': [[skinny,oak], '#cbc3b2','#e7dfd0',nickel,'Dekton large-format countertop slab'],
  'lit-reeded-glass': [[skinny,oak], '#93724f','#c4b8a7',bronze,'Dekton large-format countertop slab'],
  'white-shaker': [[white], '#f4f3ef','#ded4c5',nickel,'Dekton large-format countertop slab'],
  farmhouse: [[white], '#f4f3ef','#e0d4c4',bronze,'Dekton large-format countertop slab'],
  'warm-minimal-oak': [[slabOak,oak], '#b59471','#e2d9cb',nickel,'Dekton large-format countertop slab'],
};

export function ideaOptions(cat, idea) {
  const [lines,color,counterColor,pull,material] = looks[idea.id];
  const stock = products.stock.find(r => r.series === material);
  return {lines: [...new Set([...lines, white])].filter(id=>cat.lines[id]), color, counterColor, pull, stock};
}

// Prefer a line that preserves the designed module arrangement. If the current
// system cannot take it, use the existing measured length to lay out stock sizes.
export function chooseIdeaLine(cat, idea, section) {
  const {lines} = ideaOptions(cat, idea);
  let best = null;
  for (const id of lines) {
    const line = cat.lines[id];
    if (line.system === section.system && Object.values(section.rows_ ?? {}).some(r => r.mods.length) &&
        Object.entries(section.rows_).every(([row,r]) => !r.none && r.mods.every(m => m.cfg === 'gap' || frontsBuyable(line,['top','ttop'].includes(row)?'wall':row,m.w,r.fr.h,m.cfg)))) return {line, keep:true};
    if (rowsFor(section).every(row => {
      const fr = rowFrame(line.system,row,section);
      const widths = validWidths(cat,line.system,row,fr,line);
      const fill = fillWidths(widths,section.len);
      return fill.widths.length && fill.filler < 3;
    })) best ??= {line, keep:false};
  }
  return best;
}

export function materialCatalog(cat) {
  const fmt = r => [r.widthIn,r.heightIn,r.depthIn].filter(v=>v>0).join(' × ') + ' in';
  const trendFronts = products.fronts.map(l => ({
    label:l.series, supplier:cat.lines[`trend-${slug(l.series)}`]?.maker ?? l.supplier, fit:l.compatibilitySystem,
    line:cat.lines[`trend-${slug(l.series)}`]?.id, tags:l.trendTags, trend:true, url:l.sampleUrl,
    rows:l.examples.map(r=>({...r,size:fmt(r)}))
  }));
  const existing = Object.values(cat.lines).filter(l=>!l.trend).map(l=>({
    label:l.label, supplier:l.maker, line:l.id, fit:l.system==='ikea'?'IKEA SEKTION':'27estore', trend:false, url:l.url,
    rows:(l.rows??[]).map(r=>({...r,size:`${r.w} × ${r.h} in`}))
  }));
  const stock = new Map();
  for (const row of products.stock) stock.set(row.series, [...(stock.get(row.series) ?? []),row]);
  return [...trendFronts, ...Array.from(stock,([label,rows])=>({label,supplier:rows[0].supplier,trend:true,kind:rows[0].kind,tags:rows[0].trendTags,rows:rows.map(r=>({...r,size:r.widthIn&&(r.heightIn||r.depthIn)?fmt(r):''}))})), ...existing];
}
