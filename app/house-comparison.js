import {lookAllowance} from './match-look.js';
// Scenario allowances within the published Austin builder bands, not quotes.
// Roof and covered entry premiums are allowances, not measured subcontractor bids.
const scenarios={
 hill:{rate:[370,435],porch:[55,75],roof:[8000,12000]},
 stack:{rate:[340,410],roof:[5000,8000]},
 court:{rate:[370,435],roof:[8000,12000]},
 porch:{rate:[315,375],porch:[55,75],roof:[3000,5000]},
 'kinney-split':{rate:[350,420],porch:[55,75],roof:[6000,9000]},
};
export function houseCost(h){
 const s=scenarios[h.kind];
 const covered=h.kind==='hill'?h.courtWidth*h.courtDepth+h.w*h.sx*.26*h.courtDepth*.33:h.kind==='porch'?h.w*h.sx*(h.porchDepth??9*h.sy):h.kind==='kinney-split'?(h.w-h.streetRoomWidth)*(h.landing.end-h.landing.start):0;
 const roofAllowance=h.flatRoof?s.roof.map(v=>Math.round(v*.55)):s.roof;
 const look=lookAllowance(h);
 const finish=h.finish==='premium'?1.18:h.finish==='simple'?.94:1;
 const rate=s.rate.map(v=>Math.round(v*finish));
 const at=i=>look[i]+h.sqft*rate[i]+covered*(s.porch?.[i]??0)+roofAllowance[i]+(h.garage?[24000,35000][i]:0);
 return {range:[Math.floor(at(0)/5000)*5000,Math.ceil(at(1)/5000)*5000],rate,covered,...(h.flatRoof?{roofAllowance}:{})};
}
const outdoor={hill:'Two offset wings frame a shaded arrival court.',stack:'Two stories put more living space on a smaller footprint.',court:'Two wings shelter a garden court.',porch:'Covered porch faces the street.','kinney-split':'Sheltered entry porch; outdoor space follows the slope.'};
export function houseTradeoffs(h,site,hasPrivacyWindows){
 const side={front:'street',back:'rear',left:'left',right:'right'}[h.response.privacy];
 const grade=h.grade.map(p=>p[2]);
 const delta=Math.max(...grade)-Math.min(...grade);
 return [
  hasPrivacyWindows&&side?`High windows on the ${side} side face a mapped neighbor (viewed from the street).`:'No high windows added for a mapped neighbor.',
  `${outdoor[h.kind]} About ${Math.round(site.lot_area_sqft*(1-h.coverage)/100)*100>=100?new Intl.NumberFormat('en-US').format(Math.round(site.lot_area_sqft*(1-h.coverage)/100)*100):'under 100'} sq ft outside the footprint.`,
  h.inside?`${h.inside.steps.length} steps inside to follow the slope.`:`About ${Math.round(delta)} ft of ground change across the house footprint.`,
 ];
}
