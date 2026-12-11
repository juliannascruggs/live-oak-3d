# Permit grade and photo release hold

The old terrain was flat at −24 in while the first-floor structural underside was −7.8 in. The result was a continuous 16.2 in air gap. The visible grade is now a longitudinal section with a separate foundation extending below grade, not a whole-house vertical shift. A browser ray test exercises the model's real terrain and structure at roughly 1 ft intervals and preserves the floor-plan datum.

| 2013 permit p12–13 datum | Absolute | Relative to first FF |
| --- | --- | --- |
| First finished floor | 563′-4½″ | 0 in |
| Reported average (east, north, south) | 561′-7½″ | −21 in |
| Reported average (west) | 561′-6″ | −22½ in |
| A high point | 562′-11″ | −5½ in |
| B high point | 562′-1″ | −15½ in |
| C high point | 560′-11″ | −29½ in |
| Carport finished floor | 561′-4½″ | −24 in |

Sections A/B/C follow the east elevation's two 40-ft zoning intervals from the Live Oak building line toward the carport; the west elevation is mirrored. The averages are references, not terrain vertices. Intermediate heights and the transverse grade are not surveyed by those sections. The ray test compares against the modeled permit control section; that is not evidence of final as-built base appearance, which remains a separate photo release condition.

## Local release commands

From the repository root, set `QA_CHROMIUM` to the local Chrome path if Playwright Chromium isn't installed:

```sh
PYTHONDONTWRITEBYTECODE=1 uv run -q --with pillow python app/qa/make_photo_map.py
PYTHONDONTWRITEBYTECODE=1 uv run -q --with playwright --with pillow python app/qa/photo_crosscheck.py
bash build/publish.sh
```

The first command regenerates the candidate floor-plan map and photo backlinks. The second renders each current camera pose, produces `build/crosscheck/report.{md,json}` and retains raw vision replies and composites. Review calls use the existing Hermes vision helper; do not put listing photos or the private cross-check output in the public publishing repository. The final command only stages if the visual report matches the current build inputs, every applicable view passes, and existing scene/permit checks pass. `FAIL` is a visual contradiction at a reviewer-matched viewpoint; `UNVERIFIED` includes a missing or doubtful view. The 8/10 exterior cutoff is a visual-review judgment and not an architectural measurement.
