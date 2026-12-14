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
