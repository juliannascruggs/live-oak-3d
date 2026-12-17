#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/../../.."
export NODE_PATH="${NODE_PATH:-$HOME/.hermes/hermes-agent/node_modules}"
exec node --test --test-concurrency=1 "$@" app/qa/gate/journey.test.cjs
