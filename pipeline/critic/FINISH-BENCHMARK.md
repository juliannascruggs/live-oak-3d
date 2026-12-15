# Photo-finish benchmark — December 15, 2026

The finish step accepts an explicitly supplied local gallery plus an existing house inventory. The configured OpenAI route proposes surface/patch matches; Anthropic checks the room/story or cladding assignment and patch independently. Median RGB from the accepted patch is optionally neutral-balanced. Two distinct accepted captures must agree on family and be within ΔE76 20, or the surface keeps its model default. Room floors with ambiguous labels are not targetable. The editor changes existing material slots (not geometry), and interactive finish edits still take precedence. This version applies approximate color and family-linked roughness, not pattern, true gloss, exact products, or inferred transparency.

For a supplied, authorized gallery, use `uv run pipeline/scene_pipeline.py ADDRESS --photos FILE ...` after the normal permit steps, or `uv run pipeline/scene_service.py --photo-root DIRECTORY` with galleries in address-ID subdirectories. The extractor can also be run separately against a frozen inventory:

```sh
~/.hermes/hermes-agent/venv/bin/python3 pipeline/photo_finishes.py \
  --house HOUSE_JSON --out NEW_PRIVATE_RUN_DIR PHOTO ...
```

`finishes.json` carries evidence and abstention reasons. Use the extracted file alongside the matching scene's data. The static editor packager embeds only colors and families; private photo bytes and raw receipts remain local. No photo discovery, source-rights inference, or geometry inference is performed by this step.

| Scene | Photos | Applied / eligible | Finish stage |
|---|---:|---:|---:|
| Live Oak | 31 | 6 / 18 | 118.85 s |
| Hank | 40 | 0 / 3 | 81.77 s |
| Banister | 36 | 0 / 4 | 71.17 s |
| Herndon | 39 | 2 / 6 | 69.63 s |

Hank and Banister mostly abstained on conflicting material/color evidence; Herndon applied two ground-floor wood colors. These are coverage results, not independent accuracy scores. The three generated editor snapshots have no modeled cabinetry targets. Existing photo sets were read privately; no new listing retrieval.

## Frozen Live Oak reference

`liveoak-finish-key.json` transcribes authored swatch bases from `3f2647f`, for scoring only. It is not a calibrated photo color reference. Mean ΔE76 was **10.21** across the six applied surfaces; **4/4** comparable material labels agreed. The other two reference labels are unspecified. Twelve targets abstained and are not included in the distance mean. The extraction received no swatch key or reference model, but some legacy target descriptions include appearance cues to distinguish adjacent surfaces (e.g. dark siding). The family comparison is therefore not a fully blind classification test.

| Applied surface | ΔE76 | Material family agreement |
|---|---:|---|
| Kitchen perimeter cabinets | 13.75 | paint |
| Fireplace wall | 10.29 | paint |
| Courtyard paving | 20.73 | concrete |
| Dark siding | 6.31 | wood |
| Entry facade panels | 5.71 | not scored |
| Carport fascia face | 4.48 | not scored |

Same seven held-out capture IDs P01/P06/P07/P10/P14/P20/P26 across all three render lanes. Two-family photo review counted **20 → 16** surviving appearance flags (prior automatic to new automatic); hand-set reference had **12**. The automatic lane still trails the hand-set version, particularly at the bath (5 flags vs 1). Counts are per-view observations, not unique defects, dimensional evidence, or accuracy percentages. No lane used exact camera registration. Scorer: `python3 pipeline/critic/score_finishes.py build/finish-experiment`; private receipts and score in that run directory.

## Regression checks

Cold Chromium matched mesh fingerprints across all four scenes (Live Oak 2,786; Hank 1,024; Banister 704; Herndon 1,085) and read back the applied colors. Live Oak cabinet override/reset passed. Scene regressions 9/9; Live Oak walk 27/27. Basil Hayden cached permit replay built an editor bundle in 24.59 s of measured stage time, with topo/site ready and placement preview (existing unverified ground/garage/roof limitations). The first replay lacked its City cache at the expected path; the successful replay used the existing private cached City report and attachment. No deployment or baseline replacement.
