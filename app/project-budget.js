// Whole-project planning budget for a proposed house on a looked-up Austin lot.
// Rate sources and planning assumptions are documented in BUDGET-SOURCES.md;
// the source id on each line points there. Planning allowances, not bids.
import {nearest} from './lot-context.js';
import {terrainHeight} from './site-terrain.js';
import {calculate,RATES as COST,TAX} from './estimate.js';
import {shopProduct} from './shop-catalog.js';
import {roomAllowances,bloomAllowances} from './scope-allowances.js';
import {featureArea} from './point-words.js';

export const SOURCES={
 partition:{url:"https://www.homewyse.com/services/cost_to_frame_interior_wall.html"},
 bloomParts:{url:"https://www.adafruit.com/product/4776"},
 pool:{url:'https://homeguide.com/costs/concrete-pool-cost'},
 patio:{url:'https://homeguide.com/costs/patio-cost'},
 deck:{url:'https://homeguide.com/costs/cost-to-build-a-deck'},
 window:{name:"HomeGuide double-pane window cost; incremental area assumption",url:"https://homeguide.com/costs/double-pane-windows-cost"},
 house:{name:'Austin custom-builder ranges (Mission Home Builders; Levesque & Co., 2025–26)',url:'https://www.missionhomebuilders.com/cost-to-build-custom-home-austin'},
 grading:{name:'HomeGuide, cost to level or regrade land (Jan 2026)',url:'https://homeguide.com/costs/cost-to-level-or-regrade-yard'},
 retaining:{name:'HomeGuide, retaining wall cost per sq ft of wall face',url:'https://homeguide.com/costs/retaining-wall-cost'},
 driveway:{name:'HomeGuide, concrete driveway cost (standard plain gray)',url:'https://homeguide.com/costs/concrete-driveway-cost'},
 water:{name:'Utility Cost Guide, water service line cost (Oct 2026)',url:'https://utilitycostguide.com/water-service-line-cost/'},
 sewer:{name:'HomeGuide, sewer line installation cost',url:'https://homeguide.com/costs/sewer-line-installation-cost'},
 demolition:{name:'Fixr, house demolition cost per sq ft',url:'https://www.fixr.com/costs/house-demolition'},
 permits:{name:'City of Austin residential plan review & inspection fee schedule, effective Oct 1 2026',url:'https://austin.widen.net/content/kqozxt8sbc/pdf/Fees_Residential.pdf'},
 tap:{name:'Austin Water capital recovery, meter, tap and inspection fees (Utility Cost Guide summary, Nov 2026)',url:'https://utilitycostguide.com/austin-tx-tap-fees'},
 design:{name:'HomeGuide, architect fees as % of construction (custom homes 8–15%)',url:'https://homeguide.com/costs/architect-cost'},
 contingency:{name:'PlansPlace, owner contingency for a custom build on your own lot (8–12%)',url:'https://plansplace.com/blog/construction-contingency-fund-how-much'},
};
export const RATES={
 grading:[.40,2.00],          // $/sq ft of graded area
 retaining:[35,65],           // $/sq ft of wall face
 driveway:[6,10],             // $/sq ft, standard plain concrete
 drivewayWidth:[10,12],       // ft; HomeGuide 1-car sizes 10'x20' and 12'x24'
 water:[30,150],              // $/ft private service line
 sewer:[40,180],              // $/ft sewer line installed
 demolition:[5,10],           // $/sq ft average house demolition
 tap:[7619.42,11996.98],      // Austin Water: 5/8" meter (2018–23 plat) to 3/4" meter (2023+ plat)
 design:[.08,.15],
 contingency:[.08,.12],
};
// City of Austin FY2026-27 (effective 10/01/2026) one- and two-family dwelling fees.
const reviewTiers=[[1000,986.15,0],[2000,1183.38,.1972],[3000,1380.61,.1972],[4000,1577.84,.1972],[5000,1775.07,.1972],[Infinity,1972.30,.02099]];
// Trade inspection lines: Building, Electrical, Mechanical, Plumbing, Energy base + printed $/sq ft over tier start.
const tradeTiers=[[1000,[318.48,183.69,127.68,220.47,72.38],0],[2000,[318.48,204.53,127.68,223.49,72.38],6.33+2.58+.86+3.16],[3000,[318.48,204.53,127.68,223.49,72.38],6.33+2.58+.86+3.16],[4000,[436.11,256.10,142.07,286.81,72.38],3.19+2.58+1.35+2.94],[5000,[468.04,281.88,155.63,316.26,72.38],3.02+1.37+2.71+2.06],[Infinity,[498.28,295.63,182.79,336.89,72.38],31.67+21.17+13.56+29.58]];
const FIXED_FEES={application:112.76,electricService:200,buildingService:200,dgpa:12.10,driveway:220,fireReview:125,fireFinal:370,treeReview:566.93,treeInspection:449.75,demoProcessing:106.72,preDemo:60.50,demoPermit:81.07};
const tier=(tiers,sqft)=>{let start=0;for(const t of tiers){if(sqft<=t[0])return [t,start];start=t[0];}};
export function permitFees(sqft,{driveway=false,demolition=false}={}){
 const [r,rs]=tier(reviewTiers,sqft),review=r[1]+r[2]*Math.max(0,sqft-rs);
 const [t,ts]=tier(tradeTiers,sqft),base=t[1].reduce((a,b)=>a+b,0),over=Math.max(0,sqft-ts);
 const f=FIXED_FEES,always=f.application+review+f.electricService+f.buildingService+f.dgpa+(driveway?f.driveway:0)+(demolition?f.demoProcessing+f.preDemo+f.demoPermit:0);
 // Low: trade base fees only. High: printed per-sq-ft trade rates taken literally,
 // plus fire and tree review fees the City applies case by case.
 return [always+base,always+base+t[2]*over+f.fireReview+f.fireFinal+f.treeReview+f.treeInspection];
}
const down=v=>Math.floor(v/100)*100, up=v=>Math.ceil(v/100)*100;
const money=([a,b])=>[down(a),up(b)];
const area=ring=>Math.abs(ring.reduce((s,p,i)=>{const q=ring[(i+1)%ring.length];return s+p[0]*q[1]-q[0]*p[1];},0))/2;
function inside(p,ring){let on=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const a=ring[i],b=ring[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])on=!on;}return on;}
const centroid=r=>r.reduce((s,p)=>[s[0]+p[0]/r.length,s[1]+p[1]/r.length],[0,0]);
const fmt=n=>Math.round(n).toLocaleString('en-US');
const at=(h,x,y)=>h.origin.map((v,i)=>v+h.u[i]*x+h.n[i]*y);
// The point a car or service line reaches: garage door when present, else the entry.
export function arrival(h){
 const W=h.w*(h.sx??1);
 if(h.garage)return {point:at(h,W+7,0),to:'garage'};
 if(h.kind==='hill')return {point:at(h,h.courtX+h.courtWidth*(h.entryShift===-1?.30:h.entryShift===1?.70:.47),h.courtDepth),to:'entry'};
 if(h.kind==='kinney-split'&&h.door)return {point:at(h,h.door.x,h.door.y??0),to:'entry'};
 return {point:at(h,W/2+(h.entryShift??0)*W*.25,0),to:'entry'};
}
// Street reference from the lot bundle: mapped pavement edge first, then centerline, then the lookup's street point.
export function streetReference(site){
 const s=site.context?.street, valid=p=>Array.isArray(p)&&p.length>=2;
 const edge=s?.status==='ok'?(s.edge_paths??[]).filter(valid):[];
 if(edge.length)return {paths:edge,mode:'edge',name:s.name};
 const centerline=(s?.centerline_paths??[]).filter(valid);
 if(centerline.length)return {paths:centerline,mode:'centerline',name:s?.name};
 if(Array.isArray(site.streetPoint)&&site.streetPoint.every(Number.isFinite))return {paths:[[site.streetPoint,site.streetPoint]],mode:'point'};
 return null;
}
export function existingStructures(site){
 const b=site.context?.buildings;if(b?.status!=='ok'||!Array.isArray(site.lot))return [];
 return (b.features??[]).flatMap(f=>(f.rings??[]).slice(0,1).map(r=>({ring:r,source:f.capture_source??''}))).filter(({ring})=>ring.length>=3&&inside(centroid(ring),site.lot)).map(({ring,source})=>({sqft:area(ring),source}));
}
function slopeUnderHouse(site,h){
 const z=(h.grade??[]).map(p=>p[2]).filter(Number.isFinite);
 if(!z.length||!h.outline?.length)return null;
 const drop=Math.max(...z)-Math.min(...z);
 let best=null;
 h.outline.forEach((a,i)=>{const b=h.outline[(i+1)%h.outline.length],m=terrainHeight(site.terrain,(a[0]+b[0])/2,(a[1]+b[1])/2);
  if(m!==null&&(!best||m>best.z))best={z:m,len:Math.hypot(b[0]-a[0],b[1]-a[1])};});
 return best&&{drop,len:best.len};
}
// The concept's bundled build rate already includes standard flooring. Allocate a budget LVP
// benchmark within that unchanged rate; it is a planning assumption, not a builder's bid.
const standardFloor={materials:[1.25,2],labor:[2,2.25],source:'https://ccfaustin.com/lvp-flooring-cost-guide-austin-tx'};
// Shop this picks use the editor's case math, installation benchmark and materials tax.
// Kept out of the design-fee and contingency base so the total moves by exactly this line.
export const SHOP_KINDS=['floor','range'];
const cents=v=>'$'+v.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
export function shopItemLine(kind,item,h,tax=TAX){
 const p=shopProduct(item?.id),noun=kind==='floor'?'Floor':'Range';
 const base={id:`shop:${kind}`,label:`${noun} from Shop this${p?`: ${p.brand} ${p.name}`:''} · added to estimate`,group:'Construction',shop:true,kind,product:p?.id??null,source:p?.url??''};
 const pair=values=>values.map(cents).join('–');
 const price=p&&(kind==='floor'?p.casePrice:p.price);
 if(!p||p.kind!==kind||!Number.isFinite(price))return {...base,low:null,high:null,priced:false,basis:'Not priced: no verified price for this product.'};
 let r,labor,basis,credit=[0,0];
 if(kind==='floor'){
  r=calculate({qty:h.sqft,waste:10,coverage:p.coverage,minCases:p.minCases??0,price:p.casePrice,laborQty:h.sqft,rate:null},tax);
  labor=p.tile?null:[h.sqft*COST.floor[2],h.sqft*COST.floor[4]];
  credit=standardFloor.materials.map((v,i)=>h.sqft*(v*(1+tax/100)+(labor?standardFloor.labor[i]:0)));
  basis=`${fmt(h.sqft)} conditioned sq ft + 10% waste → ${r.buyQty} cases × ${cents(p.casePrice)} = ${cents(r.material)} materials, ${tax}% tax ${cents(r.salesTax)}, ${labor?`installation $${COST.floor[2].toFixed(2)}–$${COST.floor[4].toFixed(2)}/sq ft`:'installation not priced'}. ${p.retailer}, checked ${p.checked_at}.`;
 }else{
  r=calculate({qty:1,waste:0,coverage:0,price:p.price,laborQty:1,rate:null},tax);
  labor=[COST.range[2],COST.range[4]];
  basis=`${p.priceKind??'Price'} ${cents(p.price)}, ${tax}% tax ${cents(r.salesTax)}, installation ${cents(COST.range[2])} with existing hookups. ${p.retailer}, checked ${p.checked_at}.`;
 }
 const gross=[r.material+r.salesTax+(labor?.[0]??0),r.material+r.salesTax+(labor?.[1]??0)];
 const allowance=kind==='floor'?`Builder-standard flooring credit ${pair(credit)} (${labor?'budget vinyl plank materials, tax and installation':'budget vinyl plank materials and tax; standard installation retained until tile labor is priced'}).`:'No standard range allowance in this estimate.';
 return {...base,low:Math.floor(gross[0]-credit[0]),high:Math.ceil(gross[1]-credit[1]),gross,credit,creditSource:kind==='floor'?standardFloor.source:null,priced:true,partial:!labor,basis:`${basis} Pick ${pair(gross)}. ${allowance}`};
}
const line=(id,label,range,basis,{source=id,...extra}={})=>({id,label,low:range?range[0]:null,high:range?range[1]:null,priced:!!range,basis,source:SOURCES[source]?.url??'',...extra});
// base: the concept as first proposed; changes: labels of applied edits, oldest first.
export function projectBudget(site,h,{base=h,changes=[],program}={}){
 const lines=[];
 lines.push(line('house','House construction as proposed',base.range,`${base.name} as proposed: ${fmt(base.sqft)} conditioned sq ft × $${base.rate.join('–$')}/sq ft plus planning allowances for roof, porch, garage and finishes where applicable. The house range is rounded outward to $5,000.`,{group:'Construction'}));
 // Additional outdoor construction stays out of conditioned square footage.
 const sArea=h.shadeCanopy?h.shadeCanopy.w*h.shadeCanopy.d:0;
 const tArea=h.terrace?.reduce((sum,t)=>sum+t.w*t.d,0)??0;
 if(sArea)lines.push(line('overhang','Deep shade overhang',money([sArea*55,sArea*95]),`${fmt(sArea)} sq ft at $55–$95/sq ft, conceptual roof, soffit and support allowance.`,{group:'Construction',source:'overhang'}));
 if(tArea)lines.push(line('terrace','Stepped terrace',money([tArea*30,tArea*65]),`${fmt(tArea)} sq ft at $30–$65/sq ft, conceptual paving and low seat wall allowance. Structural retaining, if needed, is separate.`,{group:'Site work',source:'terrace'}));
 if(h.kind==='hill'&&!h.courtPlantingOff){
  const bed=h.courtWidth*.23*h.courtDepth*.44+(h.w*h.sx-h.courtX-h.courtWidth-.8)*(h.courtDepth*.33-.27);
  lines.push(line('court-planting','Arrival court planting',money([bed*35,bed*65]),`${fmt(bed)} sq ft of raised beds at $35–$65/sq ft for low masonry, gravel and grasses. Planning allowance, not a quote.`,{group:'Site work',source:'terrace'}));
 }
 for(const f of h.features??[]){
  const a=f.width*f.depth, apron=featureArea(f)-a;
  const rate=f.feature==='pool'?[165,300]:f.feature==='patio'?[10,17]:[20,25];
  const source=f.feature;
  lines.push(line(f.id,`${f.width} × ${f.depth} ft ${f.feature}`,money(rate.map((v,i)=>a*v+apron*[10,17][i])),`${fmt(a)} sq ft × $${rate.join('–$')}/sq ft${apron?` plus ${fmt(apron)} sq ft coping/paver apron at $10–$17/sq ft`:''}. Planning allowance; specialty excavation, drainage, barriers, permits and utility upgrades not priced.`,{group:'Site work',source}));
 }
 for(const [id,e] of Object.entries(h.openingEdits??{})){
  // Incremental glazing allowance, not a second full window purchase.
  lines.push(line(`opening:${id}`,'Enlarged window allowance',money([e.extraArea*50,e.extraArea*150]),`${e.extraArea.toFixed(1)} added sq ft × $50–$150/sq ft incremental glazing assumption; structural changes not priced.`,{group:'Construction',source:'window'}));
 }
 const delta=[h.range[0]-base.range[0],h.range[1]-base.range[1]];
 const looked=!!h.look;
 const picks=SHOP_KINDS.filter(k=>h.shop?.[k]).map(k=>shopProduct(h.shop[k].id)).map((p,i)=>p?`${p.brand} ${p.name}`:'unpriced pick');
 const houseChanges=changes.filter(l=>!/^Resize |^Swap |^Add a bedroom$/.test(l));
 lines.push(line('changes','House envelope & finish adjustment',delta,houseChanges.length?`${houseChanges.join(', ')}. Change in the house estimate${looked?', including the matched-look finish allowance':''}.`:picks.length?`No change to the house estimate. Applied from Shop this: ${picks.join(', ')} (own ${picks.length===1?'line':'lines'} below).`:'No additional envelope or finish cost. Room, window, site and product allowances have their own rows.',{group:'Construction',source:'house',delta:true}));
 const roomRows=roomAllowances(h,program);
 for(const r of roomRows)lines.push(line(r.id,r.label,r.range,r.basis,{group:'Construction',source:r.source}));
 const houseTotal={low:h.range[0]+roomRows.reduce((v,r)=>v+r.range[0],0),high:h.range[1]+roomRows.reduce((v,r)=>v+r.range[1],0)};
 for(const kind of SHOP_KINDS)if(h.shop?.[kind])lines.push(shopItemLine(kind,h.shop[kind],h));
 const street=streetReference(site),go=arrival(h);
 const reach=street&&nearest(go.point,street.paths).distance;
 const where=street?.mode==='edge'?'mapped street edge':street?.mode==='centerline'?'mapped street centerline (pavement edge unverified)':'street point from the address lookup';
 const drive=Number.isFinite(reach)?[reach*RATES.drivewayWidth[0]*RATES.driveway[0],reach*RATES.drivewayWidth[1]*RATES.driveway[1]]:null;
 const graded=h.footprint+(Number.isFinite(reach)?reach*RATES.drivewayWidth[1]:0);
 lines.push(line('grading','Grading',money([graded*RATES.grading[0],graded*RATES.grading[1]]),`${fmt(graded)} sq ft under the house${Number.isFinite(reach)?' and driveway':''} at $${RATES.grading.map(v=>v.toFixed(2)).join('–$')}/sq ft. Lot rises ${site.relief_ft} ft end to end (LiDAR).`,{group:'Site work'}));
 const s=slopeUnderHouse(site,h);
 lines.push(s?line('retaining','Retaining walls',money([0,s.len*s.drop*RATES.retaining[1]]),s.drop<1?`Ground under the house varies ${s.drop.toFixed(1)} ft; little or no wall expected.`:`Ground drops ${s.drop.toFixed(1)} ft under the house. Up to one ${fmt(s.len)} ft wall on the uphill side at $${RATES.retaining.join('–$')}/sq ft of face; grading alone may do it.`,{group:'Site work'}):line('retaining','Retaining walls',null,'Not priced: no measured ground under the house.',{group:'Site work'}));
 lines.push(drive?line('driveway','Driveway',money(drive),`${fmt(reach)} ft from the ${where} to the ${go.to}, ${RATES.drivewayWidth.join('–')} ft wide (${RATES.drivewayWidth.map(w=>fmt(reach*w)).join('–')} sq ft), plain concrete $${RATES.driveway.join('–$')}/sq ft.`,{group:'Site work'}):line('driveway','Driveway',null,'Not priced: no mapped street for this lot.',{group:'Site work'}));
 lines.push(Number.isFinite(reach)?line('utilities','Water & sewer lines',money([reach*(RATES.water[0]+RATES.sewer[0]),reach*(RATES.water[1]+RATES.sewer[1])]),`${fmt(reach)} ft run from the ${where} to the house: water $${RATES.water.join('–$')}/ft plus sewer $${RATES.sewer.join('–$')}/ft. Electric and gas not priced.`,{group:'Site work',source:'water',sources:[SOURCES.water.url,SOURCES.sewer.url]}):line('utilities','Water & sewer lines',null,'Not priced: no mapped street to measure the run from.',{group:'Site work',source:'water'}));
 const existing=existingStructures(site).filter(b=>b.sqft>0),demo=existing.reduce((a,b)=>a+b.sqft,0);
 if(existing.length)lines.push(line('demolition','Demolition',money([demo*RATES.demolition[0],demo*RATES.demolition[1]]),`${existing.length} existing ${existing.length===1?'structure':'structures'} on the City footprint map (${existing.map(e=>e.source).filter(Boolean).join(', ')||'date not supplied'}), ${fmt(demo)} sq ft at $${RATES.demolition.join('–$')}/sq ft. Asbestos not included.`,{group:'Site work'}));
 else lines.push(line('demolition','Existing structures — unverified (demolition not priced)',null,'The City footprint map does not verify whether the lot is vacant. Confirm current structures and demolition costs, including permits, before relying on this total.',{group:'Site work'}));
 lines.push(line('permits','City permits & review',money(permitFees(h.sqft,{driveway:!!drive,demolition:existing.length>0})),`City of Austin fees (Oct 2026) for a ${fmt(h.sqft)} sq ft new home: plan review, inspections${drive?', driveway review':''}${existing.length?', demolition permit':''}; high end adds fire and tree review.`,{group:'Permits & fees'}));
 lines.push(line('tap','Water & wastewater connection',money(RATES.tap),'Austin Water impact, meter and tap fees for one new meter; plat date can change this.',{group:'Permits & fees'}));
 const build=[0,1].map(i=>lines.filter(l=>l.priced&&!l.shop&&(l.group==='Construction'||l.group==='Site work')).reduce((sum,l)=>sum+(i?l.high:l.low),0));
 lines.push(line('design','Design fees',money([build[0]*RATES.design[0],build[1]*RATES.design[1]]),`Architect ${RATES.design.map(v=>v*100).join('–')}% of construction and site work (typical for custom homes).`,{group:'Design & contingency'}));
 lines.push(line('contingency','Contingency',money([build[0]*RATES.contingency[0],build[1]*RATES.contingency[1]]),`${RATES.contingency.map(v=>v*100).join('–')}% of construction and site work, typical for a custom build on your own lot; go higher on sloped lots.`,{group:'Design & contingency'}));
 if(program){
  if(Number.isFinite(program.land))lines.push(line('land','Land purchase',[Math.round(program.land),Math.round(program.land)],'Buyer-entered purchase price, shown to the nearest dollar; closing and financing not included.',{group:'Land'}));
  else lines.push(line('land','Land purchase',null,'Enter the lot price (or $0 if already owned) to compare against an all-in target.',{group:'Land'}));
 }
 if(h.bloom){
  const rows=bloomAllowances(h.bloom);
  if(rows)for(const r of rows)lines.push(line(r.id,r.label,r.range,r.basis,{group:'Bloom',source:r.source}));
  else lines.push(line('bloom','Bloom sculpture and installation',null,'Not priced: this sculpture is missing fabrication details.',{group:'Bloom'}));
 }
 const priced=lines.filter(l=>l.priced);
 const total={low:priced.reduce((a,l)=>a+l.low,0),high:priced.reduce((a,l)=>a+l.high,0)};
 total.likely=Math.round((total.low+total.high)/2);
 return {lines,total,houseTotal,unpriced:[...lines.filter(l=>!l.priced).map(l=>l.label),...lines.filter(l=>l.partial).map(l=>`${l.label} installation`)],excluded:[...(!program?['Land']:[]),...(program?['Closing and financing']:[]),'Electric & gas service','Survey & engineering','Tree work',h.kind==='hill'?'Landscaping outside the arrival court':'Landscaping','Furniture',...(h.bloom?['Bloom new power, trenching and engineered footing']:[]),...((h.features??[]).length?['Outdoor feature permits, barriers, specialty excavation & drainage']:[]),...(Object.keys(h.openingEdits??{}).length?['Window structural engineering and framing upgrades']:[])]};
}
