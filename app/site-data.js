// Coordinates in house feet: +X toward alley (~N30°E); +Z toward Bouldin.
// A100, 2013 p09, Esri z20 and listing-photo registration; not a survey.
export const siteLayout={
 lot:[[-27,-33],[100.7,-33],[93.85,12.61],[-33.85,12.61]],
 carport:{minX:59.75,maxX:82.25,minZ:-15.5,maxZ:2.5},
 driveway:{minX:59.75,maxX:82.25,streetZ:15,apronZ:11.6},
 neighbor:{x:5,z:-46.5,w:48,d:24,h:22},
 neighborTrees:[[-12,-41,33,17,965],[36,-43,34,18,1385],[101,-21,42,15,853],[119,-39,30,17,397]],
 // The photos constrain the span and the location of the visible guy anchor;
 // the aerial does not resolve pole bases. Both supports sit beyond the facade.
 poles:[[-64,21,32],[111,16.6,32]],
 guy:{pole:1,x:100,z:11.7}
};