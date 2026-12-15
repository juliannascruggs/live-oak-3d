# Raster wall evidence (shadow evaluation)

The wall-band reader extracts filled bands and overlapping opposing faces without requiring a closed room. It retains light ink, measures in the page frame, and heals only tiny breaks along a stroke. Candidate bands do not establish a wall inventory, openings, a closed floor, or cross-story registration. The standard scale gate requires a printed ratio and marked dimensions on both axes to agree within 1%. The private scan reader has a separate corroborated sheet-resize path described below.

## Controlled comparison

Use the private corpus manifest from the scale audit with the vector parser pinned to `b8c9c8a`. Render the four full floor sheets at 200 DPI; only grayscale pixels and the controlled render scale enter detection. The comparison uses the unshifted vector parse and the known page-to-image transform, without fitting against the walls. The reference is its pair/fill output, not an independent human trace. Opening carriers and derived returns are excluded. Banister uses the vector parser's nominal ¼-inch scale assumption. Both directions use nearest same-axis centerline distance, sampled every inch along the full runs. Full-set RMS includes misses and false positives; in-tolerance-only RMS does not.

| Sheet | Reference length within 2 in, old → new | Candidate length within 2 in, new | Full-set RMS, reference → candidate / reverse |
|---|---:|---:|---:|
| Hank p3 | 27.7% → 55.7% | 72.3% | 24.4 / 159.9 in |
| Hank p4 | 40.1% → 53.1% | 68.0% | 27.8 / 134.0 in |
| Banister p5 | 25.7% → 97.7% | 71.9% | 2.09 / 59.5 in |
| Banister p6 | 29.6% → 96.8% | 86.0% | 1.72 / 54.2 in |

**0/4 passed** the combined 90% wall-length recall and 2-inch bidirectional RMS gate. The old baseline is the former paired detector given the same known image scale, not the previous OCR replay that stopped at scale. Page schedules and other drafting marks still yield stray bands. On Hank, several long reference runs have no wall-width opposing ink through their midsections, or appear interrupted by other strokes. Do not bridge these gaps or decide which vector pairs are true by optimizing the score. Trace reference wall faces separately from symbols, then test image-derived wall assembly and opening recognition against those traces.

## Real scans

The four previously passing sheets were rerun privately as a diagnostic, not a promotion. All four again passed scale: 12916 Staywell p8 yielded 151 bands, 13008 Staywell p8 yielded 151, 13028 Osimiri p8 yielded 135, and 13301 Riversdale p8 yielded 177. Staywell artwork is repeated. All bands are unverified candidates, not counts of true walls. No metric floor or `house.json` was emitted; no house-level geometry checks moved out of UNKNOWN. Door and window reconstruction remains unverified.

## Reproduce

With Tesseract available on PATH, use `uv run --no-project --with opencv-python-headless --with pymupdf --with shapely python3 -B` followed by:

- `-m unittest discover -s pipeline/learn`
- `pipeline/learn/raster_benchmark.py <private-evidence>/corpus.json <new-benchmark-dir> --require-pass`
- `pipeline/learn/replay_scale_passes.py <private-evidence> <new-replay-dir>`

The private run directory `20261214-200914-ba20e1` contains `raster-wall-baseline/`, `raster-wall-benchmark/`, and `raster-wall-replay/`. These contain source-linked JSON and overlays; do not publish permit imagery.

## Filtered reader replay

Use `--frozen-reference <prior-benchmark-dir>` to preserve the exact reference and raster from the previous run, even when the vector parser changes. The new detector requires plan-sized networks to suppress detached drafting regions, rejects regularly spaced tread banks, and recovers supported gray-filled bands from opposing contrast edges. OCR room anchors can disambiguate detached regions on scanned sheets; the known-scale controls use ink alone. Network links are never drawn as walls.

| Sheet | Recall within 2 in, old → new | Precision within 2 in, old → new | Full-set reverse RMS, old → new |
|---|---:|---:|---:|
| Hank p3 | 55.7% → 56.9% | 72.3% → 87.2% | 159.9 → 9.81 in |
| Hank p4 | 53.1% → 55.9% | 68.0% → 83.2% | 134.0 → 6.74 in |
| Banister p5 | 97.7% → 94.9% | 71.9% → 76.9% | 59.5 → 26.25 in |
| Banister p6 | 96.8% → 96.8% | 86.0% → 92.9% | 54.2 → 5.04 in |

Only Banister p6 meets 90% recall and 6-inch reverse RMS. No sheet passes the existing stricter bidirectional gate. The p5 recall reduction includes four evenly spaced tread-sized bands in the frozen vector reference. They were not removed from scoring. Hank has both genuine fills missed by the original reader and unsupported reference runs; see `pipeline/walk-blockers.md`. Neither a raw CAD line nor an inferred vector pair constitutes an independent structural trace.

The real-scan replay additionally attempts page 9 for each selected house. All four page 8 sheets again pass scale and have shadow-only wall layouts in `raster-scored-models-v2/<house>/house.json`. Staywell produces 83 bands each, Osimiri 75, Riversdale 119. None of the page 9 scales passes. All house-level axes remain UNKNOWN: no complete closed footprint, independent wall trace, or registered stories. Wall bands are not wall counts. `raster-wall-filtered-v2/` and `raster-scored-models-v2/results.json` contain the paired control metrics and real-scan scores, respectively.

## Reviewed scan milestone (not unattended)

Some sheets previously called scans are vector drawings with outlined text. Check embedded image coverage before counting a real scan. The private reviewed replay used a City Record Set with full-page embedded scans on **both** selected floor sheets. `reviewed_raster.py <pdf> <observations.json> <check-controls.json> <new-output-dir>` reopens those scans, deskews them, and builds a two-story `house.json` and `score.json`. Inputs are PDF-hash-bound. A reviewer traces wall carriers and chooses homologous corners; OCR assigns room labels to generated cells. This is a source-assisted blockout, not an improvement to unattended sheet detection or a passing result on the frozen wall benchmark.

The ground floor uses two marked perpendicular spans (1% agreement). Three non-collinear plan corners fit the upper scale and translation; separately read upstairs dimensions did not enter that fit. The two upstairs span errors were 0.24 and 0.81 in. This checks scale, not elevation-based placement. Both outlines close; four ground-floor and five upper-floor cells were exported, and all seven sampled printed labels mapped to cells after joining the stacked bedroom label (previously six of seven). Room completeness and wall accuracy are not established by closure or label coverage. Carriers can span openings, and stair, walk, site, height and camera axes remain unknown. No wall/room traces, scan images or house assets are published.

## Scan-only answer-key comparison

`scan_answer_key.py build <pdf> <new-dir> --pages <first> <second>` takes only the original scanned PDF and sheet numbers. `scan_answer_key.py score <new-dir> <observations.json> <check-controls.json> <reference-house.json> <new-score-dir>` opens the traced data only after the pixel predictions are written. Matching replays the declared render/crop/rotation transforms, without fitting to traced walls. Inches use the reference scale **in the scorer only**. The pixel detector's nominal scale prior supplies neither metric coordinates nor a scale pass. Reference artifacts are excluded from automatic success in the round and its reporting.

| Selected sheet | Wall-length recall within 2 in | Predicted length within 2 in | Reverse RMS | Closed exterior | Rooms / traced | Sampled labels assigned |
|---|---:|---:|---:|---|---:|---:|
| Lower | 89.30% → 89.47% | 29.19% → 35.11% | 292.31 → 62.76 in | No → No | 0/4 | 0/3 |
| Upper | 87.01% → 87.66% | 41.13% → 59.74% | 458.49 → 17.29 in | No → No | 0/5 | 0/4 |

The previous indexed run routed neither selected sheet to the reader. The controlled pixel baseline forces only the sheet selection and disables deskew and dominant-region filtering; the updated two-sheet read took 7.11 s (warm input, excluding discovery and scoring). Long ink strokes estimate scan tilt without the trace. The shadow comparison also suppresses detached, much narrower drafting regions; similarly sized regions are not arbitrarily discarded. The improvement is principally fewer stray bands, not more complete walls. Both scales remain unverified, neither exterior closes, and neither sheet passes. Openings, stairs, cross-story registration and walk were not verified. The unchanged Hank/Banister frozen raster detector scores reproduce on all four controls. The title classifier now accepts quoted variants such as `FIRST FLOOR "A"`, but the full-set OCR still picked adjacent sheets instead of these two; this is not a PDF-only sheet discovery success. This case is development evidence, not an unseen holdout.

### PDF-only topology run

Run `scan_answer_key.py build <original-pdf> <fresh-output-dir>` without `--pages`, then run `score` separately. The macOS path compiles a local Apple Vision OCR helper; Tesseract is the fallback. The builder checks for embedded scans, reads sheet titles and room text, and abstains on competing levels. Room labels are read again in wall-network crops. Junction repairs and detected swing/glazing seals affect topology only, never measured wall length. An explicitly labeled building footprint from a site sheet can veto a ground-floor shell if the discrepancy exceeds 15% at verified scale. A missing site control is not a pass.

| Lucinda | Pages picked | Scale | Footprint IoU | Candidate cells / traced rooms | Sampled label OCR / correctly assigned | Wall recall within 2 in / reverse RMS |
|---|---:|---|---:|---:|---:|---:|
| Lower | 4 | Unverified | No closure | 0 / 4 | 3 / 0 | 89.47% / 62.76 in |
| Upper | 5 | Unverified | 99.23% | 1 / 5 | 4 / 0 | 87.66% / 17.29 in |

The upper cell merges multiple spaces: its best one-to-one overlap is 52.44% IoU, with area 42.39% over the matched reference. The scorer reports OCR, cell containment, and correct assignment separately. The scan reads the printed ⅛-inch scale but supplies no accepted perpendicular dimension controls; neither story is exported in feet. The final PDF-only build took 12.71 s and emitted no `house.json`. All four frozen Hank/Banister wall comparisons reproduce their previous results. A spot-check scanned 263 page-dominant pages across 72 cached PDF sets with the initial selector: it found both correct Lucinda sheets and one false framing sheet (subsequently excluded by its framing title). This is not a fully labeled corpus estimate of recall or precision.

### Two-axis measurement and doorway replay

A crop around the plan network recovers dimension OCR that the full-sheet pass misses. Determine witness stations before comparing ratios; tolerate a scan-thickened baseline and slight OCR box overlap, but keep the 1% printed-scale gate. Repeated reads of the same span do not add controls. Lucinda has 15 lower and 11 upper marked spans after deduplication. The median x/y ratios at the same render zoom are 43.792/43.769 and 43.764/43.769 px/ft, respectively, against the printed 44.853 px/ft. Both axes give approximately the same reduction, but both sheets still fail verification against the legend (roughly 2.4% smaller). No metric house was emitted.

| Floor | Outline IoU before → after | Matched rooms | Correct sampled labels | Wall recall within 2 in | Reverse wall RMS |
|---|---:|---:|---:|---:|---:|
| Lower | Open → 97.35% | 0 → 2 / 4 | 0 → 3 / 3 | 89.47% → 87.59% | 62.76 → 30.35 in |
| Upper | 99.23% → 99.30% | 1 → 2 / 5 | 0 → 1 / 4 | 87.66% → 87.69% | 17.29 → 15.36 in |

A partial swing needs both leaf and arc ink; its seal closes a cell without becoming a wall. Supported raster junctions and overlap deduplication recover the lower perimeter. Private-room splits at crossing-wall doorways are accepted only within the existing exterior and do not use open-plan labels to create partitions. The upper render frame contains five candidate cells, but only two agree with the key. The baseline and final runs discover both sheets from the original PDF; the 18.31 s final build excludes scoring. All four frozen Hank/Banister scores reproduced exactly. This is development evidence and does not pass wall or room acceptance.

### Uniform sheet resize and ink-supported repairs

Use the usual printed-scale verification first. The only resize override in this reader requires at least three distinct marked spans **per axis per floor** across two or more scanned floors. Keep all witnessed spans; their scale ratios must agree within 1%, even across the two axes, and the ratio to each printed legend must agree across floors within 1% and lie between 0.90 and 1.02. Same-station OCR duplicates do not add evidence. The legacy line-end readings remain in the manifest for diagnosis; the override uses the scan-specific ink witnesses. This path calibrates metric coordinates but does not align floors or verify the rest of the model.

Lucinda, same source PDF and unchanged room/wall scorer:

| Floor | Scale before → after | Matched rooms | Correct sampled labels | Recall within 2 in | Reverse RMS |
|---|---|---:|---:|---:|---:|
| Lower | Unknown → 43.789 px/ft (15 spans) | 2 → 2 / 4 | 3 → 3 / 3 | 87.59% → 89.47% | 30.35 → 22.34 in |
| Upper | Unknown → 43.769 px/ft (11 spans) | 2 → 3 / 5 | 1 → 2 / 4 | 87.69% → 87.69% | 15.36 → 14.65 in |

Both bedrooms have distinct cells. Bedroom 2 matches the reference (88.8% IoU); Bedroom 3 still absorbs circulation, and Owner's Retreat is too small. The lower pass recovered a white-core partition discarded by the dark-fill filter. The upstairs retry found a paired faint band and a swing seal; the seal remains topology-only. Broad isolated pairs (including drafting/fixture linework) and detached out-of-shell linework are withheld from the wall export; neither rule proves the remaining inventory. The first PDF-only metric blockout took 17.05 s. The two manual upstairs span comparisons were within 0.83 in, but the same printed dimensions could have contributed to the fit; these are not blind holdouts. The strict geometry gate does not pass. No release, levels still unregistered, no verified portals or walk.

### Bedroom circulation and open-plan replay

The PDF-only Lucinda replay separates Bedroom 3 from an unlabelled circulation candidate using a staggered-jamb swing. Both leaf and arc ink are required and the cut is topology-only. Kitchen, dining, family and entry remain one connected space; the room record preserves its multiple uses without multiplying its polygon or counting the labels as walls. The two missing downstairs reference cells are small compartments (24.16 and 12.41 sq ft), not separate kitchen/dining rooms or missed main-room labels. The Owner's Retreat is still 200 sq ft against the trace's 504 sq ft; the extra bath and unlabelled polygons are not independently matched bedrooms or closets.

| Lucinda sheet | Matched cells before → after | Correct labels | Bands exported | Wall recall within 2 in | Reverse RMS |
|---|---:|---:|---:|---:|---:|
| 4 | 2/4 → 2/4 | 3/3 → 3/3 | 53 → 37 | 89.47% → 87.77% | 22.34 → 19.68 in |
| 5 | 3/5 → 4/5 | 2/4 → 3/4 | 64 → 58 | 87.69% → 87.69% | 14.65 → 14.75 in |

The wall cleanup withholds repetitive stair bands and unsupported symbol-like ink from the wall export. Room-cell edges are corroborating evidence, not ground truth; the filter can remove real wall runs too. These are candidate counts, not independently classified false-band totals. The four frozen Hank/Banister wall results reproduce; their existing acceptance failures remain. The scan reader is not release ready.

### Other four cases: source routing versus scale

A fresh PDF-only scan replay selected zero sheets in each set. On pages 8 and 9, all four permits have tens of thousands of vector paths and no embedded scan image; the extractable text is mostly overlaid notes/address/review marks, not architectural room text. The existing **indexed render-to-OCR** route already finds both floor sheets on all four. Fresh paired replay through that route gives:

| Address | Page 8 (ground) | Page 9 (upper) |
|---|---|---|
| 12916 Staywell Way | Scale verified; 83 candidates, no metric floor | Wrong legend branch (75 px/ft); observed x 37.50 and y 38.29, still 2.1% apart after correcting the branch alone |
| 13008 Staywell Way | Scale verified; 83 candidates, no metric floor | Same scale failure and repeated artwork as 12916 Staywell |
| 13028 Osimiri Dr | Scale verified; 75 candidates, no metric floor | One horizontal span agrees with the stated ratio; no accepted perpendicular witness |
| 13301 Riversdale Rd | Scale verified; 118 candidates, no metric floor | One horizontal span agrees with the stated ratio; no accepted perpendicular witness |

Ground-floor scale is not a closed exterior or verified rooms. Do not relax the authentic-scan detector or transfer page 8's scale to page 9 to promote these four. Use outlined-vector routing and ink-witnessed dimensions on the failing axis; distinguish missing witnesses from contradictory readings.

### Native-vector replay

Indexed OCR floor sheets with dense native CAD strokes and no embedded images now take the outlined-vector route. Read dimension text in both 90° directions, transform the OCR boxes into displayed PDF coordinates, and measure the matched slash/extension stations rather than the rendered ends of lines. Preserve the 1% two-axis scale test. Pair heavier native wall strokes; retry short measured returns inside the dimension envelope when a long-run-only closure excludes major spaces. Ink-supported seals close polygons for topology only, and do not add wall solids. No exterior truth trace, story alignment, doors, stair access, or editor release is certified by this replay.

| Address | Ground scale / closure / cells | Upper scale / closure / cells |
|---|---|---|
| 12916 Staywell Way | verified / yes / 4 | verified / yes / 9 |
| 13008 Staywell Way | verified / yes / 4 | verified / yes / 9 |
| 13028 Osimiri Dr | verified / yes / 5 | verified / yes / 10 |
| 13301 Riversdale Rd | verified / yes / 7 | verified / yes / 6 |

Cell counts are provisional; particularly, Riversdale ground still merges bedroom and living uses. The two Staywell records repeat the same artwork and are not independent layouts. The replay emits private `house.json` files only; see `build/outlined-final/results.json`.

### Lucinda storage and interrupted partitions

Shelving/rod notes can seed a local search for a small enclosed cell, but cannot split open-plan topology or name a large room. One upstairs 36.52-sf cell is now identified as a closet from its rod-and-shelf notes. Two previously filtered downstairs bands survive the junction/continuation check; wall-length recall within 2 in rises from 87.77% to 89.47%, but reverse RMS goes from 19.68 to 19.90 in. Upper recall/RMS remain 87.69% / 14.75 in. Matched rooms remain 2/4 lower and 4/5 upper. The 504-sf traced cell overlaps the 200-sf bedroom plus separately drawn bath/circulation cells, so merging those merely to hit 504 would mistake a composite region for the bedroom. The bedroom’s size and both downstairs compartments are not independently confirmed by this pass.
