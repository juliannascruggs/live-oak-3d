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
