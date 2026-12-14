# Three-house walkable benchmark

This is a stage benchmark, not a cold address-only production run. The two comparison houses use address lookup plus cached City attachments and freshly parsed vectors. Live Oak uses its archived permit PDF and a fresh DXF parse for validation; its bake uses its existing design-editor geometry, not the new DXF parse. Photo and aerial intake ran, but new comparison site and facade data were not registered to their permit coordinate frames or applied to the exports. No site elements were added from guesses.

| House | Permit + plan | Photos | Aerial | Studio export | Bake | Chromium QA | Sum of recorded stage times |
|---|---:|---:|---:|---:|---:|---:|---:|
| 900 W Live Oak St | 37.93 s | 0.35 s | 20.08 s | 34.00 s | 64.79 s | 685.87 s | 843.02 s |
| 4513 Hank Ave | 23.49 s | 84.73 s | 31.52 s | 4.74 s | 73.64 s | 245.26 s | 463.38 s |
| 4700 Banister Ln | 13.91 s | 85.09 s | 21.22 s | 11.37 s | 53.25 s | 195.94 s | 380.78 s |

Times exclude separate failed attempts, setup, manual checks and evidence registration; some stages overlapped. These are not total user wait times or a demonstrated 20-minute service level. Chromium used software rendering on the build Mac; no WebKit or physical iPad result. Walk distances reflect the real-key browser run, not a deterministic simulation of controls.

| House | Validation: pass / fail / skip | Plan score | Dark tracks / views (diagnostic only) | GLB bytes | Chromium orbit / first W |
|---|---:|---|---:|---:|---|
| Live Oak | 24 / 3 / 7 | Owner checklist 16 / 1 / 6 | 51 / 108 | 39,451,672 | Pass / 1.00 ft, fail |
| Hank | 4 / 4 / 4 | 15/18 room labels; no matched area samples | 2 / 132 | 12,463,324 | Pass / 0.99 ft, fail |
| Banister | 2 / 6 / 4 | 12/19 room labels; 145% median area error on five samples | 0 / 64 | 6,880,584 | Pass / 2.08 ft, fail |

The dark-track detector samples narrow color troughs, normals and depth; it does not reject blank backgrounds or missing geometry. There is a camera-height bug in the recorded generated-house scans (plan datum shadowed by the z loop variable); the browser helper now uses a distinct datum. Do not use those two counts to claim artifact reduction. Visual review rejected the six-view candidate, including a Banister room framed as mostly wall. Do not send the board. Preserve normal images and diagnostics locally.

## Walk route acceptance

Run `uv run --with playwright --with pillow python pipeline/walkable_browser.py walk MODEL_DIR` (`--owner` for the Live Oak design-editor bake). It loads the bake, drives a real W press for 1.5 seconds, then explores from the same spawn with the production collision solver. `walk_route.json` records each plan space and the first physically reachable point inside it, or `null`. The command exits nonzero if any space is unreachable or first movement is under 3 ft. This checks the parsed model, not the accuracy or completeness of its plan extraction. Old GLBs are useful for movement testing because the editor owns collision; regenerate them to see new threshold geometry.

| House | First W after fix | Spaces reached from spawn |
|---|---:|---:|
| Live Oak | 5.86 ft | 27 / 27 |
| Hank | 5.87 ft | 5 / 33 |
| Banister | 6.10 ft | 1 / 16 |

The remaining generated-model failures are not a speed issue. Banister has no ground-story stair run in the parsed input, while Hank's detected six-tread ground run spans a 9.5 ft rise in the builder (19 in per riser). Fix the plan extraction and stair registration rather than allowing an oversized step or bypassing collisions. Neither generated model passes the room-by-room test.

## Generated exterior retest (warm inputs, local preview)

| House | City + parse | Photos | Aerial | Register | Validate | Exterior capture | Export | Bake | Chromium QA | Stage sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hank | 10.56 | 0.45 | 0.55 | 0.10 | 3.81 | 66.96 | 21.62 | 18.40 | 506.20 | 628.65 s |
| Banister | 2.87 | 0.22 | 0.40 | 0.10 | 1.38 | 23.49 | 10.10 | 9.32 | 220.98 | 268.86 s |

These are stage sums, not elapsed user wait times. City attachments and vision reads were cached; engineering and manual reference registration are not timed. The preview bake used CPU, 8 samples and a 4× atlas divisor. Jobs overlapped and browser QA contended for CPU; do not interpret this as a speedup over the prior run.

Hank and Banister now render a photo-supported white stucco base coat and dark sash frames, a registered county parcel, and permit-and-photo-supported paving. Hank also renders the permit pool footprint. Parcel fit maximum residuals: Hank 2.16 ft, Banister 0.95 ft. Those are parcel-control residuals, not as-built accuracy. The aerial could not be tied to the completed construction, so its roofs, pavement and trees were not imported. Geometry and room labels are unchanged: Hank 15/18 labels, validation 5/4/3 pass/fail/skip; Banister 12/19 labels, validation 3/6/3. Both GLBs reopened in Chromium, orbited and cleared first movement (7.43 ft Hank, 5.90 ft Banister). Neither exterior passed visual review: roof geometry and major openings still differ from the listing photos.

Live Oak regression: fresh DXF plan 3.44 s, photos 0.42 s, aerial 0.38 s, validation 0.45 s (owner checks 16 pass / 1 fail / 6 skip). Current editor export timed out after 131.34 s; a prior editor snapshot exported in 55.58 s and baked in 24.79 s. Chromium finished its 27-space diagnostic scan in 441.16 s (orbit and first movement passed). The successful-stage sum is 526.22 s, excluding the failed export attempt. That control is not a successful rerun of the current editor export path.

## Permit geometry retest (cached PDFs, generated editor, no new bake)

| House | Fresh parse | Chromium exterior | Chromium walk | Label match | Validation P/F/S | Walk reach |
|---|---:|---:|---:|---:|---:|---:|
| Hank | 4.17 s | 15.08 s | 17.82 s | 15/18 | 5/4/3 | 7/33 |
| Banister | 1.89 s | 7.01 s | 5.68 s | 12/19 | 4/5/3 | 1/16 |

The first W moved 5.88 ft and 5.87 ft respectively. `walk-source` runs against the editable geometry using the production collision solver and additionally fails if any parsed plan label cannot be tied to a reached room. It does not identify room labels missed at intake. Hank now reads the upper finished floor at 11.688 ft from sheets 5–7 and the 3 × 8 ft interior arched opening from the paired jambs and note on page 3; its springline is unmeasured. Banister reads 11.5 ft from pages 10–11 and builds the 8 × 8 ft vehicle door from the page 2 schedule plus tag and jambs on page 5. Partial and orphaned tread groups are recorded and not rendered as full-height flights. Neither permit roof is registered yet; the facet renderer was exercised on a synthetic sourced footprint only. Neither model passed the walk or exterior fidelity goal; no owner-facing comparison, release, or new Live Oak walk was claimed.

Follow-up: cased-opening inference now requires two drawn jambs, and room faces use the actual carrier rather than extending barriers past the opening. A door annotation is no longer counted as a room label. No new cased gaps met the two-jamb rule on these PDFs. Chromium retest (no new exterior or bake): Hank parsed in 4.22 s, walked in 18.80 s, reached 9/32 with 15/18 matched labels; Banister parsed in 2.27 s, walked in 5.51 s, reached 1/19 with 12/18 matched labels. Validation was 4/5/3 for both. Room counts changed with corrected segmentation, so these are not fixed-denominator gains. Banister's inferred outline excludes the living, dining, and garage labels; fixing just the interior portals cannot recover those rooms. Both still failed acceptance.

The low-resolution baseline lost all UV texel centers on the Live Oak ground atlas (14,235/14,235 faces). The bounded margin retry reduced that to 9,104/14,235 in the benchmark and allowed the GLB to export, but did not clear the chart audit. Hank's retry changed upper-finish uncovered faces from 2,548 to 782; Banister already returned a GLB on the original run. These are geometric chart counts, not visible coverage percentages. Plan-sourced door staging/toggle and per-chart repair remain incomplete; the old optional door poses were not enabled.

## Room-face and shell retest (cached vector plans)

| House | Fresh parse | Physical room polygons | Labels in a face / extracted | Chromium reach (upper) | First W | Validation P/F/S |
|---|---:|---:|---:|---:|---:|---:|
| Hank | 3.1 s | 23 | 15/18 | 3/23 (0/14) | 5.87 ft | 4/5/3 |
| Banister | 1.0 s | 10 | 21/25 | 2/10 (0/5) | 5.87 ft | 5/4/3 |
| Live Oak | fresh DXF, separate editor walk | 27 editor spaces | — | 27/27 (17/17) | 5.85 ft | 24/3/7 (owner 16/1/6) |

This is not a connectivity pass for the permit-generated homes. Wall and opening geometry now defines a physical face instead of dividing space at label bisectors. This recovers Banister's garage and the living/dining/kitchen space (its expanded shell is marked provisional), but it also exposes private-room labels sharing a leaked face. A label inside a face is not proof that its room is correctly bounded or that the walker reached that part of the face. Hank has 13 extracted labels still failing route acceptance; Banister has 16. Neither house has a complete registered stair assembly; both upper sheets show return flights, so extending a single visible tread bank is wrong. Live Oak retest used the default editor for walking and fresh DXF with cached facade/site inputs for validation. No release or independent wall-overlap pass claimed.

## Registered return-stair and room-boundary retest

| House | Fresh parse | Spaces reached | Upstairs reached | Labels assigned | Validation P/F/S |
|---|---:|---:|---:|---:|---:|
| Hank | 5.1 s | 4/27 | 1/18 | 15/18 | 3/6/3 |
| Banister | 1.6 s | 4/12 | 2/7 | 21/25 | 4/5/3 |
| Live Oak | default editor walk; existing fresh DXF validation bundle | 27/27 | 17/17 | — | 24/3/7 (owner rows 16/1/6) |

Both permit models now walk upstairs from the ground-floor spawn without changes to the walker. Hank pairs plans p3–4 and uses 19 risers across the p5–7 datum; Banister pairs p5–6 and uses 18 risers across the p10–11 datum. This is local stair registration, not independent facade verification. The first W traveled over 5.8 ft on each model. The test still fails full entry-to-room acceptance; no release. Repaired face boundaries are provisional, not inferred doorways. See `build/stair-pass/{hank,banister}/walk_route.json` for reached locations and unreached IDs and labels.

- Hank: ground unreached r0_1 (garage) and r0_2/4/5/6/7 (unlabelled); upper r1_0 (loft/halls), r1_1/2/3 (bedrooms), r1_4 (closet), r1_6 (bath/linen), and r1_7–17 (unlabelled). The walk stops at geometry immediately beyond the stair exit; the connected route into the upstairs hall is not verified. Ground apertures into remaining faces still need reconciliation.
- Banister: ground unreached r0_1 (office/bath/closet still merged), r0_3/4 (unlabelled); upper r1_2/3/4 (bath and bath/closet), r1_5 (unlabelled), and r1_6 (laundry). The walk can enter two upper faces, but no traversable apertures into the remaining faces are verified. The remaining pinches have not been individually attributed to a specific source jamb or false wall.

