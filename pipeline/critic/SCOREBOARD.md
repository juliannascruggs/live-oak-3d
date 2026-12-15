# Visual problem finder — December 15, 2026

Counts below are after OpenAI `chatgpt` proposed and Anthropic `claude-chat` challenged, where any candidates existed. Company-specific return aliases were verified; upstream snapshot IDs were not exposed. The automatic scorer never read a model's explanation as a label.

| Pass | Tuning caught | Tuning unmatched | Held-out caught | Held-out unmatched |
|---|---:|---:|---:|---:|
| Baseline: one view | 0/4 | 1 | 0/3 | 0 |
| 1: second view and continuity sweep | 0/4 | 9 | 0/3 | 4 |
| 2: explicit interior protrusions and floor outlines | 0/4 | 3 | 0/3 | 3 |

Precision on all nonempty sets was 0%; the empty holdout baseline has no precision. Round 2 reduced the report noise versus round 1 but neither beat baseline. Neither is promoted. These are snapshot pairs from the same house, not held-out houses. The 23 owner requirements are source material, not 23 replayed defects. Unmatched means the target key doesn't adjudicate that claim, not that the claim was disproven. `build/critic/scoreboard.jsonl` preserves all six receipts.

### Misses and fixes to inspection

- Roof lip, slab finish, and floating base: full-house front views supplied weak evidence at the target seam. A second broad angle produced more unrelated observations. Next trial should use independently framed close-range seam/base views and compare geometrically supported visible edges, not add more broad prompts.
- Landing: missed by the three formal passes. The round-2 batch had a wrongly framed street-side view for the landing. A separate corrected courtyard view plus both overheads let the proposer identify the landing on the bad state, but the challenger withheld it as possibly a header. It accepted the same conclusion on the provisional outside-face trim control, which was not the later inner-face correction. This is not a scored recovery. Need a visible interior-to-exterior connection or deterministic wall-plane attribution; do not count challenger agreement alone as a geometry check.
- The bad landing sample is `dcf9859`; the live site bytes matched site commit `cba792e`, whose source-era landing uses the same outside station. The next replay uses a tighter inside-face control at plan station 15; that is a revised benchmark, so rerun its baseline. Door/roof geometry was not moved by the visual finder.

Full Live Oak scan (pre-fix): 3 proposed across exterior and interior batches; 2 survived (possible kitchen wall-top gap and front fence/terrain intersection). The exterior run localized the landing correctly but the challenger marked it uncertain. The two survivors are render observations, not plan- or mesh-confirmed defects. No new independently proven defects are counted.
