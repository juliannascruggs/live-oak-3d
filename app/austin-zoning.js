// Standard one-unit studies only. Section references apply to every value in the row.
const host='https://maps.austintexas.gov/arcgis/rest/services/Shared';
export const zoningLayer=`${host}/Zoning_1/MapServer/0`;
export const residentialLayer=`${host}/Zoning_2/MapServer/22`;
export const cityRules='https://www.austintexas.gov/planning/zoning-resources-site-regulations';
export const baseCode='https://austin-tx.elaws.us/code/ldc_title25_ch25-2_subchc_art2_div1_sec25-2-492';
export const residentialCode='https://library.municode.com/tx/austin/codes/land_development_code?nodeId=TIT25LADE_CH25-2ZO_SUBCHAPTER_FREDECOST';
export const DISTRICTS=Object.fromEntries([
 ['SF-1',10000,.35,.40],['SF-2',5750,.40,.45],['SF-3',5750,.40,.45],['SF-6',5750,.40,.55],
].map(([district,minLot,coverage,impervious])=>[district,{minLot,coverage,impervious,front:25,side:5,street:15,rear:10,height:35,source:baseCode}]));
export function zoningRules(zones,inside,area){
 const codes=[...new Set(zones.map(z=>z.ZONING_ZTYPE))];
 const district=codes.join(' / ');
 const base=district.match(/^(SF-[1236])(?:-NP)?$/)?.[1];
 if(codes.length!==1||!DISTRICTS[base]||!zones.every(z=>z.ZONING_BASE===base||z.ZONING_BASE==='SF'))return {status:'unsupported',district};
 const row=DISTRICTS[base];
 if(!Number.isFinite(area)||area<row.minLot)return {status:'small-lot',district,minLot:row.minLot};
 return {status:'mapped',district,inside,...row,height:inside?32:row.height,gross:inside?Math.max(2300,area*.4):null,checked:new Date().toISOString().slice(0,10)};
}
async function query(layer, params, signal){
 const r=await fetch(`${layer}/query?${new URLSearchParams({f:'json',where:'1=1',inSR:2277,spatialRel:'esriSpatialRelIntersects',returnGeometry:'false',...params})}`,{signal,credentials:'omit'});
 if(!r.ok)throw Error('City map offline');
 const d=await r.json();if(!Array.isArray(d.features)||d.exceededTransferLimit)throw Error('Incomplete City map response');
 return d.features;
}
export async function lookupZoning(site, signal=AbortSignal.timeout(9000)){
 const frame=site.context?.frame, origin=frame?.origin_xy;
 if(frame?.epsg!==2277||origin?.length!==2||!origin.every(Number.isFinite)||site.lot.length>150)return {status:'unavailable'};
 // A 0.4 ft inward offset toward the ring mean avoids counting zoning polygons
 // that only touch the shared boundary within the precision of mapped data.
 const ring=site.lot.slice();if(ring[0].every((v,i)=>v===ring.at(-1)[i]))ring.pop();
 const mean=ring.reduce((m,p)=>m.map((v,i)=>v+p[i]/ring.length),[0,0]);
 const points=ring.map(p=>{const d=Math.hypot(p[0]-mean[0],p[1]-mean[1]);return p.map((v,i)=>Number((origin[i]+v+(mean[i]-v)*Math.min(.02,.4/(d||1))).toFixed(3)));});
 let signed=0;points.forEach(([x,y],i)=>{const [a,b]=points[(i+1)%points.length];signed+=(x-origin[0])*(b-origin[1])-(a-origin[0])*(y-origin[1]);});
 if(signed>0)points.reverse();points.push(points[0]);
 const geometry={geometryType:'esriGeometryPolygon',geometry:JSON.stringify({rings:[points]})};
 try{
  const [zones,f]=await Promise.all([
   query(zoningLayer,{...geometry,outFields:'ZONING_BASE,ZONING_ZTYPE'},signal),
   query(residentialLayer,{...geometry,outFields:'OBJECTID'},signal),
  ]);
  return zoningRules(zones.map(z=>z.attributes??{}),f.length>0,site.lot_area_sqft);
 }catch{return {status:'unavailable'};}
}
export function zoningText(r){
 if(!r||r.status==='unavailable')return 'City zoning could not be checked. The existing concept tool is available as an illustration only.';
 if(r.status==='small-lot')return `City of Austin zoning: ${r.district}. Below the ${r.minLot.toLocaleString()} sq ft standard lot size; small-lot and legal-lot rules need review.`;
 if(r.status!=='mapped')return `${r.district?`City of Austin zoning: ${r.district}.`:'No City zoning district returned.'} Zoning-based proposals aren’t available for this parcel.`;
 return `City of Austin zoning: ${r.district} · ${r.front} ft front / ${r.side} ft interior side / ${r.street} ft street side / ${r.rear} ft rear · ${r.height} ft height screen · ${100*r.coverage}% building / ${Math.round(100*r.impervious)}% impervious${r.gross?` · ${Math.floor(r.gross).toLocaleString()} sq ft gross floor area screen (Subchapter F)`:''}.`;
}
