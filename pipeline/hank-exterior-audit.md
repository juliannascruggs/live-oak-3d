# Hank exterior — City Record Set 2024-138803 PR

- The same wide world-space sweep (1 sq in area threshold) found 76 competing surface pairs before: 67 wall/wall, 9 floor/story-band; 0 in the other inspected classes. After ownership clipping and the rebuilt Hank scene: 0 across 442 meshes. Opposite-facing seams and nearby planes are not counted as duplicate faces. This does not verify watertightness or volumetric collision.
- Use framing jambs to place windows; inner glazing lines identify the symbol but are too short, and the old parser stored their midpoint as the opening start. Keep documented wall runs at corners and around open-to-below floor voids: floor outline is not always a wall outline.
- **A1/A2 audit (13 candidates):** seven actual windows, six non-openings; no door among these 13. Rebuilt all seven; double-sided facade rays through each new cut hit glazing rather than wall. `o0_17`, `o1_7`, `o1_12` also match the outer frames in A3/A4 within 3 in. `o0_18`, `o1_11`, `o1_17`, `o1_18` use the dimensioned plan callouts for heights; no independent outer-frame match claimed. Non-openings: `o0_5` solid shower wall, `o1_6` wall between windows, `o1_13` hatched strip, `o1_14` solid tub wall edge, `o1_15` solid wall beside attic access, `o1_19` dimension extension. The separately spotted entry-window candidate `o0_10` was not part of the 13 and is not installed.
- **Second rear canopy:** A6 path 54 places its high edge against the A1 outer wall face path 97. The parser stopped at the adjacent window jamb; restored the drawn corner run. Now 99/99 model contact probes along the edge hit the wall; shortening it reproduces the end gap, and lifting the canopy 3 in loses contact. A3 supplies the elevation profile, not the structural fastening specification.
- Sixteen fresh views: `build/quick/hank-final`. Remaining roof/upper-wall junctions are visibly unfinished; the overlap check does not clear them. Local saved scene only; no publication.
- Live Oak four browser views are pixel-identical to the pre-task revision `0270a41`. The approved revision `63f3164` lock is already different from the pre-task view (views 2–4); no re-baseline. Banister passes the same wide sweep at zero.

## Exterior polish check

- On the frozen lot camera, toggling the parcel line removed the terrain overlay, not the marks on the right facade. Object IDs and separate floor/rim/partition visibility probes identified small exposed rim edges and bright interior wall caps behind a missing garage-to-eave closure. Close only the recess, return and outer garage runs supported by A1/A4/A6. Match a rim to wall faces only when coverage and agreement support a sub-inch adjustment; keep stair cuts and larger offsets intact. Keep wood floor finish off slab edges, including when editing the floor in the browser.
- The five metal awnings keep their drawn slope, fascia depth and braces. The compiler reads the A3 paired seam strokes and preserves their stations; the shared builder distinguishes the eave fascia and renders raised metal seams only when that evidence exists. Do not thin a documented fascia or add standing seams to a shingle roof.
- The matched hero's right-wall bright-pixel diagnostic (x 630–919, y 380–439, red >199) dropped from 577 to 94. This is diagnostic, not a release threshold. The visual reviewer still noted pale strokes and confusing junctions at that stage. Live Oak stayed pixel-identical in all four pre-change views; no publish.

## Final two marked regions

- Frozen browser rays hit the top of `w0_157` below the right roof joint, not flashing. Its parsed extent overlapped the permit-backed garage return; keep the interior portion and let the measured exterior return own the outside. Adjacent bright hits were `w0_99`, `w0_163`, the rim, and false partition `w0_125` (A1 exterior symbol 1700/1701). Complete the A1 recessed wall through the A1/A4 laundry opening, to the central eave and bay sill where shown.
- On the opposite view the stepped entry hits were ground-floor partitions behind the incomplete A1 double-door wall (`w0_16`, `w0_47`, `w0_46`, `w0_43`, `w0_41`). Extend the door host through its drawn endcaps without moving the door cuts; close the solid band from the plate to the crossing A6 roof underside.
- `app/qa/hank_artifact_rays.py`: 16/16 former artifact rays now hit exterior surfaces first. Omitting either new closure fails its group. The three fixed hero/reverse pixel regions lost all their isolated bright pixels; independent image review returned FINISHED for both named marks on both views. This is a local visual verdict, not a permit-completeness or release approval.

## Whole-shell sightline audit

- Check actual rendered surface ownership in three dimensions, not just named leak pixels or coplanar overlaps. Run `node pipeline/check_shell.mjs <generated-scene-directory>`; any sampled first interior hit causes a nonzero exit, while installed glazing counts as part of the enclosure. The report includes the first interior mesh and world-space samples. Do not interpret a sampled check as a mathematical watertightness certificate.
- The independent A1/A2 loops recover exterior runs dropped by the wall-pair parser. Clip partition geometry behind the outer face and clear the installed window reveals. Use the registered roof crossing to stop facade infill rather than leaving exposed tops at the ceiling datum. Recovered aperture heights without an independent elevation match are provisional.
- Hank preview: 50,632 baseline interior-first samples versus 188 after repairs (48 views, about 949,000 rays each). These are ray hits, not 188 separate holes. Remaining hits include the master-side roof/wall crossing and other wall/roof junctions; the strict check remains red. The same scanner also flags Banister. Removing an exterior wall, an installed pane, or a roof from a closed test model independently trips the check.

## Follow-up: eave contact and window ownership

- Where a sourced soffit meets a zero-thickness roof, close the intervening edge with a vertical face rather than making the soffit coplanar with the roof. At a crossing of roof planes, split facade panels at the crossing before choosing the enclosing plane.
- Hank: closed the short master eave end and capped the soffit clearance. Removed A1 mark 275's duplicate pane over the three existing windows. The existing A2/A4 dormer glazing now cuts the opaque wall fragments in front of it without creating a second pane; 18/18 aperture rays hit glazing and 0/18 do if the cut is removed. Fresh rear view still shows patchiness; do not call the window appearance finished.
- Banister: closed the plate-to-roof span using the independently registered upper conditioned perimeter and the existing upper roof planes. No plan openings moved. Twelve generated builds scanned at 48 views each:

| Build | Before | After |
|---|---:|---:|
| Hank | 188 | 136 |
| Banister | 34,407 | 31,640 |
| Live Oak generated control (not saved default editor) | 37,522 | — |
| Herndon | 44,656 | — |
| Raleigh | 57,772 | — |
| Merle A | 6,707 | — |
| Merle B | 9,026 | — |
| Park View | 14,519 | — |
| 12916 Staywell | 1,400 | — |
| 13008 Staywell | 1,621 | — |
| 13028 Osimiri | 1,703 | — |
| 13301 Riversdale | 1,991 | — |

- Counts are sampled interior-first hits, not gap counts. The floor-only previews lack independent roof assemblies; do not fill from the failing rays alone. The saved permit exterior runner records the metric and fails above the reconciled Hank/Banister baselines. The strict zero-leak check remains unchanged by default and still fails.
