# Local circulation-floor replay

The renderer previously made slabs only for room cells. The shared scan/outline compiler now emits the remaining supported clear interior as `uncounted_floor_faces` at the sheet's local datum. An ink-enclosed recess can extend floor support beyond the inferred envelope without changing its wall polygon or adding a door. A floor-only trace does not certify the exterior shell, a level change, or a missing stair-cut boundary.

| Record | Ground walk before → after | Upper walk before → after | Ground / upper clear-interior coverage |
|---|---:|---:|---:|
| 12916 Staywell | 1/4 → 3/4 | 9/9 → 9/9 | 100% / 100% |
| 13008 Staywell (same drawing) | 1/4 → 3/4 | 9/9 → 9/9 | 100% / 100% |
| 13028 Osimiri | 3/5 → 5/5 | 5/10 → 10/10 | 100% / 100% |
| 13301 Riversdale | 4/7 → 7/7 | 6/6 → 6/6 | 100% / 100% |
| 1011 Lucinda | 1/2 → 2/2 | 5/7 → 7/7 | 100% / 100% |

Coverage is relative to the reconstructed local interior, not a surveyed floor outline. With repeated Staywell artwork counted once, browser reach rose from 34/50 to 49/50 room candidates. The two Staywell entry anchors have floor support; Chromium reached the 12916 entry from its normal spawn and lost both the floor ray and route with the support removed. The remaining blocked room on each matching ground plan is the garage: at x=66 ft, the drawn garage swing has no continuous approach from y=-52.65 to -53.25 ft. The native jamb span is 64.67–67.35 ft; the recovered entry polygon ends at x≈68.28 at that station, so widening that polygon to the swing is not justified. Upper Staywell's BATH 2 label and six Osimiri lower OCR anchors remain outside their reconstructed envelopes; these are separate label/shell misses, not counted walk targets. Garage datum, true upper stair cuts, and the inter-story routes remain unverified.

Paired room polygons, wall/opening inventories and label anchors were unchanged by the support pass. All ten browser receipts used real W movement (5.84–5.89 ft), then the production collision solver. The four frozen Hank/Banister raster receipts reproduced byte-for-byte; Live Oak remained 27/27. Private evidence: `build/floor-coverage-entry/`; no publication.
