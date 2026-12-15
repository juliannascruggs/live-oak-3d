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
