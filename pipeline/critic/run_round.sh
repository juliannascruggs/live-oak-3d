#!/usr/bin/env bash
# Private visual QA lane; no edit or publish side effects.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
[[ $# == 1 ]] || { printf '%s\n' 'Usage: run_round.sh NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
output=$1
mkdir "$output"
render_py=${CRITIC_RENDER_PY:-build/scan-work-venv/bin/python3}
model_py=${CRITIC_MODEL_PY:-$HOME/.hermes/hermes-agent/venv/bin/python3}
export PYTHONDONTWRITEBYTECODE=1
export QA_CHROMIUM=${QA_CHROMIUM:-'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'}
version=${CRITIC_VERSION:-3}
focus=()
if [[ $version == 3 ]]; then focus=(--focused); fi
"$render_py" pipeline/critic/replay.py "$output/replay" --focused
for split in tune holdout; do
    "$model_py" pipeline/critic/finder.py --images "$output/replay" --output "$output/$split" --split "$split" --version "$version" "${focus[@]}"
done
"$model_py" pipeline/critic/rescore.py "$output/replay" "$output/tune" "$output/holdout" --coverage pipeline/critic/regions.json --ledger "$output/geometry-scoreboard.jsonl"
"$render_py" pipeline/critic/render.py --geometry --output "$output/current-images" exterior-1 exterior-2 exterior-3 exterior-4 courtyard stair-side ground-overhead upper-overhead entry stair-interior kitchen-closed living primary bath upstairs-hall front-fence-close
"$model_py" pipeline/critic/finder.py --images "$output/current-images" --output "$output/current-exterior" --version "$version" --views exterior-1 exterior-2 exterior-3 exterior-4 courtyard stair-side ground-overhead upper-overhead front-fence-close
"$model_py" pipeline/critic/finder.py --images "$output/current-images" --output "$output/current-interior" --version "$version" --views entry stair-interior kitchen-closed living primary bath upstairs-hall
