// Survey/aerial orientation used by compass-language edits.
export const xBearingDeg=30;
// Coordinates in house feet: +X toward alley (~N30°E); +Z toward Bouldin.
// A100, 2013 p09, Esri z20 and listing-photo registration; not a survey.
export const siteLayout={
 lot:[[-27,-33],[100.7,-33],[93.85,12.61],[-33.85,12.61]],
 // Established modeled trunk datum; the name does not assert species.
 referenceTree:{label:'Bouldin foreground deciduous tree',at:[52,8.6],h:31,r:16,reference:true,lot:'own',src:'2013 site plan and listing-photo foreground tree registration'},
 carport:{minX:59.75,maxX:82.25,minZ:-15.5,maxZ:2.5},
 driveway:{minX:59.75,maxX:82.25,streetZ:15,apronZ:9.4},
 approach:{entryId:'F1-W04-241',floor:0,wall:4,arrival:'carport-house-edge',
  edgeOffset:.025,width:2.4,landingWidth:8,tread:1.05,minRisers:2,maxRisers:3,maxRise:.5,lip:.15,
  photoIds:['site_img6','site_img4','002_img6'],datum:'2013 permit: carport FF and ground FF',
  note:'Layout from photos; width and tread depth are preview estimates, not surveyed.'},
 mailboxYucca:{name:'Mailbox-corner yucca',src:'P01/P29 (independent); P02',x:-21.7,z:7.7,height:12,
  crowns:[[-2.4,7.3,.2,1],[.4,9.2,0,1],[2.8,6.4,.3,.8]]},
 neighbor:{x:5,z:-46.5,w:48,d:24,h:22},
 neighborTrees:[[-12,-41,33,17,965],[36,-43,34,18,1385],[101,-21,42,15,853],[119,-39,30,17,397]],
 // The photos constrain the span and the location of the visible guy anchor;
 // the aerial does not resolve pole bases. Both supports sit beyond the facade.
 poles:[[-64,21,32],[111,16.6,32]],
 guy:{pole:1,x:100,z:11.7}
};