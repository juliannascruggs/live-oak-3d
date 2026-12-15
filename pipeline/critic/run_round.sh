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
# Neither trial beat the baseline. Do not promote based on fewer alerts alone.
version=${CRITIC_VERSION:-0}
"$render_py" pipeline/critic/replay.py "$output/replay"
for split in tune holdout; do
    "$model_py" pipeline/critic/finder.py --images "$output/replay" --output "$output/$split" --split "$split" --version "$version"
done
"$render_py" pipeline/critic/render.py --output "$output/current-images"
"$model_py" pipeline/critic/finder.py --images "$output/current-images" --output "$output/current-exterior" --version "$version" --views exterior-1 exterior-2 exterior-3 exterior-4 courtyard stair-side ground-overhead upper-overhead
"$model_py" pipeline/critic/finder.py --images "$output/current-images" --output "$output/current-interior" --version "$version" --views entry stair-interior kitchen living primary bath upstairs-hall
