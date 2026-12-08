# 900 W Live Oak — 3D design tool, version 1

## Who it is for
Julianna (owner, former video-game designer) wants to redesign her house at 900 W Live Oak St, Austin. She wants an EASY web tool (works on desktop + iPad, touch friendly) to see the house in 3D at true scale and change it, instead of learning Unreal. Later, the same model gets exported into Unreal Engine for walkthroughs, so keep a clean scene graph and add a "Download model (.glb)" button (three.js GLTFExporter) now.

## Source material (all in ./source and ./app)
- `source/1KeRkBUnF0drMI3YT8sqQLYN-9PkYbWSV_013877WithDimensions.dxf`: Floor Plan Graphics 2022 as-built measured plan, LINE + TEXT entities only, layer 0. Two floors side by side on one sheet: ground floor at lower-left (overall 59'9" along bottom, main depth 22'9", right part depth 15'6"), upper floor at upper-right (overall 62'5", depth 19'11" left / 16'6" right). Dimension TEXT strings like `59'9` sit next to dimension lines — use them to derive the drawing-units-to-feet scale (check it against several dimensions, report the error). Render `app/dxf.png` exists as a preview.
- `app/fpg.png`: raster of that same plan with dimensions.
- `source/pages/plan_p10.png` (1st floor) and `plan_p11.png` (2nd floor): 2013 architect permit plans (Burton Baldridge). `plan_p12.png` east+south elevations, `plan_p13.png` west+north elevations, `plan_p17.png` roof framing, `plan_p09.png` site plan. Look at these images to place windows/doors and the carport.
- Facts from the 2013 elevations: two stories, flat roof behind parapet. First floor FF to ceiling 10'-0", ceiling to 2nd FF 1'-10" (floor-to-floor 11'-10"), 2nd floor ceiling 9'-4", ceiling to top of parapet 1'-10" (FF1 to top of parapet 23'-0"). Attached one-story open carport, floor 2'-0" below first floor, masonry pier at outer end. Small masonry rooftop projection above the parapet. Lot ~46'x127.7', front setback 25', SF-3. House is on a corner (Live Oak St front, Bouldin Ave side). Owner says the roof is NOT flat (slight drainage slope behind parapet) but any deck she adds must be FLAT.

## What to build (static site, no build step, no server)
`app/index.html` + `app/app.js` (+ css), three.js from a CDN via importmap (unpkg/jsdelivr). Must open from GitHub Pages.
1. Real walls extruded from the DXF geometry (both floors stacked at the correct heights, aligned to each other using the stair location and outer walls), floor slabs, roof slab with parapet, carport. Wall thickness ~0.5 ft. Window/door openings where the plans show them (approximate is OK, mark it in a notes list).
2. Units are FEET everywhere in the UI, with a scale-checked measuring tool: tap two points, shows distance in ft-in.
3. Camera modes: orbit (default), walk mode (first person at 5'6" eye height, WASD/arrow keys on desktop, on-screen joystick on touch), and a floor toggle (show ground only / both / hide roof) so she can see inside.
4. Materials panel: pick a surface group (all floors except stairs, kitchen counters, cabinets, exterior walls, interior walls, roof deck) and apply a material. Materials are tileable textures with a REAL-WORLD tile size in inches (e.g. a 12x24 tile or 7" wide plank) so the texture is to scale; user can paste an image URL of a product + enter its real size. Include a handful of built-in procedural defaults (oak plank, white oak, concrete, terrazzo, marble, black steel) generated with canvas so nothing depends on external images.
5. Objects: add simple parametric boxes for cabinets (width/depth/height in inches, color), island, appliance placeholder boxes with a label (e.g. "Oven 30in"), furniture blocks; select, move (drag on floor plane), rotate 90°, delete. Snap to 1 inch.
6. Roof deck builder: add a FLAT deck platform on the roof at a chosen height above the roof surface (default 12 in), with decking material, 42" railing around the edge (glass or cable or steel), an exterior stair object, an outdoor-kitchen block and a hot-tub object (8'x8'x36") — all movable.
7. Yard: lot boundary 46'x127.7' with grass, ability to place trees (one large existing live oak — make a big tree object she can position), plants, and fence runs.
8. Save/load the whole design to localStorage and to a downloadable JSON file; import JSON.
9. "Download model (.glb)" for Unreal.
10. Clean, calm UI; large touch targets; no jargon in labels (e.g. "Walk around", "Measure", "Materials", "Add", "Roof deck", "Yard").

## Done means
- Run a headless Playwright check (uv run --with playwright python; chromium is installed under ~/Library/Caches/ms-playwright) that loads app/index.html over a local http server, finds zero console errors, switches to walk mode, applies a material, adds a cabinet, adds the roof deck, measures the 59'9" ground floor front wall and confirms within 6 inches, exports glb (non-empty). Save screenshots to app/qa/ (overview orbit, interior walk view, roof deck view).
- Write app/NOTES.md: scale derivation, what is exact vs approximate (windows), known gaps.
Do NOT publish anywhere, do not git push. Work only inside this folder.
