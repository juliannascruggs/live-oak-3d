# Live Oak geometry alert audit — 2026-12-15

**Current local editor (`573488c` model source): 0 failures across 10 named probes, 0 exact coplanar conflicts.** These are targeted measurements, not proof of an accurate house. The courtyard wall-head closure and slope-following fence were already in the local builder. Both were independently reproduced in bad/fixed source pairs and added to the answer key. The separate hood lead is not a roof-on defect: 12/12 rays hit the lower roof. The original review used a cutaway that hides the roof.

## All 47 previously unmatched alerts

These were never 47 different defects. The denominator is the original 14 frozen snapshots using the two approach receipts in `build/critic/frozen-verified` (as used for the published 47 count); exclude the named bad target in each pair. Without that override, the earlier receipt set has 48. The case hashes are in the `source.txt` receipts; the landing control is the original documented local clip. Replayed the same scenes, leaving historical geometry intact. Below, each comma-separated item is one alert.

| Snapshot | Real | False alarm |
|---|---|---|
| approach-bad | desk, fence burial, landing | — |
| approach-control | desk, fence burial, landing | — |
| desk-bad | fence burial, landing | — |
| desk-control | fence burial, landing | — |
| fence-bad | desk, approach, fence burial, landing | — |
| fence-control | desk, approach, fence burial, landing | — |
| foundation-bad | invented chain-link, desk, landing | — |
| foundation-control | invented chain-link, desk, fence burial, landing | approach |
| landing-bad | fence burial | approach |
| landing-control | fence burial | approach |
| parapet-bad | invented chain-link, floating foundation, landing, tan slab edge | — |
| parapet-control | invented chain-link, desk, floating foundation, landing, tan slab edge | — |
| slab-edge-bad | invented chain-link, desk, floating foundation, landing | — |
| slab-edge-control | invented chain-link, desk, floating foundation, landing | — |
| **Total** | **44** | **3** |

- **Landing (12):** old landing back edge stood 17 in past FPG handle 16 (lower-story outer face); `c8aae9d` binds it instead to the lower-story inside face (handle 15). No tread nosing moved in that repair.
- **Desk (9):** measured upper perimeter excludes the old desk box by up to about 7.7 in; `36ce59a` brought the inferred fixture inside.
- **Fence burial (9):** visible members were set from the carport datum; the old mesh extended up to 18.56 in under the local surface. `76b7539` racks members along permit grade breaks. Same-site pair: 861 samples below terrain underside before, zero after (3,612 tested).
- **Invented chain-link (6):** 231 modeled mesh members for a fence the owner explicitly said was not there; removed by `039c59b`.
- **Floating foundation (4):** perimeter rays find up to 16.2 in of air between structure and old flat grade; `be59a41` uses the permit datums and brings foundation to grade.
- **Tan slab edge (2):** full-depth upper extrusion (22 in) carried the floor material before `ac73196` separated the thin finish from the facade-colored structural body.
- **Entry approach (2 real, 3 false):** the older walk genuinely had five buried paving stations within its last 2.4 in, where the permitted grade intersected the sloped connector; `c1c43c2` rebuilds the walk and clips grade out of its footprint. The three false approach alerts each came from the final ray on the separate *carport slab*, not the approach. A diagnostic replay of the same one-sample signature measured the terminal ray at X=59.765 ft, 0.18 in beyond the approach end (59.75 ft), with grade 1.38 in above the hit. This does not certify garage-wide grade: it is a different surface and scope. The probe now uses the hit mesh to scope burial, while still measuring the arrival connection; it retains the original one-inch limit and still catches a single buried approach station. The earlier noncanonical `approach-control` alert has the same terminal-hit cause.

A separate, newer probe found the same **courtyard wall-head defect** (81/81 open rays) in all 14 replay scenes: it was not part of the original 47. `7a8f0ce` closes the lower wall head only where the registered upper stair void overlaps, reducing that to 0/81 without moving walls, glass or stairs. Unchanged archived overlap diagnostics are not in the original alert count; their exact conflicts were addressed by surface ownership (`120f00e`, `fbf6479`); near-plane diagnostics are not competing faces.

## Verification and scoring

- Original seven-target key retained in Git. All 11 complete archived visual receipts were rescored with the original key and image hashes verified; substituted geometry receipts must match the source IDs. Geometry still catches **7/7** seeded targets with **7/7** target controls clear. Previously unmatched **47 → 44** on that same rubric; those 44 are real co-occurring defects, not detector noise. On the individually adjudicated 54 alerts (7 original targets + 47 others), **51 were real, 3 false**, and all three false approach alerts clear without dropping a real one. That is not a whole-house precision estimate.
- Key v2 adds two newest holdouts: fence burial and the courtyard wall-head opening. Geometry catches **2/2** and clears both matched targets, making **9/9** on the expanded same-house set. The fence control still has the separately measured wall-head defect by design. Visual-only and geometry-confirmed visual claims score **0/2** on the new holdouts under the strict object/symptom/location rubric. The models missed the fence burial; the proposer saw the brown trace and the challenger accepted the symptom, but neither identified the exposed stairs/wall gap. Do not count that symptom-only call as a hit. On the unchanged three original holdouts the latest two passes remain **2/3** geometry-confirmed visual hits each, with no unmatched confirmed claims.
- All 9 scene regressions passed including deliberate mutations. Live Oak browser walk reached 27/27, first step 5.89 ft; generated walk controls matched prior room-reach counts (Hank 18/18, Banister 20/20, Herndon 20/22, Merle A 7/7, Merle B 4/10, Raleigh 19/20). Room-reach parity does not imply every strict walk assertion passed. Approved exterior lock `63f3164` still rejects all four views, with identical changed-pixel counts to the previous lock receipt; nothing published or rebaselined.
