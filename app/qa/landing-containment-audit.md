# Live Oak stair containment

The Dec 14 public WIP is site commit `cba792e` (served HTML SHA-256 `6509d723bfb80f12f2d03f423bfd4d525534f1ddccf3567db43fecd08e66d8c9`), source `10fc454`. The source error originates in `25bf746` (Dec 10): ground-story landing depth was set by upper-story inside face `693`, under an upstairs cantilever. Compare cold Chromium mesh bounds (feet) to independent FPG handles `15` (ground inner face, scene Z −14.91667) and `16` (ground outer face, scene Z −15.5):

| Build | Landing back Z | Landing outside wall | Last lower tread |
|---|---:|---:|---|
| Dec 14 WIP `cba792e` | −16.91667 | 17 in | B46/B48 also 17 in outside; stretched to the wrong landing back edge |
| Dec 15 source `dcf9859` (includes `3f49d6c`) | −16.91667 | 17 in | The measured B48 nosing was restored; no tread outside |
| Fixed source `c8aae9d` | −14.91667 | 0 in | No change to measured nosings |

The bad strip ran from X=36 to 42.83333 ft (82 in), at Y=6.57407–7.23148 ft. The fix selects the nearest ground inside face spanning both flights, separately from the upper-floor opening; no wall, floor opening, stair height, or tread count moved. Raw DXF stair overlay remains 2.159 in max both floors.

`node --test app/qa/containment.test.mjs` tests the production builder on concave perimeters, a valid upper cantilever, shifted stairs/floors/fixtures, and a sourced outdoor slab. `app/qa/scene_regressions.py --exercise` additionally rejects a deliberately recreated historic 17-in outdoor projection and a 6-in projection, with the committed Live Oak build passing. `node pipeline/check_containment.mjs <scene-directory> [...]` reports generated mesh issues and exits nonzero when any scene fails.

Frozen generated-scene replay: Banister, Pasadena, and Tumalo 4501/4513/4609 pass. Hank has a small upper floor/rim excess (0.00416 sq ft beyond tolerance); Basil Hayden and Tumalo 4613/4704 have small floor traces beyond tolerance. Herndon exposes two split-level tread footprints and an upper floor-band mismatch against its recorded perimeter, plus small floor traces. These are separate from the Live Oak landing problem; leave them reported until the affected exterior/perimeter evidence can be reconciled.

Walk targets reached using the same frozen cohort: Live Oak 27/27, Hank 18/18, Banister 20/20, Herndon 20/22, Merle A 7/7, Merle B 4/10, Raleigh 19/20. The approved exterior lock still fails with the same established changed-pixel counts in views 2/3/4 (24/3/4,552 versus `63f3164`); it was not weakened or rebaselined. Nothing was published as part of this change.
