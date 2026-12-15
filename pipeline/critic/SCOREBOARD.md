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

Full Live Oak scan (pre-fix): 3 proposed across exterior and interior batches; 2 survived (possible kitchen wall-top gap and front fence/terrain intersection). These were leads, not geometry verdicts.

## Measured follow-up

Frozen key `5179e995040f50846b6b179810466260b97e2ff1307f6493fc19ea8aa8943e16`: seven targets and seven matched controls. Earlier receipts record two key hashes; they are not interchangeable original runs (the desk receipt in v1 was visually recognized under a different type enum). The retrospective score below uses one key, one object/symptom/location rubric and verifies original image hashes. The fresh broad baseline uses the final frozen source pairs. The 23-item owner audit is not a 23-pair benchmark: many entries are compound requirements, evidence conflicts, or lack an independently verified historical control. No unverified pairs were added to the denominator.

| Run | Tune visual hits / unmatched | Tune + geometry hits / unmatched | Holdout visual hits / unmatched | Holdout + geometry hits / unmatched |
|---|---:|---:|---:|---:|
| Original v0 replay | 0/4 / 1 | 0/4 / 0 | 0/3 / 0 | 0/3 / 0 |
| Original v1 replay | 0/4 / 9 | 1/4 / 0 | 0/3 / 4 | 0/3 / 1 |
| Original v2 replay | 0/4 / 3 | 0/4 / 1 | 0/3 / 3 | 0/3 / 0 |
| Fresh broad baseline | 0/4 / 1 | 0/4 / 0 | 0/3 / 0 | 0/3 / 0 |
| Focused v3 | 1/4 / 6 | 3/4 / 0 | 1/3 / 4 | 2/3 / 0 |
| Focused v3 repeat | — | — | 2/3 / 7 | 2/3 / 0 |

The broad baseline missed or mislocalized targets; a challenger also vetoed an actual landing. V3 recovers parapet, slab edge and landing in tuning and walk and desk in both holdout runs. The foundation is still a visual miss. Seeing a chain-link fence does **not** prove it was invented; a claim about floating posts is not correct for this target. Keep that distinction even though it lowers the score. One incomplete challenger response was excluded, not counted as a clean result. Geometry measures all supported checks in both states: 7/7 seeded defects fail and 7/7 matched target checks pass. The full sweep has 47 unmatched alerts (29 tuning, 18 holdout), including real out-of-target faults coexisting in old snapshots. It is not a 100%-precision house detector. This is a small same-house benchmark, not evidence of generalization.

## Live Oak verdicts

- Hood: full roof covers 12/12 sample points and meets the wall; sky at the reported screen position appears when inspection mode hides the lower setback roof. No model change.
- Fence: site rail/board bases used the carport elevation instead of local permit grade. Live-source replay found 861 samples below the rendered ground underside, as much as 18.56 in beneath its top. Rack visible fence members over the grade breaks; fixed scene: 0 beneath the underside in 3,612 samples.
- Courtyard: two separate defects. The deployed-source landing projects 17 in outside the ground wall and the existing landing fix restores the DXF inner face. After that fix, the thin remaining brown line was attributed by screen rays to upper treads/interior floor and partition faces visible through a missing lower wall head at the upper stair void, not another projecting landing. Continue the lower exterior wall through the rim only where the void crosses it. Wall-head rays: 81/81 open before, 0/81 after. No stair, measured outline or glazing moved. The finished local model has zero coplanar conflicts in this check; Chromium walking reached 27/27 rooms. Approved exterior lock was not rebaselined; nothing was published.

## Alert triage and key v2 — December 15, 2026

[Full alert-by-alert audit](ALERT-AUDIT.md). The original 47 unmatched alerts were **44 real, 3 false**. All three false alarms used the carport connection sample to make a claim about a different mesh (the approach). Scope the burial check to the hit paving mesh; retain the one-inch limit. The v1 archive retains **7/7** true target hits and **7/7** clear target controls. Its geometry unmatched count is now **44**, all real co-occurring faults, down from 47; the three removed alarms were all in tuning. Eleven complete visual receipts were rescored; the last two original holdout receipts remain at **2/3** geometry-confirmed visual hits, with zero unmatched confirmed claims.

Key v2 SHA-256 `2078c62fa9d4226750a7d4b614d76b2fe64d528f0520f0e82f746315c8ad25a7` adds the two newest holdout pairs: slope-following fence and courtyard wall-head closure. Geometry found **2/2**, both corresponding checks clear on the controls, for **9/9** across the expanded same-house set. The blind OpenAI + Anthropic pass scored **0/2** visual-only and **0/2** geometry-confirmed visual: it saw the brown trace but misidentified its cause, and missed the fence burial. Those new scores are not comparable to the old holdout scores as a trend. Current editor: **0/10 named probe failures**, **0 exact coplanar conflicts**.

## Round 3 — real photos, December 15

Equal-view A/B on the five v2 holdouts and their five controls, with identical model image bytes per state. Both lanes used OpenAI `chatgpt` and Anthropic `claude-chat` (returned aliases checked); only the new lane got an actual photo and the paired-evidence instructions. Key unchanged. Report exact object + symptom + location. A planting-bed edge is not the door approach, and a fence touching gravel or lacking a plinth is not evidence of terrain burial. Applying those distinctions equally to both lanes removed two apparent hits and one supposed out-of-key confirmation. The 4-case tuning set was also replayed with photos separately; no prompt was revised using the holdouts.

| Lane | Exact hits | Missed | Unmatched claims | Controls with unmatched claims |
|---|---:|---:|---:|---:|
| Render only, visual | 0/5 | 5 | 5 | 2/5 |
| Real photo + render, visual | 0/5 | 5 | 32 | 5/5 |
| Render only, visual claims confirmed by probes | 0/5 | 5 | 0 | 0/5 |
| Real photo + render, visual claims confirmed by probes | 0/5 | 5 | 0 | 0/5 |
| Probes alone | 5/5 | 0 | 26 | 4/5 |

The visual lane has **not** improved at geometry and is not promoted as a replacement. Unmatched claims aren't automatically false: the key labels one exact historical defect per case, not every real appearance difference. The fence photo helped it notice the fence base but not identify burial; the approach got mistaken for a planter; the invented fence and desk protrusion were not visible in the selected full-house/interior frames; the courtyard wall-head bad state yielded no proposal with the photo, and the render-only description called the visible piece trim. In tuning, the broad views did not isolate a roof lip, slab finish or air gap, and the courtyard shot showed a brown bar but neither identified the landing nor established wall penetration. Next geometry trial needs like-for-like close views of the affected face and an independent view of the same object; do not tune on or silently reuse this trial as fresh holdout.

Today's local scene (`70c0cd3`): rendered all 42 indexed views, reviewed 38 unique captures (four owner/listing copies counted once). There were 167 proposals, of which 80 went forward as appearance observations and 44 as geometry leads requiring independent proof, before deduplication or manual triage. Those are not defect counts. The 38 model cameras used approximate indexed poses; **0/38 verified matches in this run**, so no dimensional accuracy or whole-model score. Consistent visible differences include kitchen finishes, fireplace surround, exterior door appearance, vanity finishes and courtyard materials. The strict camera and exterior lock were not overridden. Receipts: `build/critic/photo-r3-{current,replay-tune,replay-blind,replay-no-photo,heldout-score.json}`; approved/current images: `build/critic/photo-round3-lock`.
