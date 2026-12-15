# Photo-to-finish candidate — December 15, 2026

**Not promoted.** Candidate patch: `build/finish-v3/candidate.patch`. The held-out appearance check and swatch-distance gate both failed. Inputs reused the same gallery split and two-family review; the replay poses are approximate. P12, a resized copy of held-out P01, was already absent from the 31-photo input list; thumbnail comparison confirmed its exclusion.

| House | Before | Candidate | Candidate time |
|---|---:|---:|---:|
| liveoak | 6/18 | 8/18 | 79.25 s |
| 4513-hank-ave | 0/3 | 3/5 | 71.32 s |
| 4700-banister-ln | 0/4 | 3/6 | 74.73 s |
| 803-herndon-ln | 2/6 | 5/8 | 74.73 s |

Appearance flags: old automatic 20; current automatic 16; first candidate 19; final candidate 17; hand set 12. Mean sampled swatch ΔE76: current 10.21, first candidate 13.83, final candidate 10.73. Known family matches: 4/4 → 6/6. Other houses show coverage, not independently measured accuracy.

Final candidate cold browser: all four fingerprints unchanged; pattern and glass readback and cabinet edit/reset passed. Scene regressions 9/9; walk 27/27. Basil was not rerun in this round.

## Target-by-target abstentions

| House | Target | Current-stage reason | Candidate outcome |
|---|---|---|---|
| 4513-hank-ave | `exterior.walls` | conflicting material family or sampled color | conflicting sampled color |
| 4513-hank-ave | `floor.0.r0_0` | conflicting material family or sampled color | pattern |
| 4513-hank-ave | `floor.1.r1_4` | fewer than two corroborating captures | fewer than two corroborating captures |
| 4700-banister-ln | `exterior.walls` | conflicting material family or sampled color | conflicting sampled color |
| 4700-banister-ln | `floor.0.r0_0` | conflicting material family or sampled color | pattern |
| 4700-banister-ln | `floor.0.r0_1` | fewer than two corroborating captures | fewer than two corroborating captures |
| 4700-banister-ln | `floor.1.r1_6` | fewer than two corroborating captures | fewer than two corroborating captures |
| 803-herndon-ln | `exterior.walls` | fewer than two corroborating captures | fewer than two corroborating captures |
| 803-herndon-ln | `floor.0.r0_3` | conflicting material family or sampled color | color, pattern |
| 803-herndon-ln | `floor.0.r0_5` | fewer than two corroborating captures | fewer than two corroborating captures |
| 803-herndon-ln | `floor.1.r1_0` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `bath.glass` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `bath.top` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `bath.vanity` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `bedroom.endwall` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `carport.fascia` | applied | fewer than two corroborating captures |
| liveoak | `courtyard.joints` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `entry.frame` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `entry.glass` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `fireplace.trim` | conflicting material family or sampled color | color |
| liveoak | `floor.ground` | conflicting material family or sampled color | pattern |
| liveoak | `floor.primary` | fewer than two corroborating captures | fewer than two corroborating captures |
| liveoak | `kitchen.backsplash` | fewer than two corroborating captures | conflicting sampled color |
| liveoak | `kitchen.island` | fewer than two corroborating captures | pattern |
