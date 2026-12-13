# Live Oak editor: registration and release evidence

## Survey and dimension evidence

- Holt Carson 2014 survey p1: lot long sides 127.70/127.69 ft and ends 46.16/46.11 ft. House footprint 1,180 sq ft; carport 391 sq ft. There is no labeled independent upper-wall outline. The footprint overlay labeled for guest houses is not upper-floor geometry.
- 2023 DWG and pool permit A100: A100 repeats the survey parcel dimensions. The converted DWG has an existing two-story-house label but no closed, story-labeled upper-wall perimeter. Its overhead layer does not supply a usable cross-story wall pair.
- 2013 permit pp10–11: both dimension chains include 8 ft; preceding spans read 3 ft 6 in at ground and 6 ft 0 in upstairs. If the 8-ft intervals terminate at homologous stations, this indicates a 30-in change along the long axis between the chain starts. Those are framing dimension stations, not verified as-built outer-wall planes. No corresponding transverse datum was established.
- Permit elevation p12 east shows the enclosed carport-side edges aligned. FPG 18/75A pre-shift stations are 717/759 in; this independently calls for X −42 in, compared with X −43 in in the preview (1 in residual). Face 664 is the perpendicular facade meeting 75A, not the X-constant face itself. Z is unverified. Nothing was moved.

## Earlier editor checks

- R18 searches ±72 in on both scene axes at one-inch increments. The classified perimeter/partition faces, a two-inch cross-floor face tolerance and a minimum five-foot common span give 5 → 12 matches and 48.25 → 132.9167 ft of qualifying overlap. Shift: X −43 in, Z +2 in. This is a different counting protocol from the historical 13 → 52 probe in LESSONS.md; the scores are not interchangeable.
- R19 uses the color-255 spans and their paired wall faces. All 13 classified interior openings have closed leaves, with no leaf/solid intersections in the browser scene. No swing direction was invented.
- R20 uses the measured ground `53B`–`552`, upper `B45`–`B6C` and `9FA`–`A11`, and landing inside face `693`. Browser rays through the measured exposed ground run hit no upper slab (100% coverage). Sixteen treads, one turning landing. This test does not certify that every room or the stair approach is walkable.
- R21 blocks release: the owner matrix has corrections not fully covered by editor-scene predicates. The existing separate generated-house validator does not exercise the editor model, and its fixtures must not be substituted. Visual comparison also flagged stair approach/exit and room access as not clear enough to sign off (ground 6/10, upper 5/10; assessments, not measurements).

Run `QA_NO_WRITE=1 uv run --with playwright python app/qa/check.py` for targeted QA or append `--release` to enforce the full owner matrix. Set `QA_CHROMIUM` to the installed Chrome executable if Playwright's bundled Chromium is missing. `build/publish.sh` invokes release mode before staging a bundle. No production changes were made.
