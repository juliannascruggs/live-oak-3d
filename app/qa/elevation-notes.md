# 2013 permit elevation registration — release hold

Use original permit p12 (east/south) and p13 (west/north); rotate sheets 90° CCW. Calibrate each raster view using the dimensioned 142 in from first to second finished floor (10 ft + 1 ft 10 in). The 40 ft dimensions on the long views describe zoning areas, not house spans. The editor's finished-floor separation is 142 in.

Reference probes in `elevation_checks.py` retain the picked native pixel coordinates. Preliminary signed upper-minus-ground left/right offsets, in inches from each sheet's left-to-right direction:

| Elevation | Permit raster picks | Current FPG-registered slab projection | Unresolved correspondence |
|---|---:|---:|---|
| East | +270.4 / 0.0 | −26 / −1 | Roof/wall outlines overlap at upper left; the +270.4 in pick is not an accepted registration datum |
| South | −1.3 / +2.0 | +67 / +22 | Whether the outer masonry pier is the same physical plane as the projected slab end |
| West | −24.8 / +31.5 | +1 / +26 | Enclosed ground wall vs. carport return |
| North | −3.3 / −0.7 | −22 / −67 | Visible rectangular frame vs. receding wall |

These are diagnostics, **not** a solved XY transform. Current FPG shift remains X −43, Z +2 in. Do not apply a translation from mismatched wall planes. Establish corresponding planes from the adjacent permit floor plans p10/p11, including face-normal cantilever depth, before solving the translation. Keep FPG in-story geometry. Identify each physical opening by stable ID, then complete independent sill/head picks and re-run. The two sampled upper openings now pass within 0.35 in; aperture schedule is still incomplete (2 of 23). South aperture uses actual upper glass bounds y481/377; the earlier y545/483 sample measured the panel below it. North aperture uses y492/403. Match both by ID rather than a facade-wide mesh search. The east enclosed right edge (FPG 18/664), traced separately from the roof and carport, is drawn aligned and measures −1 in in the browser. Other picks remain diagnostic; no permit-derived XY shift is proven. Two drawn/undrawn soffit returns were distinguished: removed the repeated extra upper lip on the returns, kept the east projection shown on p12.

The independent FPG overlay measures 96.65%/95.93% walls at ground and 99.97%/99.15% upper, all 18 classified door gaps/leaves, and 2.159 in max stair station offset. Those numbers do not waive the permit gate or missing owner evidence. Ground cutaway now follows the ground sheet's six visible stair cells. A full-height extrusion of the under-stair end wall 569/56A blocked tread index 8 despite the plan overlay passing. The regression test caught it before repair; the derived height now terminates at the underside of the flight.
