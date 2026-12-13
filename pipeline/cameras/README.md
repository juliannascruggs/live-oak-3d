# Live Oak exterior camera evidence

Run `QA_CHROMIUM='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' uv run --script app/qa/projection_check.py` from the repository root. It opens the actual default editor and writes `build/proj/report.json` plus photo overlays. Cyan is measured-plan projection, gold is the installed glazing projection, and white crosses are candidate photographed jambs. Exit 1 means evidence is incomplete or fails. Offsets are along the wall, not pixel distances.

Controls in `liveoak-controls.json` are native-pixel edge picks paired to the scene-feet plan/elevation frame. Some trim or vertical datums are provisional; look at the recorded residuals rather than assuming a label is correct. Keep the target opening and separate validation controls out of the fit. Control reports separate accepted fitting points, rejected points, and held-out points. Lightroom XMP marks P01/P02/P04 as perspective-corrected and cropped; an EXIF focal length alone is not their export lens. The projective model fits effective image intrinsics; it does not undo arbitrary nonlinear retouching. Rescaled MLS copies are not independent views. SIFT + image homography gave 577/536/569/534 supporting matches for P01/P12, P02/P16, P03/P11, and P04/P42 respectively, all at 0.625 scale.

## Measured-landmark run (R55)

`liveoak-controls.json` pixel values are search seeds, not observations. `liveoak-landmarks.json` records the expected directions of the two physical edges and which landmarks are ground controls. The projection CLI measures each junction with OpenCV LSD at native resolution, logs both line segments and missed picks, and saves `build/proj/P*-landmarks.jpg`. A missing designated holdout blocks validation. A good edge intersection does not prove the source plan point names the same physical surface.

| Capture | Measured / attempted | Fit RMS | Worst withheld error (old → measured) |
|---|---:|---:|---:|
| P01 | 14/15 | 1.61 px | 23.08 → 20.50 px |
| P03 | 11/12 | 4.85 px | 214.72 px → unmeasurable (no supported junction for the designated holdout) |
| P04 | 14/16 | 7.20 px | 44.42 → 52.11 px |

None passed the unchanged 5 px holdout limit. `build/proj/registration.json` records the separate ground-only attempt: P01/P03/P04 yielded 0/5/7 usable ground fitting controls respectively, below the 8/6/8 minima even before ground holdouts. No usable photo-derived X/Z translation or spread exists. P12/P11/P42 and P16 are derivative copies and do not count as independent views. The permit's enclosed east edge is aligned within the 3-inch tolerance; it is not a two-axis registration. The current FPG overlap shift (−43 in X, +2 in Z) remains unchanged. Next acquisition target within the existing photos: independently matched ground-floor corners/jambs on both faces of the building, with independent elevation heights and separate holdouts; do not fit on the upper floor to make up the count.

The full 42-photo visual crosscheck independently returned 47 UNVERIFIED, 19 FAIL, 4 PLAN_ONLY (previously 49/17/4 on identical inputs). Both changes were UNVERIFIED → FAIL; none became PASS. This visual pass used the existing approximate render cameras, not these rejected metric candidates.

## Historical baseline (before native edge measurement)

- Raw DXF mark 446 and the cold editor agree: window jambs at **0.00 and 3.25 ft**, measured from the courtyard corner toward Bouldin. Marks 473/467 are the 12-ft slider, starting at 3.75 ft. No measured reversal or five-foot scene shift was found. Do not move these cuts to agree with an unvalidated image fit.
- P01: **1.17 px RMS** on 9 controls, but **23.08 px** maximum held-out error and two rejected trim/shoulder correspondences about 50 px off. The two candidate lower-window edges back-project to **1.44 and 4.64 ft**, approximately **1.4 ft farther toward Bouldin** than the installed sash. This is diagnostic only, not a surveyed correction. A crop review also identified the leftmost glazing bay as a separate window, but the cut and visible frame are not necessarily the same edge.
- P03: **7.74 px RMS**, held-out point **214.72 px** off. P04: **7.50 px RMS**, held-out point **44.42 px** off. Both are diagnostic, not placeable camera evidence. P02 and unique MLS end/courtyard views P29/P37/P41 still lack registered controls.
- `check.py --release` includes the metric audit; the separate all-photo gate also blocks. Existing visual inventory still describes the end assembly as one door and requests the previously rejected photo-only street slit. Treat those as conflicts to resolve with independently registered photos, not directions to edit the surveyed cuts.
