# Hank and Banister walk blockers

Measured on new Chromium runs of the editable models with production collision and a real first W press. Room counts refer to parsed floor polygons, not an independently complete room inventory. The floor plans are Hank permit pp. 3–4 and Banister pp. 5–6; the corresponding PDF overlays and route JSON are in `build/walk-debug/{hank,banister}`. No release.

| House | Baseline reached | Retest reached | Upstairs baseline → retest | First W | Unreached/unassigned parsed labels |
|---|---:|---:|---:|---:|---:|
| Hank | 4/27 | 8/26 | 1/18 → 5/17 | 5.87 ft | 13 → 7 |
| Banister | 4/12 | 8/16 | 2/7 → 6/9 | 5.87 ft | 16 → 8 |
| Live Oak | 27/27 | 27/27 | 17/17 → 17/17 | 5.88 ft | Not evaluated on the legacy path |

## Confirmed fixes

- **Hank p. 4, stair to hall:** full-height parsed wall `w1_182` at x 50.876 ft crossed the return flight's exit (top riser at x 51.372 ft). The parser paired stair-terminal ink with an off-flight parallel stroke and merged the result with a neighboring wall run. A ray at y-plan 27.13 ft hit that collider; the room-face generator also left no floor immediately under the falsely occupied strip. Dropping only the collider did not reach the hall. Trim the wall only where the tread terminal and raw face strokes establish the exit and recompute room support. The retest independently walked from spawn through the hall/loft and into all three upstairs bedroom polygons.
- **Banister p. 5, two missing swing cuts:** the wall-run pairing discarded short wall returns at the two swing symbols. Raw jambs give x 42.81 ft over y-plan 11.45–14.12 ft and x 47.10 ft over y-plan 11.63–13.97 ft. Two matching jambs, outward returns and a swing now define the openings independently of minimum wall-segment length. The same rule was exercised on the six upstairs door symbols. The short-return fixture reproduced the omission; a separate stair fixture preserves a real wall when the terminal-ink evidence is absent.

## Remaining frontiers, by room ID

The following are measurements from the nearest reachable point to each room boundary, not assertions that the nearest wall is the intended access doorway. A wall can be legitimate and the actual intended door around the corner. Where both a wall and a floor gap were observed, the second does not prove an independent error: room faces are deliberately set back from solid walls. `build/walk-debug/frontier.txt` preserves the contact coordinates in model feet and cross-aperture controls.

| House / floor | Unreached space | First wall contact on shortest probe |
|---|---|---|
| Hank ground | r0_1 garage | w0_172 |
| Hank ground | r0_2 | w0_5 |
| Hank ground | r0_4 | w0_163 |
| Hank ground | r0_5 | w0_156 |
| Hank ground | r0_6, r0_7 | w0_4 |
| Hank upper | r1_4 walk-in closet | w1_1 |
| Hank upper | r1_5 primary bath/linen | w1_177 and w1_186; p. 4 calls out barn doors on a single track nearby. This is not a swing-arc doorway; the two tracks/jambs still need reconciliation. |
| Hank upper | r1_6 | w1_25 |
| Hank upper | r1_7 | w1_193 |
| Hank upper | r1_9 | w1_172 |
| Hank upper | r1_10 | w1_0 |
| Hank upper | r1_11 | w1_174 |
| Hank upper | r1_12 | w1_2 |
| Hank upper | r1_13, r1_15 | w1_89 |
| Hank upper | r1_14 | w1_191 |
| Hank upper | r1_16 | No wall contact; no floor ray return at x 67.10, y-plan 27.00 ft |
| Banister ground | r0_2 office/bath/closet (merged) | w0_10; do not treat its three labels as separate verified rooms |
| Banister ground | r0_3, r0_6 | w0_58 |
| Banister ground | r0_4 | w0_63 |
| Banister ground | r0_5 | w0_6 |
| Banister upper | r1_0.1 | w1_7 on the nearest probe; the polygon is an unlabeled ~0.1 sq ft stair-cut fragment, not evidence of a physical room |
| Banister upper | r1_5 bath | w1_122 |
| Banister upper | r1_6 | w1_3 |

Nearest-contact tally on the remaining 26 polygons: 24 wall-plus-floor-gap, one wall-plus-gap for the likely non-room stair-cut fragment (counted separately), and one floor-gap-only. This is **not** a root-cause class tally. The two source-confirmed repair classes above are one false stair-exit wall and two omitted swing doors. No remaining room is excused as intentionally inaccessible.

A floor-only diagnostic (not a production change) held Banister's walls constant and added a continuous temporary support mesh. It raised 8/16 to 11/16, reaching `r0_2`, `r0_3` and `r0_5`. The new route into the merged office/bath/closet face squeezed through a narrow gap between `w0_6` and `w0_10` near plan x 49.22 ft, crossing a strip with no normal floor support. That does not verify the gap as the actual entrance. Plan p. 5 independently shows a 4 ft 6 in entry swing that exceeds the current swing detector's size range; the swing alone does not establish both jambs. Do not replace the real floor or cut the flanking walls based on the support-only run.

The broader training scoreboard preserved mean label recall across Hank, Banister and Herndon (0.8673), but regressed its only available dimension-based area metric, Banister, from 1.8767 (three samples) to 2.01 (five samples). Merle produced zero parsed floors, so it provides no transfer evidence.

## Retest: short wall returns and wide entry

- **Area regression (Banister p. 6):** the new carrier for the 2½ ft swing near PDF x 1325.36 pt kept the aperture but lost the two short flanking wall returns. The resulting discontinuity connected the primary bedroom to adjacent circulation: its face occupied 472.0 sq ft and was newly compared on its own against the 96 sq ft callout. The prior face was a merged 548.5 sq ft face with two callouts, excluded by the unchanged scoring rule. Restore the common drawn length of both faces beside a proven jamb, not an arbitrary gap seal. With plan/elevation pages supplied, the primary face is now 271.2 sq ft. Auto-detected parser area error is **1.7719 on five samples**, below the pre-regression 1.8767, with label recall still 21/25. This is a recovered metric, not proof the room areas are accurate.
- **Wide swing (Banister p. 5):** the 4 ft 6 in swing is at PDF x 1687.04–1697.60 pt across y 988.28–1069.28 pt. Both drawn jambs and outward returns independently verify the opening. Wide curved candidates require measured jambs; they cannot fall back to a nearby wall or remove a leaf-like wall without them. Chromium reached the added ground-floor face. The office/bath/closet face is still unreachable; this entry does not prove that separate route.

| Editable walk | Control | Short returns | Wide entry after short returns |
|---|---:|---:|---:|
| Banister total | 8/16 | 9/17 | 10/18 |
| Banister upstairs | 6/9 | 7/10 | 7/10 |
| Hank total | 8/26 | identical plan geometry | 8/26 |
| Hank upstairs | 5/17 | identical plan geometry | 5/17 |
| Live Oak default editor | 27/27 (17/17 upstairs) | unchanged code path | unchanged code path |

Hank's parsed geometry was unchanged by the two rules (15/18 labels; no scoreable areas); Herndon retained 26/28 labels and the same wall-overlap and doorless counts (no scoreable areas). Live Oak's DXF validation bundle reran at 24/3/7. Browser acceptance is still red for the generated homes. Banister's current remaining polygons are `r0_2`, `r0_4`–`r0_7`, `r1_1.1` (stair-cut sliver), `r1_6` and `r1_7`; its eight unreached/unassigned labels are unchanged. Keep the source-label gate and do not interpret a newly separated polygon as an additional named room. No release.

**Next causes, isolated but not repaired.** The new Banister route ends on the porch side, not at the office. At the closest section the office face ends near plan y 14.2 ft, while the reachable porch starts near y 15.6 ft; walls `w0_10` and `w0_11` occupy the intervening band. Neither closest wall nor the experimental support-only squeeze proves the office's actual aperture. On Hank p. 4, the barn-door callout is next to real wall gaps between drawing stations y 915.5–961.3 pt and y 1075.3–1121.0 pt at x 936.95–942.20 pt; the nearby tracks/leaf outlines are separately drawn. The parsed wall pairs merge some of this linework back across the gaps. Match the tracks and both jambs before cutting any wall. A scratch-only broad layer exclusion reduced Hank's inferred walls from 423 to 143, but also dropped two extracted labels and merged an upstairs bedroom into the hall. Reject it; compare the exact ink contributing to each blocked doorway instead. A narrower trial removed dimension-layer white knockout rectangles only inside swing bounds. It eliminated `w1_120`, the false solid about 0.9 ft beyond Hank door `o1_0`, without changing the tracked label/area numbers, but the real browser still reached exactly 8/26 with the same unreached spaces and labels. That filter was not kept: the annotation was a real collider, but removing it did not establish an end-to-end route.

## Door callout and independent area retest

Banister's 177.19% median was based on opening dimensions, not room dimensions. At the verified 18 pt/ft scale, the five legacy comparisons were 178.1/48.0 (merged office/bath/closet vs `6'x8'`), 266.1/96.0 (primary bedroom vs the `12'x8'` slider), 180.6/60.0 (bedroom vs `7'6x8'`), 118.4/48.0 (bedroom/closet vs `6'x8'`), and 104.8/42.0 (primary bath vs `6'x7'`). Both axes of pp. 5–6 agree with written dimension runs within 0.14 in; no geometry rescale was made. The old parser used text containment and a minimum-size filter, neither of which established what was being measured.

Bare opening strings no longer enter the area answer key. `permit_room_controls.json` supplies two independently traced, revision-pinned controls per house. `house.json` includes each matched or unmatched control in `room_size_checks`, including the PDF page, raw face rectangles, label anchor, model area and error. These are comparisons to permit geometry, not field measurements. The scoreboard's unchanged 5-ft-per-axis sample threshold omits the Herndon closet, which remains visible in the detailed checks.

| House | Model vs plan face area (sq ft) | Median area error (scoreboard) | Label recall | Chromium reach (upstairs) |
|---|---|---:|---:|---:|
| Hank | Bedroom 2 143.1 / 152.31; walk-in closet 72.4 / 81.30 | 8.50% (2) | 15/18 | 11/27 (7/17) |
| Banister | Closet 45.0 / 46.43; laundry 25.5 / 38.32 | 18.27% (2, new references) | 21/25 | 11/19 (8/11) |
| Herndon | Bed 3 155.3 / 161.14; closet by Bath 2 21.0 / 24.53 | 3.62% (1) | 26/28 | Not retested |

Hank's two upper `2680` openings use measured jambs and wall returns, not the adjacent sliding leaves or tracks. The walk now reaches the primary bath and walk-in closet; garage, entry, porch and the upper linen label remain unresolved. Banister's schedule and jambs corroborate two upper openings (tags 18 and 12); its merged ground-floor office/bath/closet is still blocked. The primary closet, balcony and one upper bath label also remain unresolved. Parsed polygon counts change when faces separate; they are not a complete room inventory. Live Oak held 27/27 (17/17 upstairs) and fresh DXF validation held 24 pass / 3 fail / 7 skip. No release.

## Bypass doors, partial swings and separate duplex units

| House | Chromium reach before → after | Upper before → after | Labels assigned before → after | Matched independent areas; median |
|---|---|---|---|---|
| Hank | 11/27 → 13/28 | 7/17 → 7/17 | 15/18 → 17/18 | 4/4; 7.70% unchanged on the same four controls |
| Banister | 11/19 → 12/21 | 8/11 → 10/12 | 21/25 → 21/25 | 2/4 → 4/4; 18.27% unchanged on the original two, 7.24% across four |
| Herndon | Not run | Not run | 26/28 → 26/28 | 2/2; unchanged (one is below the scoreboard's size cutoff) |
| Live Oak | 27/27 | 17/17 | Legacy editor path | Fresh DXF validation 24 pass / 3 fail / 7 skip |

- **Hank:** `BIPASS` callouts and matching structural jambs distinguish the rough opening from thin panel/track ink. Recovered two 4 ft 2 in gaps at PDF x 710–715 pt on p3 and one 6 ft 2 in gap at x 1215–1220 pt on p4. The two new reached polygons are unlabeled, not verified additional named rooms. The p4 `5080 BIPASS` still has competing light jamb strokes; the garage's `3080` and remaining linen annotation are not resolved.
- **Banister:** The arcs for p5 doors 9 and 10 show only a partial swing; their bounding boxes were too small for the quarter-circle detector. The p2 schedule, partial curve and measured p5 jambs at y 1153.88–1196.00 pt and y 1218.08–1260.08 pt recover separate office, closet and bath faces. The upstairs bath and previously merged closet polygons are reached. The ground office suite is still **not** reached: the walker stops on the near side of a continuous drawn partition before door 7/8, and adding test-only floor support changed nothing. Do not cut that partition based on proximity.
- **Area checks:** Added revision-pinned clear-face traces for Hank's primary bedroom and bedroom 3, and Banister's ground office and closet. Banister office is 139.0 vs 143.84 sq ft; closet 10.9 vs 12.26 sq ft. Matched area is not a navigation pass.
- **Merle:** Automatic dedicated sheet selection goes from zero floors to two separate two-floor outputs (A pp8–9; B pp10–11). `duplex.json` indexes `unit-a/house.json` and `unit-b/house.json`; `--unit A` emits a single-unit `house.json` for downstream tools. The printed scale is read, not assumed. No browser reach or area certification; Unit A's ground footprint still has zero assigned labels and both units contain incomplete room segmentation. Do not treat the separate outputs as a combined registered building.

Local run evidence: `build/room-next/`. Door and duplex tests include missing-jamb, missing-arc, mixed-unit and larger disconnected linework controls. No release.

## Garage fire door and separate duplex browser checks

| Editable model | Reached | Upstairs | Assigned permit labels | Independent room areas |
|---|---:|---:|---:|---|
| Hank | 14/28 (was 13/28) | 7/17 | 17/18 | 4/4; 7.70% median, unchanged |
| Banister | 12/21 | 10/12 | 21/25 | 4/4; 7.24% median, unchanged |
| Merle A | 1/11 | 0/5 | 7/8 extracted; 0 ground | Unscored |
| Merle B | 1/13 | 0/6 | 5/11 extracted | Unscored |
| Live Oak | 27/27 | 17/17 | Legacy editor | DXF 24 pass / 3 fail / 7 skip |

- **Hank p. 3:** The `3080 FRSC` garage-to-house door is offset from its rotated callout and only a partial arc is printed. The thick structural jambs at x 1408.25–1416.50 pt and y 913.16–970.16 pt establish a 3 ft 2 in rough aperture, rather than the nominal 3 ft leaf. The room is now reachable in Chromium from the normal spawn. This does not verify the overhead door. The synthetic test removes the arc as a negative control.
- **Hank p. 4:** The blocked face near the `5080 BIPASS` is a plausible closet, but the light frame strokes have competing extents and the two structural returns do not flank the opening conventionally. Leave it uncut. First-contact probes for the ten blocked upper polygons found four against the exterior wall band (`r1_7`, `r1_9`, `r1_11`, `r1_12`), three meeting other walls (`r1_6`, `r1_14`, `r1_15`), two support-only transitions (`r1_13`, `r1_16`) and one distant face (`r1_10`, with support ending well before it). These are contact classes, not confirmed room identities or repair instructions. `36\" H. LINEN` does not establish a walkable room.
- **Banister p. 5:** The nearest blocker `w0_6` is not a continuous structural partition: its two horizontal source strokes are dimension runs at y 1055.60 and 1071.44 pt with witness lines and slash ticks. Doors 7 and 8 themselves remain clear on a cross-aperture probe. A generic dimension-ink exclusion enabled a route inside the suite, but erased main-floor coverage and dropped entry-to-upstairs access (3/19 from the resulting spawn). Rejected; separate annotation filtering for wall collisions from evidence for floor-envelope construction before keeping a fix.
- **Merle pp. 8–11:** Ran Chromium and a real W press for each unit, followed by collision-aware route search, separately. Neither build has a generated connecting stair, and both stop on the ground level. Unit A p. 8 selected a long linework component with no room labels inside its enclosed footprint; a competing open component intersects genuine room labels but is not sealed. `STG.` is now extracted as a source label, but it still cannot be assigned to a valid face. Do not copy labels to nearest fragments or treat the extracted counts as the full source inventory.

New run artifacts: `build/room-suite/`, including `new-hank/walk_route.json`, `banister/walk_route.json`, `unit-a/walk_route.json` and `unit-b/walk_route.json`. Herndon retains 26/28 assigned and both traced room results unchanged (only one meets the scoreboard size cutoff); no new Herndon walk. No release.

## Shared dimension and tread detectors

Fresh vector parses and Chromium walks from normal spawn, `build/detector-suite/before` and `final`. Live Oak uses the default editor walk plus a fresh measured DXF parse/validation, not the permit preview.

| Model | Reached before → after | Upstairs before → after | Assigned extracted labels | Median independent face error |
|---|---:|---:|---:|---:|
| Banister | 12/21 → 16/20 | 10/12 → 10/12 | 21/25 unchanged | 7.24% unchanged (4) |
| Hank | 14/28 → 14/28 | 7/17 → 7/17 | 17/18 unchanged | 7.70% unchanged (4) |
| Herndon | 5/24 → 5/24 | 0/14 → 0/14 | 26/28 unchanged | 9.01% unchanged (2; one below scoreboard area cutoff) |
| Merle A | 1/11 → 1/11 | 0/5 → 0/5 | 7/8 unchanged | Unscored |
| Merle B | 1/13 → 1/13 | 0/6 → 0/6 | 5/11 unchanged | Unscored |
| Raleigh | 1/20 → 1/20 | 0/8 → 0/8 | 20/22 unchanged | Unscored |
| Live Oak | 27/27 → 27/27 | 17/17 → 17/17 | Default editor path | DXF 24 pass / 3 fail / 7 skip |

- Two witnessed slash ticks and a matching written dimension identify a baseline. Both faces need to classify as dimension chains to remove an inferred interior wall; a structural pair, envelope wall, or opening host is protected. Early global deletion failed the Banister ratchet (3/20, none upstairs), so the parser keeps envelope and portal selection separate from removal of the interior solid. Banister's source-backed false wall is gone and the office, bath and closet can be reached. Do not count a changed room denominator as an additional room recovered.
- Regular station chains reject irregular stripes and recover the 19-station bank on Merle A p8 and a 15-station bank on Merle B p11 despite interleaved ink. Raw candidates are sheet coordinates, not registered stair geometry. Merle A still has no usable ground envelope at the bank; neither unit has a verified connection (direction, story rise and destination opening are not jointly established). No upstairs routes were credited. Hank/Banister kept the registered return assemblies. Missing or ambiguous stair evidence elsewhere remains unresolved; the detector does not generalize to raster, winders, or arbitrary angled banks in this change.
- Permit parse times ranged from 2.3 to 10.2 seconds per model in the parallel run; first W press moved at least 3.89 ft in every model. The walk is collision evidence, not a full plan accuracy check. No publication.

## Registered straight flight and seven-model walk rerun

Fresh bundles and Chromium walk reports: `build/detector-suite/connected-final/`. Live Oak DXF was regenerated separately in `connected-flight/dxf/` (24 pass, 3 fail, 7 skip, unchanged). Each normal spawn passed the real first W input (at least 5.86 ft). The remaining route search uses the editor's collision solver; the denominators are parsed polygons, not an independent count of physical rooms.

| Model | Reached before → after | Upstairs before → after | Assigned extracted labels | Independent room area error |
|---|---:|---:|---:|---:|
| Banister | 16/20 → 16/20 | 10/12 → 10/12 | 21/25 → 21/25 | 7.24% (4), unchanged |
| Hank | 14/28 → 14/28 | 7/17 → 7/17 | 17/18 → 17/18 | 7.70% (4), unchanged |
| Herndon | 5/24 → 5/24 | 0/14 → 0/14 | 26/28 → 26/28 | 9.01% (2), unchanged |
| Merle A | 1/11 → 7/11 | 0/5 → 4/5 | 7/8 → 17/17 | Unscored |
| Merle B | 1/13 → 4/16 | 0/6 → 0/5 | 5/11 → 13/15 | Unscored |
| Raleigh | 1/20 → 1/34 | 0/8 → 0/14 | 20/22 → 20/21¹ | Unscored |
| Live Oak | 27/27 → 27/27 | 17/17 → 17/17 | Default editor | DXF 24/3/7 |

¹ Raleigh gains `COAT CLOSET` and `MUDROOM` assignments, loses `DINING` assignment, and drops `OUTDOOR LIVING` from extraction. The unchanged assigned count is not unchanged coverage; this metric correction does not pass the walk or label-transfer gate for Raleigh.

- **Merle A:** pp. 8–9 have a full 19-station bank and a uniquely matching partial bank ending at a drawn cut. The p12 dimension between finished floors is 11 ft 8 in. The tool places 18 treads plus the upper floor as the 19th rise and cuts the upper slab at the documented bay. In Chromium the walker reached four upstairs polygons from normal spawn. Stair-local fit is not independent facade registration. The repaired ground envelope is provisional; the previously preferred component was mostly garage-side linework, not the labeled living space.
- **Merle B:** bounded envelope recovery and measured swing-to-rough-jamb matches recover four ground routes; upstairs is still blocked. On p10 only five consecutive full-width tread marks (1276–1336 pt) were corroborated in the ground bank; p11 has 15 and a cut mark. No accepted lower-to-upper registration; no guessed risers or opening.
- **Raleigh:** native marked dimensions on both axes of pp. 8–9 establish 9 pt/ft, not the title's 18 pt/ft. Elevations pp. 12–13 give 11 ft 6 in floor-to-floor. The scale correction finds 11 upper stair stations but no matching complete lower flight. From the corrected kitchen spawn the production solver visited 9,366 cells but only one room polygon; no non-window ground portals were recovered. The nearest ground boundary probes stop near the guest bedroom, bath, and mudroom; the closest wall station does not establish a doorway. Whole-sheet ink exclusions erased labeled rooms and were rejected. No ground walk improvement credited.
- **Herndon:** elevations pp. 7–9 give 10 ft 10 in; the lower plan shows clipped/split tread strokes near the stair and the upper plan has an orthogonal partial flight. No validated matching assembly. Loosening swing matching across all export types also nudged a held-out Hank room area, so the finish-offset recovery remains limited to dedicated unit sheets.

## Hank raster control: phantom vector counterparts (not walk measurements)

The frozen vector baseline includes inferred pairs with no corresponding pair of raw strokes. In the 200-DPI page frame, p3 has a ~10-ft vertical reference at x=4904.9 px, y=2554.8–3067.0 px; p4 has an ~8-ft vertical reference at x=1811.9 px, y=2559.8–2958.8 px. Neither has continuous collinear vector strokes at either predicted face (checked against raw PDF paths, not the extracted wall list). Likewise the repeated short p4 pairs near x=2033/2072 and x=5100/5139 have one raw stroke each, at the shared position, not two faces per pair. These are bugs in the inferred vector wall inventory as a raster answer key, not evidence that the raster reader should add a wall. Keep them in the frozen score until separately traced and adjudicated; a missing stroke at the inferred station does not prove there is no wall elsewhere nearby.

By contrast, p3's vertical band around x=3354.5 px and p4's horizontal run near y=3390.1 px have both dark outlines and a gray core in the raster. Contrast-edge extraction recovers 69% and 83% of those frozen runs within 2 in, from 0% before; it does not bridge unprinted gaps.

## Scale-aware jambs, pocket doors and quarter-turn stairs

Fresh Chromium/production-collision routes from normal spawn (`build/detector-suite/walk-pocket/`). Counts are parsed spaces, not a complete source inventory.

| Model | Total before → after | Upstairs before → after |
|---|---:|---:|
| Live Oak | 27/27 → 27/27 | 17/17 → 17/17 |
| Hank | 14/28 → 15/28 | 7/17 → 8/17 |
| Banister | 16/20 → 16/20 | 10/12 → 10/12 |
| Herndon | 5/24 → 5/24 | 0/14 → 0/14 |
| Merle A | 7/11 → 7/11 | 4/5 → 4/5 |
| Merle B | 4/16 → 4/16 | 0/5 → 0/5 |
| Raleigh | 1/34 → 1/34 | 0/14 → 0/14 |

- **Hank:** Bath 4 was the largest blocked upstairs face (43.3 sq ft). P4's gray caps and adjacent pocket leaf bracket a 30-in rough opening for a nominal 28-in leaf at x 1734.20–1739.45 pt, y 1032.37–1077.37 pt. The vector parser had turned the door band into wall `w1_239`. The recovered opening reaches `r1_6` from spawn; p4's abbreviated `BA. 4` still is not assigned as a source label. Other blocked faces include a second plan-marked bath, a bypass-door closet, fixture/ledge fragments and exterior dimension-band fragments; do not count all ten as omitted doors.
- **Raleigh:** The fixed 4-point intake filter discarded thin jambs at 9 pt/ft. Real-foot thresholds and a two-jamb/four-return rule recover three downstairs structural apertures. They are not swing-door identifications. The openings are outside the spawn-connected room polygon; reach is unchanged. `DINING` remains outside the selected shell and `OUTDOOR LIVING` is still not represented, so the earlier source-label coverage gap remains open.
- **Herndon:** Added measured quarter-turn assembly support; the existing two-bank return path still passes. On pp. 4–5 the lower bank is clipped at the cut; the top shows an orthogonal run and landing. The recovered candidate has only 16 witnessed rises, yielding 8.125 in over the documented 10 ft 10 in. It did not pass the existing 6–8 in evidence band; no assembled flight or new route was credited.
- **Merle B:** The shared bank orientation and ~57-pt width agree; no rotation or mirror is needed to superimpose the stair axes. P10 has five visible stations at 15-pt pitch; p11 has the longer opposing view with a cut at x 1132.29–1160.79 pt. The visible lower span does not establish a unique along-flight correspondence or total risers. P12 has unit-specific sections, but no validated section-to-plan stair tie was used. No speculative whole-story offset or void cut.

Extracted label counts/assignments and all existing traced area checks held relative to `connected-final`. Raleigh and both Merle units remain unscored for area. Fresh Live Oak DXF validation: 24 pass / 3 fail / 7 skip, unchanged. No release.

## Scheduled swing doors on dimension-only plans

Fresh Chromium builds (`build/detector-suite/schedule-pass/`) from normal spawn. Each moved at least 5.86 ft on the first real W press. Routes use production collisions. Totals are parsed spaces, not a permit room inventory.

| Model | Total before → after | Upstairs before → after |
|---|---:|---:|
| Live Oak | 27/27 → 27/27 | 17/17 → 17/17 |
| Hank | 15/28 → 15/28 | 8/17 → 8/17 |
| Banister | 16/20 → 16/20 | 10/12 → 10/12 |
| Herndon | 5/24 → 5/24 | 0/14 → 0/14 |
| Merle A | 7/11 → 7/11 | 4/5 → 4/5 |
| Merle B | 4/16 → 4/16 | 0/5 → 0/5 |
| Raleigh | 1/34 → 2/34 | 0/14 → 0/14 |

- Raleigh was not frozen at spawn. The normal kitchen spawn passed W before and after. The numeric-only door-schedule reader missed p6 alphanumeric tags and separate height/width cells. Binding those tags to p8 structural jambs and the wall returns opens the guest bedroom from spawn, notably at the SW2 aperture at x 501.60–506.64 pt, y 572.64–596.64 pt. The guest bath remains unreachable. The earlier Dining assignment and Outdoor Living extraction gaps remain; no existing label assignments or traced room-size scores were lost. Raleigh and both Merle units still lack independent area controls.
- Herndon pp. 4–5: the apparent 16-rise path has six terminal-inclusive station lines on the upper leg, not six intermediate treads. The line beyond DN at y 929.16 pt is the 3-ft-6-in width dimension (two witness lines and slash ticks), not another nose. The white turning landing shows no independently witnessed split rise. Elevations separately identify a bedroom level 18 in above Level 1, but that is not established as the start of this flight. Do not add a seventeenth rise merely to pass the height gate.
- Merle B: p10 starts showing a five-line sequence at x 1276.04–1336.04 pt and p11 shows a 15-line bank and a cut at x 1132.29–1160.79. The 3-ft-2-in width and 10-in pitch match, but neither the dedicated nor composite sheets provide a verified full flight and the visible p12 exterior sections do not expose the missing stairs. Do not use the Unit A riser count or cut the Unit B slab on this evidence alone.
- Hank: independently witnessed the full-width painted bypass knockout at p4 x 1776.20–1781.45 pt, y 1106.27–1199.27 pt, with gray end caps and offset slide leaves; the test detector recovered a 62-in rough aperture for the nominal 60-in callout. The candidate reached 16/29 (9/18 upstairs), but worsened Bedroom 3's traced area error from 7.88% to 8.09% (174.8 → 174.4 sq ft vs. 189.75 sq ft). Rejected under the per-room ratchet. Chase and seat outlines on the nearest other blocked routes are not doors.

## Section evidence audit and bypass enclosure

| Model | Spawn reach before → after | Upstairs before → after |
|---|---:|---:|
| Live Oak | 27/27 → 27/27 | 17/17 → 17/17 |
| Hank | 15/28 → 16/29 | 8/17 → 9/18 |
| Banister | 16/20 → 16/20 | 10/12 → 10/12 |
| Herndon | 5/24 → 5/24 | 0/14 → 0/14 |
| Merle A | 7/11 → 7/11 | 4/5 → 4/5 |
| Merle B | 4/16 → 4/16 | 0/5 → 0/5 |
| Raleigh | 2/34 → 2/34 | 0/14 → 0/14 |

- **Hank:** p4's painted knockout, two caps, two offset leaves and 5080 callout identify the 62-in rough opening. Rendering the opening replaces offset wall pairs; reusing those replacement jamb caps for room boundaries caused the Bedroom 3 regression. Preserve the partition in the room-boundary pass only. Admit the separately enclosed, 12.0-sq-ft face adjacent to the aperture only if it does not overlap existing rooms. Chromium reached it from the normal spawn. Bedroom 3 remains 174.8 sq ft modeled vs. 189.75 traced (7.88% error); all four Hank controls and all extracted/assigned label counts are unchanged. Removing one painted leaf rejects the new portal. Hank's 19-equal-riser and 10-in tread callout (pp. 3–4) is a positive evidence control, not transferable to another house.
- **Herndon:** pp. 7–9 give 10 ft 10 in between main levels and identify the separate bedroom datum. The OCR-visible stair detail on p14 is a concrete reinforcing detail, not a dimensioned profile tied to the interior quarter turn. No verified riser count/height pair or evidence tying the stair foot to the bedroom level; the earlier 16-rise candidate remains rejected.
- **Merle B:** p12 includes dedicated east and west exterior sections/elevations, but neither supplies the stair start, riser count or full profile. The 11-ft-8-in written dimensions supported elsewhere on p12 do not establish Unit B's run; do not present the shared story-height inference as a Unit B-specific stair measurement. The dedicated plans still corroborate the 10-in pitch and 38-in bank width only. No Unit A count carried over.
- **Raleigh:** p9's attic section and pp. 12–13 corroborate 11 ft 6 in to Level 2, but do not show the missing Level 1-to-2 flight/profile or riser schedule. OCR of the structural sheets did not yield a verified riser count. On the guest bath opening, p8 shows the SW3 swing and 21.12-pt structural span (y 570.36–591.48, x 388.56–392.16). At its north end the outer wall return is only 1.92 pt and terminates at a T; the axis stroke intake drops it, while a continuous gray fill remains across the door. The schedule matcher therefore cannot establish both returns and the fill survives as a solid. No guest-bath or stair route credited.

Fresh browser reports: `build/detector-suite/section-final/` (controls) and `build/detector-suite/hank-keep/` (Hank). Live Oak DXF validation remained 24 pass / 3 fail / 7 skip. No publish.

## Ground-floor door schedule audit

| Model | Downstairs before → after | All parsed spaces before → after | Upstairs after |
|---|---:|---:|---:|
| Live Oak | 10/10 → 10/10 | 27/27 → 27/27 | 17/17 |
| Hank | 7/11 → 7/11 | 16/29 → 16/29 | 9/18 |
| Banister | 6/8 → 6/8 | 16/20 → 16/20 | 10/12 |
| Herndon | 5/10 → 5/10 | 5/24 → 5/24 | 0/14 |
| Merle A | 3/6 → 3/6 | 7/11 → 7/11 | 4/5 |
| Merle B | 4/11 → 4/11 | 4/16 → 4/16 | 0/5 |
| Raleigh | 3/20 → 8/20 | 3/34 → 8/34 | 0/14 |

Chromium from normal spawn (`build/detector-suite/schedule-final/`): first W ≥5.86 ft. All extracted/assigned label totals and 10 independently traced room-area checks held. Raleigh and both Merle units remain unscored for area. Fresh Live Oak DXF: 24 pass / 3 fail / 7 skip, unchanged.

- Raleigh p8 / p6: **17 recognized downstairs mark occurrences linked to schedule entries, 9 retained tag-backed apertures (4 new), 8 unresolved.** The new cuts are two SW1 and two SW2. The short painted SW1 returns restore mudroom/laundry access; the offset SW2 cut restores coat-closet access. The browser also reached the mechanical room and one unlabeled face for the first time. Unresolved: OG1 twice, P1, GS1, P2, BC2, west SW3 and SL.1. P1/P2 are split-jamb pocket symbols, not a full-depth swing-jamb pair; GS1 crosses a thicker exterior band. Do not invent complete jambs from a panel width.
- Banister p5 / p2: **8 numeric bubbles recognized with schedule entries, 5 explicitly attributed cuts, 0 new cuts.** Marks 2, 7 and 8 lack an explicit schedule-to-retained-cut attribution; the count does not say whether they already have an untagged swing. The plain `1` outside the plan is not a door bubble. No separate readable schedule table in the selected Hank, Herndon or Merle permit sets; Hank has dimension callouts, and Live Oak uses measured DXF. Do not count those sources as zero doors or claim complete tag coverage.
- The offset-tag and paint-backed short-return fixes are independent of the general wall filter. Numeric notes are excluded from the audit; repeated marks are counted separately. A schedule optical match never makes a route pass.

### Remaining ground-floor probe triage

These are nearest-frontier wall/support leads, not necessarily the intended doors. A single collider removal in the Node control did not open Merle B Kitchen or the original Raleigh Mudroom. IDs below refer to the fresh door pass or to the same geometry in `schedule-audit-v2` for unchanged houses.

| Model | Still blocked: parsed face → first contact / suspected class |
|---|---|
| Raleigh | Primary bedroom `r0_1`, bath `r0_2`, powder `r0_12`: disconnected wing behind multiple partitions (including the SW2 north corridor; verify GS1/P1 and west SW3 before altering it); primary closet `r0_8`: fill/pairs beyond the reachable utility wing; `r0_4`: no nearest wall, support lead; `r0_5`: pair `w0_179`; `r0_6`: multiple walls/range; `r0_10`: pair `w0_1`; `r0_13`: fill `w0_194`; `r0_16`: multiple fill/pairs; `r0_17`: fill `w0_38`; `r0_18`: fill `w0_25`. Dining remains a separate envelope/label problem. |
| Herndon | `r0_1` Bed 1/Closet: clear nearest ray, inspect threshold/floor support; `r0_2` Porch: exterior wall `w0_2.j4.0`; `r0_7`: pair `w0_7`; `r0_8`: pairs `w0_39/w0_40`; `r0_9`: pairs `w0_58/w0_129/w0_289`. |
| Merle B | `r0_2` Kitchen: `w0_27` pairs a dimension baseline with nearby ink; removing collider alone gives 4/16, so support/envelope also needs verification; `r0_3`: pairs `w0_4/w0_38`; `r0_5`: `w0_13/w0_50`; `r0_6`: `w0_12/w0_43`; `r0_7`: `w0_16/w0_51`; `r0_8`: disconnected without a nearest wall contact; `r0_10`: `w0_23/w0_60`. |
| Merle A | `r0_3`: pairs `w0_12/w0_46`; `r0_4`: `w0_9/w0_47`; `r0_5`: `w0_11/w0_45`. All unlabeled; don't treat apparent fixtures or thin enclosed slivers as verified rooms. |
| Hank | `r0_3`: multiple pairs beyond frontier; `r0_6`: fill `w0_163`; `r0_7`: pair `w0_156`; `r0_8`: pairs `w0_24/w0_194`. All unlabeled. |
| Banister | `r0_5`: pair `w0_70`; `r0_6`: pair `w0_58`. Both unlabeled. |

No stair changes. Do not credit a source label, an inferred wall cut, and a walk as the same evidence.


## Short guest-bath jamb and quarter-turn winder evidence

| Model | Spawn reach before → after | Upstairs before → after |
|---|---:|---:|
| Live Oak | 27/27 → 27/27 | 17/17 → 17/17 |
| Hank | 16/29 → 16/29 | 9/18 → 9/18 |
| Banister | 16/20 → 16/20 | 10/12 → 10/12 |
| Herndon | 5/24 → 5/24 | 0/14 → 0/14 |
| Merle A | 7/11 → 7/11 | 4/5 → 4/5 |
| Merle B | 4/16 → 4/16 | 0/5 → 0/5 |
| Raleigh | 2/34 → 3/34 | 0/14 → 0/14 |

- **Raleigh SW3 (p8):** recovered both 1.92-pt north jamb returns only where each meets the perpendicular structural wall. Recovered the 21.12-pt (28.16 in) rough opening at x 388.56–392.16, y 570.36–591.48 pt; the rendered wall fill no longer closes it. Production collision search reaches the labeled guest bath `r0_11` from normal spawn. A different horizontal SW3 did not count as evidence for this aperture. Synthetic control rejects the same jambs when the short strokes lack a structural termination.
- **Herndon (pp4–5):** the p5 66-by-63-pt corner has a white landing knockout and segmented light diagonal hatch, matching the hatch palette/pattern elsewhere on the stair. No continuous structural diagonal divides the landing. The 16-rise candidate remains at 8.125 in per rise, outside the unchanged band. No seventeenth rise or slab cut was added.
- **Raleigh stair (pp8–9):** p8's red parallel diagonals at x 275.52–298.08/y 342.24–364.80 are also used in a small fixture elsewhere on the same sheet; they do not divide the stair bay. P9's 11 full-width upper stations at about 7.9 pt pitch have a break symbol near y 422–433; the visible adjoining orthogonal bank is by a separate `UP` marker. The section rise of 138 in does not tie those marks to a complete Level 1 departure or winder turn. No count or stair built.
- **Merle B (pp10–11):** five lower stations and fifteen upper stations spaced 15 pt with equal 57-pt bank width, but no independent along-run terminal registration. A 140-in working story rise and the unchanged 6–8-in band alone allow 18–23 rises; they do not pick a run. The partial chains can slide by a full 10-in pitch without breaking their spacing match, above the 2-in placement tolerance. The adjacent transverse lines are not proven start/clearance controls. No unique feasible position verified; no stair or upper void added.
- **Shared detector:** a drawn, enclosed quarter turn can now be split into ordered tread polygons by fully witnessed diagonal risers, with each accepted division adding one rise. Synthetic 16/17-rise, clipped diagonal and crossing-ink controls exercise the height gate and verify ordering; these do not establish a field count. Existing source labels and traced room areas on all three scored permit houses were unchanged. Fresh DXF with supporting site/facade inputs remained 24/3/7. Local evidence: `build/detector-suite/winder-verified/` and `winder-final/raleigh/guest-bath.png`. No publish.

## Downstairs aperture and floor-support retest

Fresh Chromium walks from normal spawn in `build/detector-suite/downstairs-baseline`, `downstairs-final` and `downstairs-hank-ratchet`. Counts are parsed floor polygons, not permit room counts. All ten traced room-area values held; the first W press moved at least 5.85 ft in the final models. No publication.

| Model | Downstairs before → after | Total before → after |
|---|---:|---:|
| Live Oak | 10/10 → 10/10 | 27/27 → 27/27 |
| Banister | 6/8 → 6/8 | 16/20 → 16/20 |
| Herndon | 5/10 → 5/10 | 5/24 → 5/24 |
| Merle A | 3/6 → 3/6 | 7/11 → 7/11 |
| Merle B | 4/11 → 4/9 | 4/16 → 4/14 |
| Raleigh | 8/20 → 8/20 | 8/34 → 8/34 |
| Hank | 7/11 → 8/11 | 16/29 → 17/29 |

- **Raleigh:** p6 GS1 explicitly says glass swing; p8 has two structural jambs x 339.36–348.12 pt at y 335.16 and 362.16 pt. The 11.68-in wall band exceeded the generic 11.4-in jamb-depth cap. The generated aperture is now 36 in, but lies behind the blocked primary-wing route. P1 shows two cheek returns on the pocket side at y 338.76 and a recessed leaf ending at y 343.32; the opposite jamb still lacks an independently validated matching full-depth return. Do not infer a rough cut from the leaf width. Dining remains unassigned. No new room credited.
- **Merle B:** p10's witnessed y 631.58 pt dimension paired with light ink at y 647.29 pt to form `w0_9` and `w0_27`. Rejecting that unsupported wall pair while keeping the shell mask reconnects the kitchen floor to the living/circulation face. The production solver on the same browser-spawned model reaches within 0.13 ft of the KITCHEN label; Chromium reaches its shared polygon. All eight extracted downstairs labels remain assigned and reachable by the browser's polygon criterion; no claim that the three labels on one polygon are three independently measured rooms. Upstairs still lacks a verified stair.
- **Herndon:** Bed 1's p4 aperture at x 883.21–937.29 pt is already cut. The cross-jamb support probe has no wall contact and no floor on the approach. The plan draws DN at the two tread lines y 1077.63 and 1098.66 pt beyond the jamb, and pp7–9 show a bedroom datum 18 in above Level 1. This is a raised-room approach, not a coplanar threshold. Do not flatten or bridge it with a continuous support slab; no change to stairs or credited route.
- **Merle A:** the three unreachable ground fragments contain only dimension text; their center probes fall in the dimension band alongside the garage. None establishes an omitted room or doorway. Existing ten extracted ground labels remain assigned; the garage is still grouped with kitchen/circulation, so that grouping is not evidence of independent garage access. No speculative cut.
- **Hank:** p3 `LDRY` was missed at label intake and the painted `2880` swing was missed because the leaf and rough jamb stations differ. Two gray caps, white knockout, nominal mark and swing establish the aperture at x 1309.25–1360.25 pt, y 976.67–981.92 pt. The 34-in rough gap (32-in leaf) opens the laundry in Chromium; removing a cap or swing rejects the synthetic copy. A first trial double-cut an existing bedroom route; the retained rule deduplicates overlapping apertures and preserves both guest-bedroom/office labels. Other unreached ground faces include the plunge-pool/pavers and pool equipment, not verified interior rooms.

## Evidence-backed room inventory and Raleigh pocket-door retest

A parsed face counts if it has a room label, an independent area trace, or a walk-width interior at a modeled door approach. The other 44 faces are retained in `uncounted_floor_faces` for audit and unchanged floor support; absence of evidence does not establish that every excluded polygon is an artifact. Mixed labels on one polygon still count once; separately unassigned source labels remain failures, not passes. The “before” column uses the cleaned inventory before P1, so removing scraps is not counted as improved access.

| Model | Old raw total | Counted ground reach before → after | Counted total reach before → after |
|---|---:|---:|---:|
| Live Oak | 27 | 10/10 → 10/10 | 27/27 → 27/27 |
| Hank | 29 | 8/8 → 8/8 | 17/17 → 17/17 |
| Banister | 20 | 6/6 → 6/6 | 16/16 → 16/16 |
| Herndon | 24 | 5/8 → 5/8 | 5/20 → 5/20 |
| Merle A | 11 | 3/3 → 3/3 | 7/7 → 7/7 |
| Merle B | 14 | 4/4 → 4/4 | 4/8 → 4/8 |
| Raleigh | 34 | 8/12 → 11/12 | 8/20 → 11/20 |

Raleigh p6 lists P1 as a nominal 36-in pocket door. P8 independently draws two pocket cheeks at y 338.76 pt, the projecting slide leaf, and the perpendicular jamb face at y 365.88 pt. At 9 pt/ft this yields a 36.16-in jamb span. The 5½-in dimension's white text backing also compiled into perpendicular solid `w0_121` across that span. Cutting the verified aperture alone left reach at eight; rejecting the matching dimension mask opened the primary bedroom, primary bath and powder from normal spawn. Removing one cheek, the leaf tip or the perpendicular return rejects P1 in the drawing mutation. P2 is still unresolved.

| Ground target still out of reach | Blocker / evidence limit |
|---|---|
| Raleigh primary closet `r0_8` | SW3 is modeled, but a second perpendicular-to-route pair `w0_106` sits inside the approach, on the white backing of the p8 `10′–8¼″` dimension. A separate west SW3 is also unresolved; neither has been retested as a repair. |
| Raleigh dining | Permit label is still unassigned to a room polygon; this is an envelope/segmentation failure, not a verified blocked door. |
| Herndon Bedroom 1 / closet `r0_1` | Door is already cut. The support probe stops at the approach: p4 shows two treads; pp7–9 put the bedroom 18 in above Level 1. The room needs the raised support and steps, not a wider cut. |
| Herndon porch `r0_2` (exterior) | Nearest probe hits exterior wall `w0_2.j4.0`; this is a contact, not proof the wall is wrong or that it is the intended access. |
| Herndon unlabeled `r0_8` | p4 arc-derived opening `o0_3` on `w0_40` meets this 13.4-sq-ft face. Nearest frontier contacts `w0_39/w0_40`; room identity and whether the arc is the intended entrance remain unverified. |

Upstairs: Raleigh's flex room, game room, Bedrooms 2 and 3, Baths 2 and 3, and two unlabeled door-adjacent faces share the missing verified Level 1–2 stair. Herndon's upstairs office/utility, Beds 2–4, Baths 2–3, shower, four closet faces and balcony are likewise behind its unresolved turn/landing. Merle B's Bedroom 3/closet, mechanical room, walk-in closet and Bath 3 share the unresolved stair registration; Primary Bath and balcony additionally lack assigned target faces. No stair geometry was changed. Banister and Hank reach all counted faces, but not all source labels are independently resolved; e.g. Banister's porch, ground bath, master closet and balcony labels remain on the unresolved ledger. Herndon's two unassigned deck labels are also separate from room reach.

Fresh Chromium reports: `build/detector-suite/honest-base/` and `honest-mask/raleigh/`; first W ≥5.85 ft. Ten independent area controls held, with no lost assigned labels. Raleigh and Merle remain unscored for area; Live Oak DXF stayed 24/3/7. No publish.

## Dimension knockouts, split-level treads and source labels

| Model | Ground reached before → after | All reached before → after | New dimension-mask walls rejected | Source labels / unassigned |
|---|---:|---:|---:|---:|
| Live Oak (DXF) | 10/10 → 10/10 | 27/27 → 27/27 | Not a PDF | Legacy path |
| Hank | 8/8 → 8/8 | 17/17 → 18/18 | 80 | 19 / 1 |
| Banister | 6/6 → 6/6 | 16/16 → 16/16 | 0 | 25 / 4 |
| Herndon | 5/8 → 6/8 | 5/20 → 6/20 | 5 | 28 / 2 |
| Merle A | 3/3 → 3/3 | 7/7 → 7/7 | 0 | 17 / 0 |
| Merle B | 4/4 → 4/4 | 4/8 → 4/8 | 0 | 15 / 2 |
| Raleigh | 11/12 → 10/11 | 11/20 → 10/18 | 134 | 22 / 2 |

- The `take2-final` Chromium fixtures use the normal spawn and real first W press. Raleigh's reached mudroom label now shares a reached polygon with circulation; the one fewer ground polygon is not a lost named route. Dining and Outdoor Living are counted as source labels but not assigned a geometry target. Primary Closet remains blocked despite removal of `w0_106`. Do not trade a retained annotation wall for an apparently separate mudroom.
- Dimension masks are white rectangles with an independently extracted dimension string. Match the wall footprint to the mask and check whether non-mask ink still produces the same pair before removing it. Keep shell selection independent. Existing dimension-chain exclusions are additional to the table. Seven of ten traced area errors were unchanged; three Hank errors improved. Live Oak still reaches every counted polygon; DXF validation remains 24 pass / 3 fail / 7 skip.
- Herndon p4 witnesses two treads at the bedroom's `DN` side; pp7–9 put the bedroom 18 inches above Level 1. The mesh has two 6-inch rises plus the 6-inch rise to the raised threshold. A route from the normal interior spawn did not reach the bedroom, and the outer foot of this short run does not establish a continuous walk surface back to the house. Do not treat the exterior short run as evidence for the separate interior level change or the Level 1–2 flight.
- The p4 porch swing is the 54.08-pt span at x 1551.15–1605.23. Both jambs and both floor approaches are present. The leaf opens 90° and the browser reaches the porch from inside; no additional gap was cut through `w0_2.j4.0` based on the nearest contact alone.
- Keep each extracted room-label occurrence even when unassigned or sharing an open-plan face; do not move its anchor into a different room to make the denominator pass. No publication.

## Interior split and missing floor support

| House | Ground reached | Whole model reached | Labels assigned |
|---|---:|---:|---:|
| Live Oak | 10/10 → 10/10 | 27/27 → 27/27 | legacy DXF inventory |
| Hank | 8/8 → 8/8 | 18/18 → 18/18 | 18/19 unchanged |
| Banister | 6/6 → 6/6 | 16/16 → 16/16 | 21/25 unchanged |
| Herndon | 6/8 → 7/8 | 6/20 → 7/20 | 26/28 unchanged |
| Merle A | 3/3 → 3/3 | 7/7 → 7/7 | 17/17 unchanged |
| Merle B | 4/4 → 4/4 | 4/8 → 4/8 | 13/15 unchanged |
| Raleigh | 10/11 → 13/13 | 10/18 → 13/20 | 20/22 → 22/22 |

- Herndon p4: the separate interior UP points south across full-width bands at y 941.12–959.15 and 959.15–977.18 pt. The high hall and bedroom share the 604′6″ datum; pp7–9 corroborate an 18-in difference from Level 1. The route uses both 6-in treads and the raised hall aperture, not the existing exterior stair. Bath 1 and its threshold share the raised approach; it is still reached. Neither story flight nor deck geometry was inferred.
- Raleigh p8: the existing east SW3 door was correctly cut; a second annotation-derived horizontal solid, `w0_22`, interrupted the primary-bath-side floor between the reached bath and closet threshold. Remove the traced false pair, not the separate west SW3 into the WC. Restore slab support from painted patio edges and dining glazing faces; preserve the existing open connection to Dining. The patio passage follows the drawn SL.1 jambs (x 523.44–663.24 pt) and the p6 15′6″ two-panel schedule; walkthrough stages the western half open with the other half glazed.
- Banister p5: the covered porch and second Bath Room are genuine labels; the porch edge at x1858.4 is outside the retained floor envelope, and Bath Room's text anchor is in the modeled solid strip, 0.45 ft from the nearest unlabelled face. P6: the Master Balcony has independent decking strokes outside the retained envelope; the Master Closet anchor sits against the omitted/misread enclosure, only 0.19 ft from the master bedroom face. Trial bath/closet trace subtraction did not yield new uniquely supported anchors. No nearest-room reassignment or unsupported access was credited. Hank p4's unassigned `36″ H. LINEN` continues on the next line as `CABINET`; its leader points to a fixture, not a walk-in closet. Retained in the source ledger for comparison.
- Chromium: `build/detector-suite/followthrough-verified/` for Raleigh and Herndon; unchanged controls in `followthrough-try/`. All ten pre-existing traced area errors held; neither Raleigh nor Merle gains an independent area score from these modeled floor traces. Fresh Live Oak DXF validator held 24 pass / 3 fail / 7 skip. No publish.

## Registered stairs and retained floor traces

Fresh Chromium runs from the normal spawn (`build/detector-suite/stairs-final/`):

| Model | Ground | Upstairs | Whole |
|---|---:|---:|---:|
| Live Oak | 10/10 | 17/17 | 27/27 |
| Hank | 8/8 | 10/10 | 18/18 |
| Banister | 8/8 | 11/12 | 19/20 |
| Herndon | 7/10 | 9/12 | 16/22 |
| Merle A | 3/3 | 4/4 | 7/7 |
| Merle B | 4/4 | 0/6 | 4/10 |
| Raleigh | 13/13 | 0/7 | 13/20 |

- Herndon: 16 rises of 7 in from the hall 18 in above the ground datum, matching the 130-in story separation. Upstairs Bath 2, the nearby closet and the separate shower face remain unreachable; adding the two ground deck faces did not verify deck access.
- Banister: stair reconciliation rebuilt the lower room polygons and overwrote the recovered porch and second bath. Apply the surveyed-in-plan traces after all stair-related room rebuilds, preserving existing room boundaries and the upper void. All 16 previously reachable targets remain accessible; the newly traced master balcony is the sole unreached target. All four Banister area controls are unchanged.
- Raleigh: 18 rises at 7⅔ in from p8/p9 (one shared station counted once) agree with the p12/p13 story datum. The foot seam lets the walker climb; from spawn the solver reaches 5.75 ft but no upstairs target. A ray at x28.6/z−39 hits `w0_16` ahead, while direct tests above that contact reach the 11.5-ft landing. The wall comes from a 137.04 × 4.2 pt, 50%-gray structural fill on p8 (native x146.40–283.44, y438.36–442.56), not tread paint or a dimension knockout; the present p8/p9 stair fit is local to the lower flight, not independent proof of the position or vertical extent at the crossing. A scratch build omitting only this wall still reaches 0/7 upstairs, so the contact is not sufficient to explain the whole blockage. Keep the wall and the upstairs route flagged; verify the return-bank placement and wall/headroom in section before changing either.
- Ten independent area controls across Hank, Banister and Herndon held. Raleigh and Merle are unscored for independent area. The Live Oak DXF rebuild still has 24 pass / 3 fail / 7 skip. No publish.

## Balcony, upper bath and stair evidence follow-through

- **Banister p6:** the balcony decking hatch was extruded as paired walls, leaving a 4.8-sq-ft sliver. Reject the pairs only when both faces match the native board strokes inside the balcony trace. The 12′×8′ callout, both jamb caps and three 72-pt panel profiles corroborate the slider. Stage the indicated 4-ft end open in the walkthrough, keep the remaining glazed span and close only the jamb-to-deck seam. The browser reaches the balcony, 20/20 total and 12/12 upstairs, with all four area errors unchanged.
- **Herndon p5:** the Bath 2 pocket leaf retracts into the wall, and the paired-face pass closed the jamb-to-jamb passage. The two structural caps bound x1053.26–1101.33 pt at y971.68–978.44 pt; the leaf tip witnesses the pocket. Cut only that 32-in passage, retain both room boundaries and the recorded area controls. Bath 2 and the adjacent closet now reach from normal spawn, 18/22 total and 11/12 upstairs. The shower's two parallel strokes form a continuous enclosure band at the Bath 3 side, not a witnessed door. Leave the shower unresolved rather than cutting a walk-through into that band.
- **Raleigh p8/p9:** the tread-local sheet fit is +50.52 pt X and −7.92 pt Y (upper to lower at 9 pt/ft). Outside the treads, candidate overlapping wall strokes are sparse: for example p9 x347.76 to p8 x398.52 differs by 0.24 pt, but another face p9 x344.16 to p8 x393.48 differs by 1.20 pt (1.6 in); the east-west overlap near p9 y522.84 also differs by 0.24 pt. These are candidate overlaps, not independent confirmation of the full facade/section fit. With only the known filled wall removed in a diagnostic copy, the solver climbs from 5.75 ft to 7.03 ft but still never reaches the 11.5-ft level. Do not delete the wall or credit the stair route.
- **Merle B:** do not mirror Unit A. The upper overall runs on p9 are 38 ft by 25 ft, while p11 has 40 ft by 23 ft 6 in overall runs; a rigid reflection cannot transfer that envelope. P11 supplies a 38-in-wide bank with fifteen stations and a cut. P10 shows consecutive full-width 10-in stations at x1276.04–1336.04 pt but does not yet establish a complete registered run; p12 corroborates the story datum rather than the missing tread count. No sister-unit stair was reused.
- Fresh evidence: `build/detector-suite/walk-follow/`. Default Live Oak reached 27/27 and fresh DXF is 24/3/7. No publication.

## Two-flight geometry vs. route (follow-up)

- Raleigh already generates both orthogonal flights, a landing at 2.56 ft, and a highest tread at 10.86 ft. The 5.75-ft walk stop was not the termination of the tread mesh. The fallback lower ceiling also rendered through the upper flight; the shared builder now clips that provisional cap to the registered stair opening without changing the permit wall solids. A roof-mesh ray fails with the intact cap and passes with only the stair bay clipped. Fresh Chromium still reaches 13/20 (0/7 upper). A diagnostic-only copy omitting three intersecting lower solids reached 18/20 (5/7 upper) with the same steps. P8 raw gray fill 207 and paired strokes corroborate an actual partition; p22's generic framing/load note refers back to plan, not to a stair section that would justify truncating it. In follow-up controls, omitting `w0_21` or `w0_66` alone left reach at 13/20. Omitting `w0_16` plus `w0_21` reproduced 18/20, but omitting `w0_16` plus `w0_66` stayed at 13/20. This isolates the useful diagnostic pair without justifying its removal. Do not adopt the omissions or report 18/20 as the model result.
- Merle B pp10/11 still do not show a uniquely registered continuous bank: five full-width lower stations, 15 upper stations, a partial next upper tread at the break, and no separate verified turning bank. Unit A's fit is not a substitute. No new stair was emitted.
- Herndon p4's deck boards are separate CAD strokes. Use both raw matched faces inside each traced deck to reject inferred walls without merging interior rooms. This removes 20 hatch-derived solids; neither deck became reachable, including in a diagnostic copy extending the existing south-door threshold. The other ground miss and the upper shower also remain. Both independent upper room errors held at 3.63% and 14.38%. Keep the door, approach, and level-change evidence separate from the deck support cleanup.

## Deck door and Raleigh stair ink follow-up

- **Raleigh:** `w0_21` pairs the p8 11′–10½″ dimension baseline (y458.64, seq 22380, slash ticks at both ends) with thin linework at y461.64 (seq 14333). It is not a documented handrail. Remove the mixed pair, not the filled partition `w0_16`. P8's individually dashed projected nosings span x251.52–283.08 even on both sides of the filled y438.36–442.56 partition; the corresponding p9 bank projects into approximately the same x range. A side shift big enough to clear the partition would move the stairs off those nosings. Headroom and the partition's vertical extent remain unresolved; retain the structural wall and do not claim an upstairs route. Fresh Chromium: 13/13 ground, 0/7 upper.
- **Herndon:** p4 shows a 36-in swing between the screened porch and south deck. Retain the jambs, remove the competing edge pair only within the aperture, and reject the 7′–8¾″ dimension backing in the deck approach plus board/edge false walls. The deck is three inches below the entry datum on p2. A direct production-browser crossing from the porch now lands on the deck at −0.25 ft; before the dimension-backing repair it stopped short. The north deck's three bays are windows over brick (photos 03 and 04); the recessed entry door is the supported lead but its exterior approach to the deck is not yet modeled or verified. Do not cut glazing or claim access to both decks.

## Under-stair partition preview

Raleigh p8 projected noses straddle the actual p8 filled partition and align with the p9 bank. Retain the whole wall footprint; cap only the 3.20-ft overlap at 4 ft 11 in above Level 1 (lowest tread over wall thickness minus a provisional 10-in assembly allowance). The preview is not a measured soffit or structural alteration. The editor now also respects the sourced opening in its fallback ceiling, as the standalone builder did. The normal-spawn Chromium solver reaches 5/7 upstairs at 11 ft 6 in; the Flex Room and one unlabeled face remain blocked. Upward mesh rays at 34 intermediate positions on a successful route found no obstruction within 6 ft 8 in. The synthetic ray check fails on the untrimmed wall and verifies the retained height and unchanged remainder after clipping.

Merle B p10 gives five 38-in-wide full-width stations at 10-in pitch, and p11 gives fifteen stations and a break. That is not a unique full registered flight, so the under-wall rule cannot recover it. No wall was cut and Unit A did not supply substitute geometry.

| Model | Ground | Upper | Whole (before → after) |
|---|---:|---:|---:|
| Live Oak | 10/10 | 17/17 | 27/27 → 27/27 |
| Hank | 8/8 | 10/10 | 18/18 → 18/18 |
| Banister | 8/8 | 12/12 | 20/20 → 20/20 |
| Herndon | 8/10 | 11/12 | 19/22 → 19/22 |
| Merle A | 3/3 | 4/4 | 7/7 → 7/7 |
| Merle B | 4/4 | 0/6 | 4/10 → 4/10 |
| Raleigh | 13/13 | 5/7 | 13/20 → 18/20 |

Fresh Chromium and parse artifacts: `build/detector-suite/understair-baseline/` and `understair-final/`; no previously reached target was lost. All ten traced room-area rows and source-label assignments were identical. Fresh Live Oak DXF: the same 24 pass / 3 fail / 7 skip rows. No publication.

## Measured doorway follow-up

- **Raleigh Flex Room:** p9’s SW2 mark, two full jamb returns at y527.16/551.16 pt and a 24-pt leaf agree with the p6 32-in schedule. Continuous parser bands bridged the painted knockout. Split only those bands between the two jambs and bridge the supported threshold; preserve room faces. The unlabeled eastern target already has a 28-in cased opening; the nearest routes stop at separate wall bands, and a wider diagnostic threshold alone did not open it. No new cut there.
- **Herndon:** re-opened the recessed approach to the unlabeled ground face at the existing p4 swing (x1463.69–1517.85 pt); trim only the overlapping paired band and bridge its threshold. The north deck still lacks a verified continuous exterior approach, and the p5 shower’s Bath 3-side parallel enclosure lines do not show a witnessed door. Do not cut either wall or count either route.
- **Merle Unit B:** native scale 18 pt/ft. P10 full-width stations are x1276.04, 1291.04, 1306.04, 1321.04, 1336.04 pt over y438.79–495.79. P11 has 15 stations x922.29 through x1132.29 at 15-pt increments, over y330.10–387.10, with the cut crossing that band at x1132.29–1160.79. This bounds the visible opening band, not an independently registered complete void. No UP/DN text marker or verified directional arrow ties the terminals together. Both banks are 38 in wide at 10-in pitch; p12 supplies the 140-in working story rise, not an interior stair profile. A one-pitch relative slide preserves pitch and width, and 140 in alone permits 18–23 rises at 6–8 in. Need a Unit B stair detail or homologous plan controls that fix the lower departure, upper arrival and opening in the same frame and corroborate the complete riser count. Straight, return and quarter-turn solvers all abstained; without a registered opening the under-stair trim also refused. No stair, slab cut or borrowed Unit A dimensions.

Fresh Chromium room reach from normal spawn: Raleigh 18/20 → 19/20 (6/7 upper), Herndon 19/22 → 20/22 (11/12 upper), Live Oak 27/27, Hank 18/18, Banister 20/20, Merle A 7/7, Merle B 4/10, all unchanged for the latter five. No previously reached face lost; all ten area checks and all source-label assignments unchanged. No publication.
