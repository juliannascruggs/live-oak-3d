# Revision 3: fix the photo mismatches

Revision 2 compared against the listing photos scored 5/10, 4/10 and 4/10. The side-by-side images are build/cmp1.jpg (001_img4 vs app/qa/001-img4-bouldin.png), build/cmp2.jpg (004_img1 corner) and build/cmp3.jpg (038_img39 courtyard). Fix EVERY mismatch below, then re-render the same three viewpoints, rebuild the side-by-sides and re-score each one with the vision helper. Repeat until every view scores at least 7/10. Ignore furniture, umbrellas, flags and signs, and fine siding texture.

Rules: the as-built Floor Plan Graphics DXF wins for opening positions and widths. The photos win for what is visibly there: wall finishes, glazing type, fences, plants, carport form. Do NOT invent things the photos contradict. Keep all QA in app/qa/check.py passing.

## cmp1 mismatches
- **Window count:** Both show three upstairs windows and one downstairs window. No clear count mismatch; branches obscure parts of the photo.
- **Upstairs windows:** The render’s windows are slightly shorter relative to the dark facade band. The left and right windows lack the prominent horizontal divisions visible in the photo.
- **Window positions:** The upstairs spacing is broadly similar within the dark band, but the render adds a large blank white block to its left that isn’t visible in the photo. The downstairs window stops higher above the base of the wall in the render.
- **Front door:** Both show one door, left of the downstairs window. The photo has a tall, dark-framed glazed door and a black entry step; the render has a plain light-colored door and no matching step.
- **Driveway:** The photo has dark paving with two pale gravel strips, a broad concrete apron, and a curved gravel-yard edge. The render shows a partial dark drive with thin white markings and a straight frontage edge.
- **Carport:** The photo shows the full canopy, exposed underside framing, and two supports, including a broad outer pier. The render’s canopy is cropped at the right edge; only one slim support is visible, with no matching underside framing.
- **Trees and yard:** The large foreground tree and the trees behind the house are missing. A pale, flat frontage with sparse tufts replaces the orange gravel yard.
- **Fences:** The render includes a horizontal slat screen, but it appears nearly black and extends out of frame. The photo’s brown screen has a visible end, with chain-link fencing farther right that isn’t shown in the render.
- **Neighbor house:** The neighboring building visible through and beyond the carport is missing from the render.
- **Power lines:** The photo’s lines cross the sky without foreground poles blocking the facade. The render adds two prominent poles and a diagonal guy wire, and the overhead lines angle sharply at the taller pole.
- **Roof and gaps:** The render adds a narrow light, vent-like strip below the upper roof edge. Its carport roof also sits lower, leaving a visible step below the main fascia where the photo shows a nearly continuous horizontal roofline.
- **Facade finish:** The render flattens the photo’s dark horizontal cladding and blue-green block joints, and omits the visible wall lights and dark base trim.

**Match score: 5/10**
## cmp2 mismatches
- **Upper front window:** One opening in both, but the render makes it narrower and omits the photo’s two-pane split.
- **Upper side windows:** Two in both, but the render’s are shorter and lack the horizontal divisions visible in the photo.
- **Ground-floor front glazing:** The photo shows a broad, dark, recessed glazed bank beneath the overhang. The render replaces it with five narrow, evenly spaced glazed panels set into a flat white wall.
- **Ground-floor side door:** The render shows a plain door in an exposed blue-gray wall. The corresponding area in the photo is largely hidden by plants, so the door count and position can’t be verified.
- **Upper facade:** The render adds a brown panel around the front window where the photo is white. Its long side panel is flatter and lighter than the photo’s recessed dark cladding.
- **Driveway:** The photo shows a narrow paved drive beside a broad gravel corner yard. The render shows a dark paved strip and pale, mostly bare ground instead.
- **Carport:** The photo has a substantial flat canopy and a deep, dark side wall. The render reduces it to a thin canopy on slender posts, with the side left open.
- **Trees and plants:** The render omits the large spiky plants at the corner, the mature tree above the roof, and the tall tree by the carport. It adds a rounded green tree at the left.
- **Fences:** The render uses solid black panels instead of gray horizontal slats in black frames. It omits the white masonry section with the mailbox and house number, the fence return along the side yard, and the fencing behind the carport.
- **Neighbor house:** The render simplifies it to a brown-over-white block and omits the large pale inset, narrow stacked windows, and horizontal lower siding.
- **Power lines:** The render adds prominent overhead wires and several wooden poles. None are visible overhead in the photo; only a yellow guy wire appears at the far right.
- **Roof gaps:** The render shows thin, broken seams along the upper roof edges. The photo’s white fascia is continuous, with no comparable gaps visible.
- **Other missing details:** The render omits the patio umbrella, flag, street and stop signs, fire hydrant, and visible crosswalk markings.

**Match score: 4/10**
## cmp3 mismatches
- **Ground-floor window:** The render adds a tall, narrow standalone window to the left of the sliders. That wall is solid in the photo.
- **Sliding doors:** The render’s four glazed panels are taller and sit farther right along the visible wall. The photo’s panels start next to the gray wall and sit beneath a deep overhang.
- **Upper window:** The photo shows a fully visible two-pane window on the left side of the white upper block. The render shows a larger, partly cropped opening in a brown upper wall.
- **Side windows:** The photo shows a row of recessed upper side windows and blue-tinted ground-floor glazing on the right. Neither is visible in the render; the tighter crop prevents a full opening count.
- **Roof and overhangs:** The photo shows a projecting white upper box, a dark gap beneath it, and a slim canopy over the right-side glazing. The render has a broad, flat white band above the doors and does not reproduce those visible recesses. Its roofline is cropped.
- **Driveway and paving:** No driveway is visible in either view. The photo has a rectangular slab patio surrounded by gravel, with stepping stones on the left; the render shows pale paving across the foreground and along the left side.
- **Carport:** No identifiable carport is visible in either view.
- **Trees and plants:** The render substitutes a large rounded tree for the photo’s spiky plants and irregular background trees. The right-hand spiky plant is not visible in the render.
- **Fences:** Both show a brown horizontal-slat fence on the left, but the render omits the visible gray paneled fence and string lights on the right.
- **Neighbor house:** The render reduces the left neighbor to a brown wall with a dark window. The photo shows a projecting dark upper box over white siding, plus a low metal roof farther left.
- **Power lines:** No clear power lines are visible in either view. The photo’s flagpole is not visible in the render.
- **Patio furnishings:** The render omits the umbrella, dining set, sofa, and planters.

**Match score: 4/10**
Also: check the poles and lines against the aerial and the photos. In 001_img4 the lines cross the sky but no pole stands in front of the facade. Place the poles where the photos and aerial show them, not in front of the house. Keep the yellow-sleeved guy wire. The yard surface is ORANGE/tan decomposed granite gravel, not pale. The trees behind the house and the tall tree by the carport in the photos belong to NEIGHBORS: model them on the neighbor lots, and remove the rounded tree that doesn't match. The carport canopy is substantial and flush with the main fascia line, with a broad outer pier and a dark side wall. The front (Live Oak end) ground floor is a broad dark recessed glazed bank under the overhang. Make the upper white box project with a dark recess beneath it. Upper windows have two panes with horizontal divisions. The entry is a tall dark-framed glazed door with a black step. The white masonry fence section has the mailbox and house number.
