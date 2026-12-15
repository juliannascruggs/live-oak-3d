# Generated-house containment replay

The same ten scene inputs listed in `landing-containment-audit.md` went from **5/10 passing, 12 flags** to **10/10 passing, zero flags**. The mesh tolerance remains ½ inch. Amounts below are projected plan area beyond that allowance, not depth of projection. No measured walls were moved.

| Scene / flagged mesh | Excess (sq ft) | Verdict and change |
|---|---:|---|
| Hank, upper structural rim | .00415831 | Real rim overshoot. The raw rim is inside the P4 outer wall loop. Wall-face alignment pushed one segment/corners out up to 0.515 in from that source; permit-backed outer faces now cap the alignment. |
| Herndon, lower anonymous floor faces, P4 | .00034860, .00013024 | Real drafting slivers in the generated mesh. The two polygons and the outline were independently simplified. Intersect only the narrow parser-derived fringe before extrusion; do not ignore it in QA. |
| Herndon, two lower bedroom approach treads | 4.92434297, 4.35109321 | False positives. P4 shaded panels 173/174, dark nosings, DN arrow and the exterior door jambs establish the two outdoor steps; bedroom datum is corroborated by P7–9. The jamb threshold stays in the wall scope. A moved exterior step still fails against the plan trace. |
| Herndon, upper structural rim | 2.51545587 | False positive against the inferred room-mask outline. The P2 second-floor area path 1632 is independently registered against four withheld wall runs (58 samples; 2.46 in p90, 3.14 in max wall-fit residual). It also drives the existing P7–8 upper facade skin. Preserve that wall loop separately from the slab with its stair cut, and check the rim against it. Do not promote the area loop to a substitute for the entire room inventory (it excludes balconies). |
| Herndon, upper anonymous floor faces, P5 | .00006354, .00009935 | Parser-derived drafting slivers; same pre-extrusion repair. |
| Basil Hayden, upper bedroom, P9 | .00024170 | Parser-derived drafting sliver; same pre-extrusion repair. |
| Tumalo 4613, ground kitchen, P8 | .00000943 | Parser-derived drafting sliver; same pre-extrusion repair. |
| Tumalo 4704, ground kitchen P8 and upper bedroom P10 | .00008231, .00029506 | Parser-derived drafting slivers; same pre-extrusion repair. |

Banister, Pasadena and Tumalo 4501/4513/4609 were clean controls and remain clean.

## Supplemental raw parser snapshots (not counted in 10/10)

The separate walk cohort exposed 24 raw-snapshot flags. Sixteen were parser-derived fringe rows (Hank 4, Raleigh 5, Banister 1, Herndon 4, Merle A 1, Merle B 1); three were outdoor floor traces (Raleigh P8 patio 224.20048 sq ft, Banister P5 porch 97.65953 sq ft, Merle B P11 balcony landing 22.49249 sq ft), and two were the same Herndon outdoor treads (4.92434 and 4.35111 sq ft). The outdoor traces use the permit-traced footprint, not room names. The frozen Herndon walk input predates the typed tread evidence; fresh P4 parsing verifies both records.

Three indoor trace conflicts remain open in the raw snapshots. Do not exempt or blindly clip these just to pass the check: Raleigh P8 dining glazing trace 117.96858 sq ft, Banister P6 primary closet 19.92280 sq ft, and Merle B P11 primary bath 29.04836 sq ft. Their traced surfaces and provisional wall envelopes disagree; the exact bounding wall runs need reconciliation. These are distinct from the installed Banister scene, which is clean on the original predicate.

## Controls

- `node --test app/qa/containment.test.mjs`: normal upper cantilever, notch-spanning landing, shifted stairs/floors/fixtures, bounded exterior approach, rim mutation and drafting fringe mutation.
- Cold editor `scene_regressions.py --exercise`: all predicates pass, including rejection of both deliberately protruding Live Oak landings (historical 17 in and injected 6 in).
- Same frozen walk targets before/after: Live Oak 27/27, Hank 18/18, Banister 20/20, Herndon 20/22, Merle A 7/7, Merle B 4/10, Raleigh 19/20. Source-label misses did not increase; this does not turn incomplete walks into passes.
- No deployment attempted.
