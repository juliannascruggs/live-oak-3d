import rawData from './data/kitchen-hardware.data.js';
import {applyLivePrices} from './live-prices.js';
const data = applyLivePrices(rawData);
import trade from './data/kitchen-trade.data.js';
import {frontSlots, ACCESSORIES} from './cabinet-catalog.js';

const bySku = new Map(data.skus.map(r => [r.sku,r]));
export const hardwareProduct = sku => bySku.get(sku);
const programs = new Map(trade.programs.map(r=>[r.id,r]));
const supplierPrograms = {'woodworkerexpress':'wwe', 'cabinetpartscom':'cabinetparts', 'woodworkershardware':'wwh', 'ikea':'ikea', 'semihandmade':'semi', 'nieu':'nieu', 'hardwarehut':'hut', 'knobdepot':'knobdepot', 'thehomedepot':'hd', 'homedepot':'hd', 'lowes':'lowes', 'fergusonhome':'ferg', 'plykea':'ply'};
export const tradeFor = supplier => programs.get(supplierPrograms[supplier?.toLowerCase().replace(/[^a-z0-9]/g,'')]) ?? null;
// Only the research's exact-SKU, same-pack priced comparisons from known suppliers.
export function bestHardwareOffer(part) {
  const base = part.offer;
  const approved = /^(Woodworker Express|Woodworker.s Hardware|CabinetParts\.com|The Home Depot|Lowe.s|Ferguson Home|Hardware Hut|IKEA)$/;
  const alternatives = (part.comparedOffers ?? []).filter(o => approved.test(o.supplier) && ['in_stock','listed'].includes(o.availability) && Number.isFinite(o.priceUsd) && o.url && (o.quantityPerOrderUnit ?? 1) === base.quantityPerOrderUnit && (o.unit ?? base.unit) === base.unit);
  return [base,...alternatives].sort((a,b) => (a.priceUsd ?? Infinity) - (b.priceUsd ?? Infinity) || Number(b.availability==='in_stock')-Number(a.availability==='in_stock'))[0];
}

export function specHardware(s, line) {
  const parts = new Map(), warnings = [], pending = [];
  const ikea = s.system === 'ikea', rules = data.rules;
  function need(sku, count, where, group='Hardware', size='', note='') {
    const p = bySku.get(sku); if (!p) return;
    const a = parts.get(sku) ?? {p,count:0,tags:new Set(),group,size,note};
    a.count += count; a.tags.add(where); parts.set(sku,a);
  }
  function review(tag,item,note,group='Hardware',sku='') {
    warnings.push(`${tag}: ${note}`);
    const p = bySku.get(sku);
    pending.push({tag,item,note,group,sku,qty:null,each:null,url:p?.offer.url??'',supplier:p?.offer.supplier??''});
  }
  for (const [row,R] of Object.entries(s.rows_ ?? {})) for (const [i,m] of R.mods.entries()) {
    if (m.cfg === 'gap') continue;
    const tag = `${{base:'Lower',wall:'Upper',top:'Top',tall:'Tall',ttop:'Above tall'}[row]} ${i+1}`, {h,d} = R.fr;
    // Planning allowances only. Measured opening can override the unobstructed frame projection.
    const opening = m.opening ?? {w:m.w-1.5,h:h-1.5,d:d-1};
    const acc = ACCESSORIES[m.acc];
    const frontMounted = m.acc === 'trash' || m.acc === 'pantry';
    const slots = frontSlots(['top','ttop'].includes(row)?'wall':row,m.w,h,m.cfg);
    for (const f of slots.flatMap(x=>x.items)) {
      if (s.pull && line?.style !== 'integrated_pull') need(s.pull,1,tag);
      if (f.kind === 'door') {
        if (frontMounted) continue; // Pullout kit carries the decorative front, not side hinges.
        const count = rules.hinges.conservativeScreen.find(r=>f.h<=r.heightMaxIn)?.count;
        if (!count || line?.style==='framed_glass') { review(tag,'Specialty hinge','Confirm door material, weight and hinge schedule.'); continue; }
        if (ikea) need(rules.ikea.sideHungSku,count,tag,'Hardware','','Built-in damper and SEKTION mounting plates; confirm loaded door weight.');
        else {
          need('71B3550',count,tag,'Hardware','','Assumes frameless full overlay, 16 mm overlay at 5 mm cup-edge distance. Confirm door weight, boring and reveal.');
          need('173L6100',count,tag,'Hardware','0 mm plate');
        }
        continue;
      }
      if (ikea) {
        // SEKTION pulled fronts: 5-inch → low, 10-inch → medium, 15-inch → high.
        const hc = {5:'low',10:'medium',15:'high'}[f.h];
        const kit=rules.ikea.drawerKits.find(k=>k.nominalWidthIn===m.w && k.nominalDepthLabelIn===d && k.heightClass===hc);
        if (kit) need(kit.sku,1,tag,'Drawers',`${m.w} W × ${d} D in cabinet; ${hc}`,'Soft-close runners and hardware included; exact matching front listed separately.');
        else review(tag,'MAXIMERA drawer kit',`No exact catalog drawer kit for ${m.w} W × ${d} D in with a ${f.h} in front.`,'Drawers');
      } else {
        const slide = rules.slides.rows.filter(r=>r.series==='563H' && r.minInsideDepthMm<=opening.d*25.4 && opening.w*25.4-r.insideWidthDeductionMm>=rules.drawerBox.minStandardLockInsideWidthMm).sort((a,b)=>b.nominalLengthIn-a.nominalLengthIn)[0];
        const drawerH = Math.floor(Math.min(f.h,opening.h)*25.4 - slide?.minOpeningMinusDrawerHeightMm);
        if (!slide || drawerH <= 0) { review(tag,'Drawer runner and locks','Confirm the clear drawer aperture before selecting slides.','Drawers'); continue; }
        need(slide.sku,2,tag,'Drawers',`${slide.nominalLengthIn} in pair`,'BLUMOTION soft close; direct side mounting.');
        slide.lockingSku.forEach(sku=>need(sku,1,tag,'Drawers'));
        const insideW=Math.floor(opening.w*25.4-slide.insideWidthDeductionMm);
        pending.push({group:'Drawers',tag,item:'Made-to-size drawer box (quote)',qty:1,each:null,size:`${insideW+32} W × ${slide.drawerLengthMm} D × ≤${drawerH} H mm`,note:'Outside width assumes two 16 mm sides. Confirm mounting planes and exact drawer plan.'});
      }
    }
    if (!acc || m.acc==='none') continue;
    const sku = acc.widths[m.w], p = bySku.get(sku), min=p?.fitByConstructionIn?.framelessOverlay;
    if (m.cfg!==acc.cfg || p?.fitMode!=='opening_screen' || !min || !['w','h','d'].every(k=>Number.isFinite(opening[k])&&Number.isFinite(min[k])&&opening[k]>=min[k]) || (p.fitsBoxWidthsIn?.length&&!p.fitsBoxWidthsIn.includes(m.w))) {
      review(tag,acc.label,`Confirm ${acc.label.toLowerCase()} fit and travel with the clear opening; not priced into the order.`, 'Inserts',sku);
    } else need(sku,1,tag,'Inserts',`${min.w} W × ${min.h} H × ${min.d} D in min. opening`,'Verify installed clear opening and front travel before ordering.');
  }
  const rows = [...parts.values()].map(({p,count,tags,group,size,note}) => {
    const o=bestHardwareOffer(p);
    const centers = p.attributes?.holeCentersMm?.map(mm=>`${mm} mm`).join(' or ') ?? p.attributes?.holeCentersIn?.map(inches=>`${inches} in`).join(' or ');
    return {group,tag:[...tags].join(', '),item:`${p.brand} ${p.name}`,sku:p.sku,qty:Math.ceil(count/o.quantityPerOrderUnit),unit:o.unit,each:o.priceUsd,url:o.url,supplier:o.supplier,seen:o.observedOn ?? p.offer.observedOn,size:size||(centers?`${centers} centers`:''),note, pieces:count,pack:o.quantityPerOrderUnit};
  });
  return {rows:[...rows,...pending], warnings};
}
