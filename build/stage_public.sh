#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/public-work build/public-site
ln -sfn "$HOME/.hermes/projects/live-oak-3d/build/node_modules" build/public-work/node_modules
cp app/*.js build/public-work/
cp -R app/data build/public-work/
"$HOME/.hermes/hermes-agent/node_modules/.bin/esbuild" app/area-layout-worker.js --bundle --format=esm --minify --outfile=build/public-site/area-layout-worker.js --log-level=warning
WORKER_SOURCE=$(python3 -c 'import json,pathlib;print(json.dumps(pathlib.Path("build/public-site/area-layout-worker.js").read_text()))')
(cd build/public-work && "$HOME/.hermes/hermes-agent/node_modules/.bin/esbuild" app.js --bundle "--define:AREA_WORKER_SOURCE=$WORKER_SOURCE" --format=esm --minify --outfile=bundle.mjs --log-level=warning)
node --check build/public-work/bundle.mjs
node --check build/public-site/area-layout-worker.js
python3 build/assemble_page.py build/public-work/bundle.mjs build/public-site/index.html
python3 build/check_public_package.py build/public-site/index.html
# Optional self-check for Ace; the normal human publish path is unchanged.
if [[ -n "${ACE_RELEASE_REVIEW:-}" ]]; then
  python3 build/check_ace_review.py build/public-site/index.html
fi
