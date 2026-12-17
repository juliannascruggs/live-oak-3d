// Weekly verified prices (tools/apply_live_prices.py) laid over the bundled kitchen catalog.
// Only prices read live from the product page replace the research snapshot; everything else
// keeps its original price and "Seen" date. Pages found gone are flagged, not priced.
import live from './data/kitchen-live-prices.data.js';

const PRICE_KEYS = ['usd', 'priceUsd'];
const DATE_KEYS = ['seen', 'observedOn'];

export const livePrices = live;

export function applyLivePrices(data, overlay = live) {
  const prices = overlay?.prices ?? {}, gone = new Set(overlay?.gone ?? []);
  const seen = new WeakSet();
  const walk = o => {
    if (!o || typeof o !== 'object' || seen.has(o)) return;
    seen.add(o);
    if (Array.isArray(o)) { o.forEach(walk); return; }
    const key = PRICE_KEYS.find(k => k in o);
    if (key && typeof o.url === 'string') {
      const p = prices[o.url];
      if (p) {
        o[key] = p.usd;
        const dk = DATE_KEYS.find(k => k in o) ?? 'seen';
        o[dk] = p.seen;
        o.liveChecked = true;
      } else if (gone.has(o.url)) o.pageGone = true;
    }
    for (const v of Object.values(o)) walk(v);
  };
  walk(data);
  return data;
}
