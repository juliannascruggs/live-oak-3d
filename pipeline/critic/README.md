# Problem finder — private QA

## What already exists

`app/qa/photo_views.py` and the default editor camera hooks provide normal-color renders; `PURPOSE.md`, `MISTAKES-ANALYSIS.md`, `LESSONS.md`, and the owner acceptance audit are correction sources. The reconstruction round remains separate from visual QA.

## What is new

`replay.py` captures old/new states from disposable detached worktrees. `finder.py` sends model renders (not the answer key or private plans) to OpenAI `chatgpt` and routes each candidate through Anthropic `claude-chat`. Receipts show returned company-specific route aliases, not an upstream model build ID. Only `survives` counts. The scorer matches defect kind and location on the named state; unlabeled survivors count against the **closed answer key**, not as proven non-defects. Controls are clear of the named target, not necessarily every other bug. This is a same-house holdout split, not a new-house generalization test. Failed requests do not count as clean runs.

Run from the repo root. `RENDER_PY` needs Playwright/Chromium; `MODEL_PY` needs the deployed Hermes client and Pillow. Use a fresh output root on each run. Other houses can provide clean labeled images to the finder; the bundled capture presets are Live Oak-specific.

```sh
export PYTHONDONTWRITEBYTECODE=1
RENDER_PY=build/scan-work-venv/bin/python3
MODEL_PY="$HOME/.hermes/hermes-agent/venv/bin/python3"
OUT="build/critic/$(date +%Y%m%d-%H%M%S)"
"$RENDER_PY" pipeline/critic/replay.py "$OUT/replay"
"$MODEL_PY" pipeline/critic/finder.py --images "$OUT/replay" --output "$OUT/tune" --split tune --version 0
"$MODEL_PY" pipeline/critic/finder.py --images "$OUT/replay" --output "$OUT/blind" --split holdout --version 0
"$RENDER_PY" pipeline/critic/render.py --output "$OUT/current-images"
"$MODEL_PY" pipeline/critic/finder.py --images "$OUT/current-images" --output "$OUT/current" --version 0
```

`run_round.sh NEW_OUTPUT_DIRECTORY` runs the focused candidate with separate legacy vision, object/location visual, and geometry scores. The original answer key is unchanged; `regions.json` is a separate retrospective matching rubric, not a second label set. Preserve raw responses, image hashes and prior key hashes. `render.py --geometry` measures the cold default scene with its roof on, even when a review image is a cutaway. The scope adapter is Live Oak-specific; the underlying containment, contact and coplanarity checks use transformed mesh geometry. The judge can confirm or reject only a matching physical claim in its covered view; everything else stays unresolved. Neither model receives the answer key or measurements. See `SCOREBOARD.md` for counts and limits. A novel finding requires an independent mesh/plan check before publication or fixing. This lane does not publish.
