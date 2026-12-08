# 900 W Live Oak 3D — revision 2 (owner feedback, Dec 7 2026)

Owner: "This model is a pretty good start." Fix these, in priority order:

1. **Windows and doors: exact size and exact place.** Right now they are "pretty off". The AUTHORITY is the Floor Plan Graphics 2022 as-built plan (`source/*013877WithDimensions.dxf` and `source/*013877WithDimensions.pdf` / `app/fpg.png`), because that is what was actually built. Window and door symbols are drawn in the DXF linework: window = gap in the wall with thin parallel lines across it, door = gap with swing lines. Extract every opening per wall from the DXF, with its position and width in inches. Get sill and head heights from the 2013 elevations (`source/pages/plan_p12.png`, `plan_p13.png`), cross-checked against the photos. Where the permit plans and the FPG plan disagree, FPG wins. Where the photos show something both plans miss, use the photos.
   - From the photos: the courtyard side has wide black-framed multi-panel sliding glass doors under a white upper-story overhang. The living room has a dark fireplace/TV wall flanked by narrow vertical windows. The kitchen has a narrow horizontal window in the backsplash. The street side has a dark upper window band that wraps the corner, and narrow vertical windows in the pale blue-gray ground-floor wall. The primary bedroom has a black-framed slider facing a slatted privacy screen. The primary bath has a tall narrow frosted window. A glazed entry door is in the hall.
2. **Hole in the roof:** part of the house has an opening in the roof that should not be there. Close it: the roof must fully cover both stories' footprints, with the low carport roof separate.
3. **Driveway is in the wrong place.** Place it from the photos (`photos/mls/*`, notably 001_img4, 002_img6, wclUvyL98, zJWZzLhUI: the driveway enters the recessed carport at the right end of the long street façade), the site plan (`source/pages/plan_p09.png`, `source/*Pool Permit Drawings*.pdf` A100 site plan, which shows the driveway, utilities and setbacks), and aerial imagery.
4. **Carport utility wall:** the wall where the utilities are, in the carport, is right in the permit model but wrong against the photos and FPG plan. Match FPG + photos.
5. **Landscaping is wrong.** Remove the trees we invented. The ONLY big tree is in the NEIGHBOR'S yard; place it there from the aerial and photos. The yard is gravel with square pavers on the courtyard patio, a gray/dark privacy fence plus wood slat fence around the courtyard, and spiky plants. Match the photos.
6. **Add the neighbor's house** (dark-clad house next door, visible in 038_img39, 4lqKwViH_, wclUvyL98) as a simple massing block at roughly the right place and height.
7. **Add the power lines:** utility poles and overhead wires along the street(s), plus the diagonal guy wire seen in 003_img3, positioned from the photos and aerial.

## Sources you must use
- Photos: `photos/mls/*.jpg` (38 listing photos; contact sheets `photos/sheet0.jpg`, `photos/sheet1.jpg`).
- Aerial: download Esri World Imagery tiles around lat 30.246122, lon -97.761952 (zoom 19–20: `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}`), stitch them, and use the result for the driveway, the neighbor house, the tree, the poles and the house orientation. Lot: Lot 9 Blk 9 Bouldin South Extension, ~46.11' x 127.70', corner of W Live Oak St and Bouldin Ave, SF-3, front setback 25'.
- To LOOK at any image, run the vision helper (you cannot see images any other way):
  `cd ~/.hermes/hermes-agent && venv/bin/python -c "import asyncio;from tools.vision_tools import vision_analyze_tool;print(asyncio.run(vision_analyze_tool('<abs path>','<question>')))"` (one image per call; crop or zoom first for detail, e.g. with pillow).
- Existing code: `app/model.js`, `app/app.js`, `app/plan-data.js` (made by `app/derive_plan.py`), `app/NOTES.md`, QA in `app/qa/check.py`. Edit these; keep every v1 feature working.

## Done means
- `app/qa/check.py` still passes all checks with zero console errors.
- Add QA checks: roof has no hole (raycast down from above at a grid over both footprints, every hit lands on roof), an opening count per façade that matches your extracted schedule, and the driveway connects the street to the carport.
- Fresh screenshots in `app/qa/`: one from each street corner, matched as closely as you can to photos 001_img4, wclUvyL98 and 038_img39 (same viewpoint). Write `app/qa/compare.md` with a side-by-side description of each: what matches and what still differs.
- `app/NOTES.md` updated with the full opening schedule (wall, position, width, height, sill, source) and what's still approximate.
Do NOT publish or git push. Work only in this project folder. Disk is tight (~4 GB free): no big downloads.
