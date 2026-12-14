# Three-house walkable benchmark

This is a stage benchmark, not a cold address-only production run. The two comparison houses use address lookup plus cached City attachments and freshly parsed vectors. Live Oak uses its archived permit PDF and a fresh DXF parse for validation; its bake uses its existing design-editor geometry, not the new DXF parse. Photo and aerial intake ran, but new comparison site and facade data were not registered to their permit coordinate frames or applied to the exports. No site elements were added from guesses.

| House | Permit + plan | Photos | Aerial | Studio export | Bake | Chromium QA | Sum of recorded stage times |
|---|---:|---:|---:|---:|---:|---:|---:|
| 900 W Live Oak St | 37.93 s | 0.35 s | 20.08 s | 34.00 s | 64.79 s | 685.87 s | 843.02 s |
| 4513 Hank Ave | 23.49 s | 84.73 s | 31.52 s | 4.74 s | 73.64 s | 245.26 s | 463.38 s |
| 4700 Banister Ln | 13.91 s | 85.09 s | 21.22 s | 11.37 s | 53.25 s | 195.94 s | 380.78 s |

Times exclude separate failed attempts, setup, manual checks and evidence registration; some stages overlapped. These are not total user wait times or a demonstrated 20-minute service level. Chromium used software rendering on the build Mac; no WebKit or physical iPad result. Walk distances reflect the real-key browser run, not a deterministic simulation of controls.

| House | Validation: pass / fail / skip | Plan score | Dark tracks / views (diagnostic only) | GLB bytes | Chromium orbit / first W |
|---|---:|---|---:|---:|---|
| Live Oak | 24 / 3 / 7 | Owner checklist 16 / 1 / 6 | 51 / 108 | 39,451,672 | Pass / 1.00 ft, fail |
| Hank | 4 / 4 / 4 | 15/18 room labels; no matched area samples | 2 / 132 | 12,463,324 | Pass / 0.99 ft, fail |
| Banister | 2 / 6 / 4 | 12/19 room labels; 145% median area error on five samples | 0 / 64 | 6,880,584 | Pass / 2.08 ft, fail |

The dark-track detector samples narrow color troughs, normals and depth; it does not reject blank backgrounds or missing geometry. There is a camera-height bug in the recorded generated-house scans (plan datum shadowed by the z loop variable); the browser helper now uses a distinct datum. Do not use those two counts to claim artifact reduction. Visual review rejected the six-view candidate, including a Banister room framed as mostly wall. Do not send the board. Preserve normal images and diagnostics locally.

## Walk route acceptance

Run `uv run --with playwright --with pillow python pipeline/walkable_browser.py walk MODEL_DIR` (`--owner` for the Live Oak design-editor bake). It loads the bake, drives a real W press for 1.5 seconds, then explores from the same spawn with the production collision solver. `walk_route.json` records each plan space and the first physically reachable point inside it, or `null`. The command exits nonzero if any space is unreachable or first movement is under 3 ft. This checks the parsed model, not the accuracy or completeness of its plan extraction. Old GLBs are useful for movement testing because the editor owns collision; regenerate them to see new threshold geometry.

| House | First W after fix | Spaces reached from spawn |
|---|---:|---:|
| Live Oak | 5.86 ft | 27 / 27 |
| Hank | 5.87 ft | 5 / 33 |
| Banister | 6.10 ft | 1 / 16 |

The remaining generated-model failures are not a speed issue. Banister has no ground-story stair run in the parsed input, while Hank's detected six-tread ground run spans a 9.5 ft rise in the builder (19 in per riser). Fix the plan extraction and stair registration rather than allowing an oversized step or bypassing collisions. Neither generated model passes the room-by-room test.

The low-resolution baseline lost all UV texel centers on the Live Oak ground atlas (14,235/14,235 faces). The bounded margin retry reduced that to 9,104/14,235 in the benchmark and allowed the GLB to export, but did not clear the chart audit. Hank's retry changed upper-finish uncovered faces from 2,548 to 782; Banister already returned a GLB on the original run. These are geometric chart counts, not visible coverage percentages. Plan-sourced door staging/toggle and per-chart repair remain incomplete; the old optional door poses were not enabled.
