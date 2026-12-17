export const DEFAULT_PROGRAM={beds:3,baths:2,sqft:null,stories:0,garage:false,style:'any',finish:'standard',must:'',cap:null,land:null};
export const STYLES={any:'Any style',modern:'Modern',hill:'Hill Country Modern',courtyard:'Courtyard',porch:'Gabled porch'};
export const money=n=>n.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});
const amount=(v,s='')=>Number(v.replace(/,/g,''))*(/^m/i.test(s)?1e6:/^k/i.test(s)?1e3:1);
export function readBrief(text){
 const s=text.toLowerCase();const out={};
 for(const [k,re] of Object.entries({beds:/\b(\d+)\s*[- ]?\s*bed(?:room)?s?\b/,baths:/\b(\d+(?:\.5)?)\s*[- ]?\s*bath(?:room)?s?\b/,sqft:/\b(\d[\d,]*)\s*(?:sq\.?\s*ft\.?|square feet|sf)\b/})){
  const m=s.match(re);if(m)out[k]=amount(m[1]);
 }
 const story=s.match(/\b(one|two|single|[12])[- ]stor(?:y|ies)\b/);if(story)out.stories=/two|2/.test(story[1])?2:1;
 if(/\bgarage\b/.test(s))out.garage=!/\b(?:no|without(?: a)?) garage\b/.test(s);
 const style=Object.keys({hill:/hill country/,courtyard:/courtyard/,modern:/\bmodern\b/,porch:/gabled porch/}).find(k=>({hill:/hill country/,courtyard:/courtyard/,modern:/\bmodern\b/,porch:/gabled porch/})[k].test(s));if(style)out.style=style;
 const prices=[...s.matchAll(/\$\s*(\d[\d,]*(?:\.\d+)?)\s*([mk])?\b/g)];
 const land=prices.find(m=>/^\s*(?:for (?:the )?)?(?:land|lot)\b/.test(s.slice(m.index+m[0].length)));
 const cap=prices.find(m=>m!==land);if(cap)out.cap=amount(cap[1],cap[2]);if(land)out.land=amount(land[1],land[2]);
 if(/\b(?:luxury|premium|high[- ]end)\b/.test(s))out.finish='premium';else if(/\b(?:simple|value) finishes\b/.test(s))out.finish='simple';
 const must=text.match(/\bmust[- ]have[s]?:\s*([^.;]+)/i);if(must)out.must=must[1].trim();
 return out;
}
export function programArea(p){return Math.round(p.sqft??(800+Math.max(0,p.beds-2)*220+Math.max(0,p.baths-1)*120+(p.must?120:0)));}
export function roomAllowance(p,sqft){
 let beds=p.beds,baths=p.baths;
 const minimum=()=>700+Math.max(0,beds-2)*165+Math.max(0,baths-1)*95;
 while(sqft<minimum()&&(beds>1||baths>1)){
  if(baths>Math.max(1,beds-1))baths=Math.max(1,baths-.5);else if(beds>1)beds--;else baths=Math.max(1,baths-.5);
 }
 return {beds,baths,partial:beds<p.beds||baths<p.baths||sqft<minimum()};
}
export function budgetVerdict(total,p){
 if(p.cap===null||p.cap===undefined)return 'No budget target';
 if(p.land===null||p.land===undefined)return `${money(p.cap)} all-in target · add land price to compare`;
 const target=money(p.cap),delta=money(Math.abs(p.cap-total.likely));
 if(total.low>p.cap)return `Low estimate over ${target}, before unpriced work`;
 if(total.high<=p.cap)return `High estimate below ${target}, before unpriced work`;
 if(total.likely>p.cap)return `Midpoint ${delta} over ${target}, before unpriced work`;
 return `Midpoint ${delta} below ${target}; high estimate over target, before unpriced work`;
}
