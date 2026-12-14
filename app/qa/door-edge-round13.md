# Round 13 — distinguish an exposed edge from a dark bake stripe

**Do not promote the combined bake.** Round 12's 4 → 9 was a net count: two baseline tracks disappeared, two persisted, and seven were newly flagged by the normal-only detector. Using the same baked playback geometry and the original color threshold, a depth check reclassifies one of those seven. The other six are not all explained by open-door silhouettes.

| Trial view; start pixel | Source geometry at stripe and shoulders | Interpretation |
|---|---|---|
| r0_1 / 1; 597,587 | Kitchen stile `Vertical frame.003`, lining, grade beyond pane | Existing dark stile; not a new line |
| r0_1 / 1; 600,461 | Same kitchen stile and lining, road beyond pane | Existing geometry; this segment darkened (42 → 18 at midpoint); not a moved door |
| r0_1 / 2; 388,302 | Black fence frame between fence boards, through glass | Existing dark frame; unchanged |
| r1_9 / 0; 423,227 | Partition 6DD.003 against Partition 679.003 | Expected exposed jamb silhouette. Both faces point the same way; depth changes from ~36 ft to ~9 ft. Corrected checker flags it as geometry on 9/9 sampled rows |
| r1_9 / 3; 226,580 | Partition 7E4.003 near its return against 7D7.003 | Corner-adjacent darkening; edge lies to the side of the sampled trough, not a confirmed false positive |
| r1_11 / 3; 352,346 | Newly visible window stile `Vertical frame.037` beside lining | Near-black frame exposed by the open pose; physical feature, but coverage and appearance unverified, so not waived |
| r1_14 / 1; 244,424 | Continuous dryer face | Real shading variation on a single plane, not a door edge; midpoint actually brighter than the uniformly black baseline |
| r1_14 / 2; 672,263 | Continuous Partition 77A.003 face | Wall shading trough, not a door silhouette; no geometry step at the line |
| r1_17 / 1; 199,152 | Partition 677.003, farther lining to its right | Edge nearby, but depth aligns at only 2/9 stations; leave unexplained |

Evidence: `build/baked/round12/tracks/` holds fresh matched Chromium crops, baked-scene rays, and registered hits on the unmerged design with corresponding door poses. `build/baked/round13/` holds depth rechecks and separate 24-sample Metal controls (`BAKE_TARGETED_TRIAL=coverage` or `doors`). No app/default changes. The coverage-only control returned the kitchen probe 0 → 26, but left the bath return at 1 and shifted the kitchen track, so it did not reproduce both improvements. The doors-only control produced 13 unexplained tracks with the original checker across all 110 views (including several segments of the same kitchen stile), independently reproducing the new trial locations. Opening just 7B6/7B8 with the two chart repairs generated four unexplained tracks with the corrected checker, including a new closet track and the shifted kitchen track, so it also fails the no-new-track rule. Fresh scans of the baseline and the combined trial used the corrected checker and the same 110 view keys: 4 → 8 unexplained, 204 → 152 geometry-associated. These checks do not identify a lightmap coverage failure on every remaining shading trough. WebKit not measured.
