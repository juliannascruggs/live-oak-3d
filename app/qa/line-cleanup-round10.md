# Baked daylight line triage — round 10

`build/baked/round10/trace/rays.json` records source-object hits, baked triangle/UV, and pixel luminance at three stations across every original candidate. IDs below are 1-based row numbers in that file. The fixed kitchen measurement is additional to the original 24. A track is not necessarily a separate defect: the detector can follow different pieces of one projected edge, and visibility through transparent surfaces complicates the normal pass.

| IDs | Count | Physical source and disposition |
|---|---:|---|
| 1–7, 10–11, 13, 15–17 | 13 | Three real window stiles (Vertical frame 3 / 21 / 45). The center rays land on dark frame faces (some atlas samples are black), not on wall plaster. Kept frame geometry. Removing the frames from the shared bake atlas did not reliably improve the result; investigate face-level lighting/coverage without flattening the original finish. |
| 8–9, 12, 14 | 4 | Black fence frame behind the kitchen glazing. The first hit stays on the same transparent pane; the next opaque hit changes from fence board to fence frame at the dip. Kept. |
| 18 | 1 | Upper bath partition junction (69E and 9E5). The center ray hits the narrow 9E5 return at x=39.25 ft and samples near-black baked texels. Geometry and bake contribution not yet isolated; do not move either plan wall based on this alone. |
| 19–20 | 2 | View through shower glass: first hit remains on the glass; the second hit moves from partition 77A to partition 650 and then to the adjoining door at the stripe. Kept glass and the opening; no evidence the stripe is painted on the glass. |
| 21–24 | 4 | Grazing sightline between opaque leaves 8AA8AC and 7B67B8, against partition 7E4. The sampled leaf surfaces are nearly black in the baked atlas. Separate material playback brightened the leaf but regressed the whole-house scan; separate door atlases did not clear the key dark band and regressed the targeted views. Neither change kept. |
| 25 | +1 | Fixed kitchen: the old stripe station lands on one continuous plaster face (Inside finish 24, same baked triangle across the sampled center). The deep straight stripe was removed by the earlier lining miter; no discrete trough at the sampled midpoint in the matched baseline. No further mesh edit justified. |

## Matched re-renders

- Historical WebKit report: round 10, 24 unexplained tracks across 110 views (27 rooms plus 2 fixed views).
- Local full-resolution Cycles bake, 24 samples, unchanged round-10 source GLB; Chromium re-scan: **4 unexplained / 204 geometry-edge candidates** across 110 views. This is a different browser/bake and is not a 24→4 fix claim.
- Same source GLB and renderer settings, doors switched to source-material playback: **26 unexplained / 231 geometry-edge candidates** across 110 views. Rejected.
- Seven matched target views, unmodified baseline **3 unexplained**; sash and door source-material playback **11**; door source-material playback **8**; separate door atlas **6**. Rejected all three; no lightmap or architecture changes shipped.

Reproduce the matched scan: `uv run --with numpy --with pillow --with playwright python app/qa/room_artifacts.py OLD.glb NEW.glb OUTPUT --engine chromium`. Inspect the fixed coordinates and both ray hits as well as counts: a frame or fence can still produce a large, intentional contrast trough. Local WebKit did not launch; Chromium verified the baked orbit and walk path. The approved-exterior lock also flagged differences and was not waived. No publish.
