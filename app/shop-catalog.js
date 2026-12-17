// Dated public product records: prices are snapshots, not quotes or stock checks.
const wolf = 'https://www.subzero-wolf.com';
const hd = 'https://www.homedepot.com/p/';
const media = 'https://media.superarbor.io/files/';
const checked_at = '2026-12-14';
const range = (id, name, suffix, product, image, price, retailerUrl) => ({
 id, kind:'range', name:`36″ Dual Fuel Range · ${name}`, brand:'Wolf', retailer:'Wolf', price, currency:'USD', unit:'ea', priceKind:'MSRP', checked_at,
 w:35.875,d:29.5,h:36.5,opening:36, burners:id==='DF36650/S/P'?6:4,
 url:`${wolf}/wolf/ranges/dual-fuel/36-inch-dual-fuel-range-${suffix}`,
 specUrl:`${wolf}/products/assets/wolf/dual-fuel-ranges/qr-sheets/df36/wolf-qr-sheet-${id.split('/')[0].toLowerCase()}.pdf`, retailerUrl,
 images:[...(id==='DF36650/S/P'?['https://content.abt.com/media/images/products/BDP_Images/wolf-36-stainless-steel-dual-fuel-range-6-burners-DF36650SP.jpg']:[]),`${wolf}/products/${product}/media_${image}.avif?width=400&format=pjpg&optimize=medium`]
});
const floor = (id,name,slug,price,casePrice,coverage,cardImage,grainImage,source) => ({
 id,kind:'floor',name,brand:'MSI',retailer:'The Home Depot',price,currency:'USD',unit:'sq ft',casePrice,coverage,checked_at,
 w:7.48,l:74.8,h:.5,variableLength:true,finish:'Prefinished engineered white oak',url:hd+slug,images:[media+cardImage],grainImage:media+grainImage,imageSource:`https://superarbor.io/products/${source}`
});
const graphiteImage='https://flooringmarket.com/cdn/shop/files/graphite-dimensions-porcelain_d92f404f-6eb2-4870-951c-59203f87279d.jpg?v=1761681637&width=768';
const perimeterImage='https://i8.amplience.net/i/flooranddecor/101019073_perimeter-gray-polished-porcelain-tile_1?fmt=jpg&w=768';
const counter=(id,brand,name,url,color,rest={})=>({id,kind:'counter',brand,name,url,color,retailer:brand,checked_at:'2026-12-17',unit:'sq ft',...rest});
export const products = [
 counter('50395004','IKEA','KASKER White Quartz','https://www.ikea.com/us/en/p/kasker-custom-countertop-white-quartz-50395004/','#f4f1e8',{price:75,installed:true,minLength:7.875,minDepth:3.875,maxLength:118,maxDepth:53.875}),
 counter('40529419','IKEA','KASKER Concrete-Effect Quartz','https://www.ikea.com/us/en/p/kasker-custom-countertop-matt-light-gray-concrete-effect-quartz-40529419/','#aaa49a',{price:69,installed:true,minLength:7.875,minDepth:3.875,maxLength:118,maxDepth:53.875}),
 counter('RSL-TAJMAHAL-3CM','MSI','Taj Mahal Quartzite · Polished 3 cm','https://www.msisurfaces.com/quartzite/taj-mahal/','#cab294'),
 counter('RSL-CARWHT-3CM','MSI','Carrara White Marble · Polished 3 cm','https://www.msisurfaces.com/marble/carrara-white/','#dededa'),
 counter('1525HDRW-74','Hardwood Reflections','Solid Hevea Butcher Block','https://www.homedepot.com/p/HARDWOOD-REFLECTIONS-6-ft-L-x-25-in-D-Unfinished-Hevea-Solid-Wood-Butcher-Block-Countertop-with-Square-Edge-1525HDRW-74/314316969','#b79062',{retailer:'The Home Depot',price:193.03,unit:'ea',maxLength:74,maxDepth:25}),
 range('DF36650/S/P','6 Burners','6-burners','36-dual-fuel-range-6-burners-5610650-0d4a15e3f36c8ad0ab4d11f05f4ed9ef','18654a2ec2ba2930c2c27dac1bb82ba6855be6f6d',12940,'https://www.abt.com/p/157056.html'),
 range('DF36450G/S/P','Infrared Griddle','4-burners-infrared-griddle','36-dual-fuel-range-4-burners-and-infrared-griddle-5610652-0dd0c6cdc9c926436df0306ab2bbf83e','1210c0a826963c0b8324a4fe723c3b8b07ab28a65',13995,'https://www.abt.com/p/157058.html'),
 range('DF36450C/S/P','Infrared Charbroiler','4-burners-infrared-charbroiler','36-dual-fuel-range-4-burners-and-infrared-charbroiler-5610654-0bc6c345109ee0097346d5c85af824e4','10ec3369ce77b875c3ebd6e4f0868ecd910703f2b',13995,'https://www.abt.com/p/157060.html'),
 floor('HD-LWD7575-003','XL Lyon Valley White Oak','MSI-XL-Lyon-Valley-White-Oak-1-2-in-T-x-7-48-in-W-Tongue-and-Groove-Engineered-Hardwood-Flooring-35-34-sq-ft-case-HD-LWD7575-003/325388992',4.99,176.36,35.343,'lyon-valley-msi-engineered-hardwood-hd-lwd7575-003-64_1000_4d04c025-5e4f-4a1d-9241-fe375714d058.jpg','lyon-valley-msi-engineered-hardwood-hd-lwd7575-003-c3_1000_b101c01c-f27e-4c91-8eec-2fbfafdcd72c.jpg','msi-lyon-valley-white-oak-xl-1-2-in-t-x-7-48-in-w-tongue-and-groove-engineered-hardwood-flooring-35-34-sq-ft-case'),
 floor('HD-LWD7575-004','XL Beverly Mill White Oak','MSI-XL-Beverly-Mill-White-Oak-1-2-in-T-x-7-48-in-W-Tongue-and-Groove-Engineered-Hardwood-Flooring-34-97-sq-ft-case-HD-LWD7575-004/325388993',5.34,186.66,34.974,'beverly-mill-msi-engineered-hardwood-hd-lwd7575-004-64_1000_5fc95a70-0e1e-46e5-bd39-c51c41b87611.jpg','beverly-mill-msi-engineered-hardwood-hd-lwd7575-004-c3_1000_ca0189a2-d814-4339-b4f8-6428354f36f3.jpg','msi-beverly-mill-white-oak-xl-1-2-in-t-x-7-48-in-w-tongue-and-groove-engineered-hardwood-flooring-34-97-sq-ft-case'),
 {id:'NDIMGRA1224',kind:'floor',tile:true,name:'Dimensions Graphite Matte Porcelain',brand:'MSI',retailer:'Flooring Market',
  url:'https://flooringmarket.com/products/dimensions-porcelain-tile-collection-graphite-12x24',checked_at,
  w:12,l:24,h:.38,nominal:true,finish:'Concrete-look matte porcelain',unit:'sq ft',price:4.09,casePrice:65.44,coverage:16,minCases:13,
  images:[graphiteImage],grainImage:graphiteImage,grainCrop:[.35,.35,.3,.3]},
 {id:'101019073',kind:'floor',tile:true,polished:true,name:'Perimeter Gray Polished Porcelain',brand:'Pianetto',retailer:'Floor & Decor · Omaha price snapshot',
  url:'https://www.flooranddecor.com/porcelain-tile/perimeter-gray-polished-porcelain-tile-101019073.html',checked_at,
  w:23.5,l:47.3,h:9/25.4,grout:.125,finish:'Polished concrete-look porcelain',unit:'sq ft',price:3.18,casePrice:49.28,coverage:15.5,
  images:[perimeterImage],grainImage:perimeterImage,grainCrop:[.29,.32,.42,.36]}

];
export const shopProduct = id => products.find(p=>p.id===id);
export function catalogSearch(query,{kind}={}){
 const pool=kind?products.filter(p=>p.kind===kind):products;
 const urlKey=s=>{try{const u=new URL(s);return `${u.hostname.replace(/^www\./,'')}${u.pathname.replace(/\/{2,}/g,'/').replace(/\/$/,'')}`;}catch{return null;}};
 const url=urlKey(query);if(url)return pool.filter(p=>[p.url,p.retailerUrl].some(s=>urlKey(s)===url)||(/home.?depot/i.test(url)&&p.kind==='floor'&&url.split('/').at(-1)===p.url.split('/').at(-1)));
 const sku=query.toUpperCase().replace(/[^A-Z0-9]/g,'');
 const exact=pool.filter(p=>p.id.replace(/[^A-Z0-9]/g,'')===sku);if(exact.length)return exact;
 query=query.toLowerCase();
 const size=kind==='floor'?query.match(/\b(\d+(?:\.\d+)?)\s*[- ]?\s*(?:inches|inch|in\b|[″"])/):null;
 if(size)query=query.replace(size[0],'');
 const budget=query.match(/\b(under|below|up to|max)\s*\$\s*([\d,.]+)/i);
 const terms=query.toLowerCase().replace(/\b(under|below|up to|max)\s*\$\s*[\d,.]+(?:\s*(?:\/|per)\s*(?:sq\.?\s*ft\.?|square foot|box|case|each))?/g,'').match(/[a-z0-9]+/g)||[];
 const meaningful=terms.filter(x=>!['add','find','search','shop','buy','i','want','me','a','the','for','an','please','in','inch','inches','show','some','need','with','and','looking','like','would','can','you','layout','options','it','format','look'].includes(x));
 return pool.filter(p=>{
  const text=`${p.name} ${p.brand} ${p.id} ${p.retailer} ${p.kind==='floor'?(p.tile?'floor floors flooring large format porcelain tile concrete look gray grey concrete-look':'floor floors flooring wood hardwood engineered wide plank planks european oak light natural') :p.kind==='counter'?'counter counters countertop countertops worktop':p.unit} ${p.finish??''}`.toLowerCase().match(/[a-z0-9]+/g)||[];
  const limit=budget?Number(budget[2].replaceAll(',','')):Infinity;
  const price=/\b(?:per\s+|\/)(?:\s*)(?:box|case)\b/i.test(query)?p.casePrice:p.price;
  return (!size||Math.abs(p.w-Number(size[1]))<.5)&&meaningful.every(x=>text.includes(x))&&(!budget|| (budget?.[1]==='under'||budget?.[1]==='below'?price<limit:price<=limit));
 });
}
