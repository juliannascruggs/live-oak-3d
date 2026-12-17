# Design tool spec — Phase 2 (from VOICE-MEMO-2026-12-06.md, Julianna's words; read that file verbatim)

Owner go-ahead 2026-12-13: "lets get to the part where we build this out as a robust design tool per my spec ... in the 10+ minute voice memo."

## Rule zero
The tool works for ANY house the pipeline builds (pipeline/out/<house>/ → app/data/), not only Live Oak. No Live Oak constants in editor code (lot size, deck spot, tree spot come from house/site data). Live Oak is the test house.

## Requirements (memo timestamp → acceptance test)
D1 [4:29–5:22] Dead-easy website on desktop AND iPad (touch): move/rotate/delete things in 3D. Big touch targets, plain labels. Test: Playwright desktop + iPad viewport (1180×820, touch emulation) can select, drag, rotate, delete an object.
D2 [9:04–9:57, 4:24] "Tell Ace" box: plain-English design requests become edits, e.g. "entire flooring except the staircase in this material <link>", "all my cabinets 24 in deep, this color", "new countertops in <link>", "I want this oven <link>". Deterministic parser for common verbs/surfaces/dimensions/colors; anything it can't parse is queued (design-requests.json) for Ace, never silently dropped. Test: those 4 sentences produce the right edits.
D3 [3:48–4:24] Product links → true-scale materials. Paste a product page link (not just an image URL): fetch product image + stated size (tile/plank/slab dimensions) from the page; if the page has no size, ask once in the UI. Texture repeats at real size; a visible "check scale" overlay (ruler + one tile outlined with its inches) proves it. Test: a 12×24 tile shows exactly 2 tiles per 2 ft measured with the measure tool.
D4 [3:48, 9:35] Product links → objects at real size: appliances/fixtures/furniture from a link become a box/simple model at the product's W×D×H (from page specs), labeled, placeable, replacing an existing item ("instead of the one I have"). Test: an oven link with 30×24×28 in specs yields that bbox ±0.5 in, swapped into the existing oven spot.
D5 [0:38, 9:51] Cabinets & walls: edit cabinet runs (depth, height, color, finish) individually or all at once; change wall materials per room or everywhere. Test: "all cabinets 24 deep" changes every cabinet run's depth, counters follow.
D6 [9:29] Surface selection with exceptions: floors by room/floor/all, "except stairs" etc. Test: stairs keep their finish.
D7 [7:20–8:53] Roof deck: FLAT deck at a chosen height above the non-flat roof, decking material, railing around the roof edge, exterior stairs, outdoor kitchen, hot tub (flag "needs engineer check"), staging furniture. Test: deck corners equal height; deck stays above roof at every point.
D8 [7:07] Yard: landscaping, plants, fences planned relative to the big existing tree (tree from site data). Test: placed fence/plant distances to tree shown.
D9 [2:06] Realistic render with actual surroundings (neighbors/street/tree from site data and aerial). Test: render mode with soft shadows/sky; neighbors present.
D10 [10:06–10:15] Walk around inside when done; plus an automatic video tour (mp4) along a path through the rooms. Test: tour mp4 generated, non-empty, ≥20 s.
D11 [1:00, 5:04–5:58] Unreal: everything in the web tool translates to Unreal automatically (Ace drives it; she never learns Unreal). Export: glTF/GLB with real-world scale, named materials, product links in metadata + an Unreal import script (Python/Interchange) that builds the level. Blocker today: Unreal not installed and ~5 GB disk free (UE needs ~60 GB+). Name it; don't fake it.
D12 [5:44, 9:57] Feedback loop: she corrects in the web tool; changes save (local + JSON) and round-trip to Unreal export.
D13 [1:22–1:45] Ace leads: anything that needs her (install, a click) is one plain step.

## Out of scope now
Scanning (she said plans+photos suffice). Construction/permit accuracy of the deck (concept only; flag engineer).

## Phase 3 (owner, 2026-12-13 ~19:08) — direct manipulation + voice
D14 Surface selection: tap a surface on iPad / click or drag-lasso across surfaces with mouse; multi-select; selection highlighted; selection exposed as stable IDs. Test: drag across 3 floor tiles of different rooms selects exactly those surfaces.
D15 Geometry edits on a selection: delete geometry, add geometry (wall, opening, shelf, island, built-in, box at given size), split/extend. Undo/redo. Test: delete a partition, add a 36" opening, undo restores.
D16 Semantic labels: "this is <thing>" on a selection (marble island, window seat, beam, fireplace) → stored label + realism upgrade (proper material/shape preset, product match). Labels feed the training data (teach the pipeline what geometry is). Test: labeling a box "kitchen island" gives counter overhang + stone top.
D17 Voice: mic button in the tool; speech → text (browser speech recognition, fallback upload to Ace) → same parser as Tell Ace, applied to the current selection ("make this walnut", "delete this"). Test: recorded audio fixture "make this walnut" on a selected floor changes its finish.
D18 Unreal mirror: every edit (D14–D17 included) syncs to the Unreal level on her MacBook (stable IDs, idempotent), screenshot verified.

## R64 — direct editing replaces the old surface selection mode
- D19 Click or tap a visible object to select it; click sky to clear. Drag still operates the camera. Delete/Backspace removes the selection, arrows move it relative to the view (1 in, Shift 12 in), and Page Up/Down raises or lowers it. Touch controls provide arrows and Delete.
- D20 Double-click or double-tap selects a planar face rather than the whole object. Up/Right pushes it out, Down/Left pulls it in, with the same increments. Escape backs out from face to object to no selection. Touch has Push out and Pull in.
- D21 History records changes to the model and selection, not camera or file actions. Click or tap a step to undo or redo; new changes from an earlier point replace the later branch. Cmd/Ctrl-Z and Shift-Cmd/Ctrl-Z step backward and forward. Browser saves and JSON backups preserve History; Unreal receives the active model state only.
- Acceptance: `uv run --with playwright --with pillow python app/qa/select_history.py` drives actual Chromium mouse, keyboard and emulated iPad touch input, and checks the resulting geometry and History. `--record <directory>` captures the same desktop interaction; convert the Playwright WebM to H.264 MP4 for delivery. Face shopping/retexture is a later feature.

## R65–R67 — walkthrough, language edits, and cabinet fit
- D22 Walk always starts inside the main ground-floor entry regardless of orbit cutaway, at 5.5 ft eye height. Travel at 4 ft/s (Shift: 8), with wall sliding, touch steering, and a continuous stair route. Browser acceptance: `app/qa/walk_mode.py`.
- D23 Tell Ace applies a supported single-object command to live geometry, uses room and nearby geometry to narrow the target, and records a reversible History step. Ambiguous requests offer candidates; unsupported commands keep the text without queuing it. Browser acceptance: `app/qa/tell_ace_edits.py`.
- R67 Check final fixture footprints against exterior wall bands and the envelope before replacing generated editor data. Also check actual cabinet meshes in `app/qa/check.py`. A DXF symbol already gives its orientation; do not rotate its bounding box a second time. R68 supersedes the withdrawal: restore the requested built-in; move the desk inside instead.

- R68 acceptance: `app/qa/r68_clearance.py` checks complete interior object bounds and reproduces the protrusion; `app/qa/tell_ace_edits.py` checks spatial targeting, status, Undo and History with a stationary camera. A description without an edit verb may identify the object but must not edit it.

## (Superseded 2026-12-14 by Bloom, below) Anthesis — owner 2026-12-13 ~22:30, topic 3133
- D24 Placement: "Choose a wall" then one tap on any wall snaps the camera square to that wall. Test: camera looks along the wall normal (|dot| > .95).
- D25 Size: drag on the wall to draw width × height. Test: a real mouse drag gives a box whose W/H match the drag within 1 in.
- D26 Depth: after rotating the camera to a new angle, drag the glowing handle out from the wall to set depth. Test: real drag changes depth; typed inches also work.
- D27 Imagine: generated arrangements fill the box and never leave it; Next/Previous cycle ideas; More upright / More cascading; colour schemes; styles. Test: every mesh inside the box; Next changes geometry; Upright raises mean bloom height.
- D28 Lights: lit positions shown in the model (LED seats, stem channels, joints) for three realistic build systems; build sheet counts parts, LEDs, watts. Test: lights toggle hides/shows; sheet counts match plan.
- D29 Clear vs cloudy: per part-group toggles and tap a flower to flip it. Test: tap flips that flower only.
- D30 Build/repair: every stem split into printer-bed-length segments with keyed joints; each bloom is a replaceable module; GLB + build-sheet download. Learns from kept ideas (Keep biases later ideas). Test: segments ≤ 10 in; GLB downloads with transmission materials; reload restores the sculpture.

## Phase 4 — design → shop → estimate → photoreal walkable result (owner, 2026-12-14 ~00:10)
Her words: "design things, search for products apply products to the scene, including adding a wolf range, and removing cabinets, adding cabinets, adding wood floors with the correct texture taken from a real product, with pricing and square footage covered and a running spreadsheet of labor and material estimates, realistic rendered spaces that I can run around in in 3D on an iPad once exported back from whatever 3D engine ... send it to Unreal to render, then receive a model back that I can orbit or walk around in. with great lighting and proper yard trees, views etc."
Standing rules that apply: one feature at a time shown to her (R64); edits never move the camera (R68b); facts (price, size, coverage) come from the real product page with source + date (Universe Maker); anything that spends money or orders waits for her yes; no Live Oak constants.

- D31 Product search inside the tool. A "Shop" panel (and Tell Ace: "find me a 36 inch Wolf range", "white oak wide plank floors under $10/sq ft") searches real retailers, shows result cards (photo, name, brand, price, size, link, retailer, date checked). Tap a card to apply it to the current selection or place it. Test: query "Wolf 36 inch dual fuel range" returns ≥3 real cards with price + W×D×H from the page.
- D32 Appliances at true size. Placing/replacing an appliance uses the product's spec-sheet W×D×H, snaps into the cabinet run (cabinets on each side adjust: a 36" range in a 30" slot shortens the neighbor cabinet and says so), keeps clearance rules (range needs a hood note). Test: Wolf 36" range replaces the existing range; bbox matches spec ±0.5 in; neighbors adjust; counters follow.
- D33 Cabinets: remove and add. Select a cabinet → Delete; "Add cabinet" by run (base/upper/tall), width from standard sizes (9–48 in, 3 in steps), door style + finish from a product or color; counters extend/shrink with the run. Test: delete a base cabinet, add two 18" bases, counter length matches.
- D34 Real product floors. Pick a real wood floor product: tool fetches its photo(s), plank width/length, finish, price per sq ft or per box + box coverage; builds a tileable texture at true plank size (seams at real plank dimensions, staggered); applies to selected rooms; covers the area with waste factor (default 10%, herringbone 15%). Shows sq ft, boxes needed, material cost. Test: 7.5"×86" plank texture measures 7.5 in wide with the measure tool; room areas sum matches plan areas ±1%.
- D35 Running estimate spreadsheet. Every applied product/edit becomes a line: item, product link, quantity + unit (sq ft, ea, lf), unit price (source + date), material subtotal, labor (Austin unit labor rates table with source; e.g. hardwood install $/sq ft, cabinet install $/box, appliance install ea, demo $/sq ft), waste, tax, total. Live panel in the tool + Download .xlsx/.csv (and Google Sheet export later). Updates on every change and Undo. Test: add floor + range + 2 cabinets → 4+ lines, totals recompute on undo.
- D36 Send to render. One button sends the current design (geometry, products, materials, lighting choice, time of day) to the render engine (Unreal on her MacBook now; a cloud GPU later), with status. Test: round trip returns within N minutes with progress shown.
- D37 Receive a walkable photoreal model back. The engine bakes lighting (global illumination, soft shadows, sky, reflections) into the model and returns a light model the browser/iPad can orbit and walk around in at 60 fps (GLB with baked lightmaps, or Gaussian-splat capture of the rendered rooms; pick what runs well on iPad Safari). Opens in the same app ("Realistic" mode) with the same orbit/walk controls. Test: returned file < 150 MB, loads on iPad-size Chromium + WebKit, walk mode works, frame time logged.
- D38 Great lighting: daylight from the real sun angle for the address and chosen date/time, interior fill, lamp/fixture lights, exposure balanced so windows aren't blown out and no black horizon. Test: render histogram not clipped >2% at either end; horizon has sky.
- D39 Yard, trees and views: real trees from aerial/site data (species-appropriate models, correct positions/heights), neighbors' massing, street, and the view out each window (skyline/neighbors). Test: each site tree within 2 ft of its aerial position; window views not empty.
- D40 Save/share: the design with its estimate and the realistic model opens on her iPad from one stable link.

- D33a (owner): A click/tap selects one modeled cabinet module; deleting it removes its own worktop segment, not the rest of the run. Add one standard cabinet per click. Test with real desktop and touch inputs; camera unchanged.
- D35a (owner): Changes, not untouched fixtures, drive the running labor and materials sheet. Unknown prices stay unpriced. Test removal, two replacements, an edited unit price, History and spreadsheet readback.
- D38a: Bright, clean daylight in both engines, checked against fixed interior views. Smooth untextured patches must be bright without speckle; reject black atlases, and check glazing crops separately from whole-image clipping.
- D39a: Render snapshots carry photographed material maps and textured tree geometry without changing the editable scene or substituting for a chosen product. Verify texture channels and unchanged tree anchors in exported geometry. Label species and distant views unverified until confirmed from site evidence.

- D38b: Verify warm-neutral nominal whites, glazing detail, and no artificial wall seams in the kitchen, primary bedroom, and living room in both engines. Compare fixed camera views; a smooth-patch noise pass does not clear a seam elsewhere or a blown window.
- D39b: Use appropriately scaled photographed materials and trees with believable close silhouettes and ground contact without changing the editable model. Verify actual rendered assets, not just that texture files exist. Keep selected product finishes intact.
- D38c: Rebuild flat-wall bake charts without diagonal splits. Check fixed room views for the former diagonal luminance steps, a readable powered-off living-room screen, a lit primary bath, and less than 2% of Unreal interior pixels with a channel pinned at 255.
- D39c: Match the road's weathered gray without removing aggregate texture; retain the existing facade panel and siding layout. Compare the same street camera before and after, and report residual flatness separately from the geometry.
- D38d: Derive render-only trim from wall runs and openings; add small bevels and real-scale material microdetail without changing the editor or chosen finish. Check actual render exports, bake playback and neutral wall patches from fixed Unreal cameras.
- D39d: Soften direct daylight shadows without moving the sun or changing facade geometry. Compare fixed cameras and measure shadow edges separately from surface texture.
- D38e: No artificial door/window casing bands; verify hollow sink and tub, visible fittings and modeled light output in opt-in snapshots. Check mounting and keep fixture products/unsurveyed light locations provisional.
- D39e: Use scaled asphalt, curb concrete and grass detail on their existing surfaces; retain gravel on the documented lot and preserve the default editor.
- D38f: Seat render-only trim into adjoining solids without crossing openings. Compare wall/floor luminance on both stories; require soft daylight variation and view-dependent floor reflections restricted to the finished floor top.
- D39f: Weather the existing streets and soften curb edges at real scale without moving the curb or adding unsurveyed markings. Verify at both approach and street eye heights.
- D38g: In the opt-in bake, eliminate the vertical kitchen seam (fixed-view luminance dip ≤3/255), light the plan-identified hall locally (mean ≥60% of kitchen, no exposure boost), and confirm smooth daylight gradients on uninterrupted walls without flattening them.
- D39g: Compare the curb at matched street-eye height. Preserve the curb alignment and aggregate detail; only add site-supported features. Reject weathering that smears the road/curb edge.

## Bloom studio (owner, 2026-12-14 ~13:35–13:40, topic 3133) — supersedes D24–D30
- B1 Bloom tab: "Draw bloom box" → drag on any floor or wall to draw the footprint; a handle (or typed inches) sets the third dimension. Test: real drag on the floor and on a wall both give a box whose sizes match.
- B2 Box shows a purple outline; purple tint only on faces touching a floor/wall. Test: floor box tints its bottom face; a box against a wall tints that face too.
- B3 "Bloom it" frames the whole box in view. Test: all 8 corners project inside the viewport.
- B4 Genmoji-style strip: ideas generate one at a time with a fuzzy 3D preview, each adding a thumbnail; selecting one shows it in the room; generation stays ~3 ahead of the selection. Test: thumbnails appear sequentially; selecting thumbnail 2 swaps the model.
- B5 Per-bloom settings: palette, milky→clear fade position and fade length, light counter, more upright/cascading, style (5 styles in turn), size. Saved per thumbnail; switching away and back restores them. Test: edit idea 1, switch to 2 and back, values persist.
- B6 Paint-select flowers on the bloom: Shift adds, Cmd removes, Esc = whole bloom; touch uses New / Add / Remove mode buttons (Photoshop/Procreate iPad convention). Selected parts get a purple outline; the settings edit only the selection. Test: drag paints ≥2 flowers; Shift-drag adds; Cmd-drag removes; Esc clears.
- B7 Planter base: custom-sized to the bloom with shape, colour, height, width settings; printed; electronics go inside.
- B8 Generate model: zip of every printable piece (STL, mm), stem segments ≤10 in with printed socket/spigot joints and a wire channel, planter pieces, plus a build sheet with real parts links, quantities and power. Build sheet does not exist before this button. Test: zip has stem, head, leaf, planter files; every piece fits 254 mm; sheet lists LEDs = light counter.

## Cabinet studio + Wall finishes studio (owner, 2026-12-14 ~15:40, topic 3133)
- C1 Draw a cabinet section with a drag on any floor or along a wall; it fills with boxes immediately. Test: real drag → section with base+upper rows.
- C2 Only buyable sizes: every box is a listed IKEA SEKTION (or 27estore) row and every front a listed IKEA/Semihandmade row at that exact size; leftovers under 3 in are filler strips. Test: every BOM box/front has a SKU and price; filler < 3 in.
- C3 Valet trash defaults to Rev-A-Shelf 4WCSC (Woodworker Express). Test: trash insert present in the base row.
- C4 Natural language ("floor to ceiling pantry slab", "2 rows of shaker with drawers, extra deep") changes height/depth/rows/fronts; unknown words queue to Ace. Test: both sentences.
- C5 Tap a box to change width/front/insert; edits persist across reload. Test: real click + reload.
- C6 Front lines: IKEA ENKÖPING/AXSTAD (Shaker), VEDDINGE/VALLSTENA (slab), Semihandmade Supermatte (premium); custom colour/wood/plywood → made-to-size quote lines. Test: premium priced, "navy shaker" → custom.
- C7 "Make cabinet plan" downloads plan page + shopping list CSV + JSON with every box, front, drawer, insert, hinge, pull and link. Test: zip contents.
- Heights: counter / pantry / floor-to-ceiling. Depths: counter (24) / top-cabinet (15) / extra deep (24 boxes on a 6 in rail, 30 in top).
- W1 Double-tap/double-click a wall face opens the Wall finishes chat (Add walls adds more faces). W2 Say look + colours + budget → up to 6 real products with take-off quantity, material cost and installed range, best fit first; tap to preview on the wall. W3 "line of steel rods" → rod screen (quote). W4 DIY + budget prices materials only. W5 Esc closes. Unmatched requests queue to Ace for research.
- Data: app/data/cabinet-catalog.json, cabinet-hardware.json, wall-finishes.json (seen 2026-12-14); research notes in research/.

## Phase 5 — Address → scene (owner, Dec 14 2026 ~17:10; verbatim in PURPOSE.md)
- **S1 Scene selector** is the first screen: "New scene from address" + list of saved scenes by address (open, rename, delete). Each scene = one address folder with sources, generated model, edits, History.
- **S2 Topo:** first step loads real ground from the public lidar/elevation data on ArcGIS (Austin/TNRIS/USGS 3DEP lidar DEM services), clipped to the parcel + margin, as the site terrain.
- **S3 Site plan:** latest site plan from the Austin Build + Connect public portal; structures placed at their site-plan location on the parcel (registered to parcel lines/survey).
- **S4 Floor plans + elevations** from the latest permit documents; floor plan registered to the site-plan footprint; every level aligned vertically from elevation datums.
- **S5 Listing photos:** find the latest listing photos; add furniture, cabinets, window heights and finishes from them; every change source-tagged.
- **S6 Cameras:** solve the listing-photo camera inside the model; only verified matches are used for comparison (R72).
- **S7 Training routine:** self-argument loop (proposer vs. critic with the rule checker as judge) on site-plan placement, floor-plan placement, camera placement and photo verification, across many Austin addresses; scores logged, corrections become checks.
- **S8 Editable by anyone** with interior design ideas (existing design tools apply to every scene).
- **S9 Navigation (revised):** desktop Walk: two-finger trackpad look, click a clear floor to walk there, WASD/arrows; click other objects to select. Touch Walk: tap only selects, including floors. Left joystick moves; right pad looks. No canvas drag look, pinch movement, or stair buttons on touch. Touch Orbit is unchanged. Acceptance: `app/qa/unreal_navigation.py` drives desktop input and iPhone/iPad touch, checking both pads, selection without movement, and Orbit.
- **S1/S8 acceptance:** `app/qa/scene_selector.py` opens two saved houses, switches every visible design tab on the second house, and starts Bloom's draw tool. Also checks scene rename, confirmed delete and bookmarks; `--service` checks creating and opening a real permit preview from an address.

## Floor finishes (owner)
- **F1** Select room floors by click/tap, Shift/Add floors, room list, or whole story. Stairs are excluded. Highlight the selected surfaces and show plan-based area by room and in total.
- **F2** Describe the desired product and budget in Floor finishes or paste an exact product link. Dated, sourced offers with verified coverage and texture are applicable; live search fallbacks are references.
- **F3** Apply the product to selected floor tops without moving the camera or changing slab faces. Render world-scale repeats; label nominal tile sizes, variable-length plank assumptions, and cut-pattern previews.
- **F4** Show material-only takeoff with pattern waste and whole cases, respecting seller minimums. Use the same inputs in Estimate. Undo and History replay selections and edits; saved edits reload per scene. Acceptance: `app/qa/floor_studio.py`.

## Kitchen concepts assistant (owner, 2026-12-16, topic 3713; verbatim in PURPOSE.md)
- K1 Trend library: 12+ named kitchen concepts from the Dec 2026 deep dive (research/kitchen-2027/trends.json), each with sources, palette, materials by role, show-kitchen vs back-kitchen treatment, reference images, budget translation. Default = trend concepts; classic styles only when the user asks. Test: every concept has ≥2 fetched source URLs and ≥2 verified image URLs.
- K2 Concept cycler in the Cabinets tab: with no words it proposes trend concepts; with typed/voice words it ranks concepts to the description; thumbnails to cycle (Bloom-style); "Apply" sets fronts, counters, hardware, island material on the selected kitchen. Test: empty prompt → ≥4 concepts; "warm moody walnut and steel" → top concept contains walnut + steel; Apply changes fronts + counter in the scene and in the plan.
- K3 Materials database: broad catalog (trend fronts + existing white lines + counters/sinks), each row with supplier, exact size price, source URL, date seen. Trend rows used by default; others when asked by name/style. Test: every priced row has url + seen; no price without size.
- K4 Hardware auto-spec: every box/door/drawer in the plan gets hinges (count by door height), plates, slides (length by box depth), locking devices, soft-close, and Rev-A-Shelf inserts sized by opening, from the cheapest reliable authorized seller; IKEA boxes get IKEA hinges/drawers. Test: a 24" 3-drawer base + 15" door base + 18" trash base produce the exact SKU list with quantities and prices.
- K5 Designer discounts: trade programs list (research/kitchen-2027/trade-discounts.md) shown in the plan's shopping list per supplier ("trade price available: apply here").
- K6 Pick product → layout: choose a front line/box system and the run auto-fills at that line's real sizes using the scene's measured walls; tap to tweak. (Extends C1–C7.)
- K7 Accurate 3D: insert real vendor 3D models where the vendor publishes them and the license allows; otherwise build parametric meshes from exact catalog dimensions and profile (slab/shaker/fluted/framed glass, handle). Every module shows which it is. Test: bbox within 1/8 in of catalog size.
- K8 Weekly catalog refresh: script-only job re-checks every price/URL weekly, marks changed/dead rows, never invents prices; report to Ace Dev thread only on changes. Test: run on a fixture with one changed price → row updated + flagged.
- K9 Island sculpt: Draw island outline top-down (mouse/finger), tool offers 3–4 cleaned shapes to cycle (rounded rect, stadium, kidney, freeform smoothed), Tell Ace/voice modifies ("make the seating side curved, 10 ft, waterfall ends, 3 in marble"); outputs slab + overhang + cabinet fill with buildable boxes + checks (aisles 42/36 in, overhang support, slab seams). Test: a hand-drawn wobbly oval becomes a smooth stadium; phrase sets length/radius/seat count.
- K10 Assistant knowledge lives in a skill (kitchen design concepts) Ace uses in chat AND the in-app data, so the same trends/materials serve both.
