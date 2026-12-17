# DesignEase live outcome QA

From repository root, with Node 22+ and Playwright Chromium installed:

```sh
npm install --no-save playwright
npx playwright install chromium
app/qa/outcome/run-all.sh https://designease.org/
node app/qa/outcome/measure.cjs https://designease.org/
# Optional subset and machine-readable receipts
QA_RESULTS=/absolute/path/results.json app/qa/outcome/run-all.sh https://designease.org/ history estimate
```

Set `QA_PLAYWRIGHT` to an installed Playwright module's absolute path if it is not resolvable via Node. Use `QA_VERBOSE=1` for full assertion output. `QA_EVIDENCE` controls screenshot output and defaults to `~/.hermes/cache/documents/outcome-fails`. Write evidence to a fresh directory when comparing runs.

The suite runs sequentially in one browser with a fresh context per case. It uses public UI actions, no mocked responses, and disposes of all browser-local edits. The live runner uses `studio-login.cjs` to unlock in memory from 1Password; only the login/editor requests are allowed. Both entry and editor digests are recorded. The runner writes a dated `last-run.md` (override with `QA_REPORT`). Network writes are aborted except login and explicit lot lookup in the address case (which requires a preapproved fixture address via `QA_RECONSTRUCTION_ADDRESS`). Do not use your own browser profile, saved design, or owner inbox. Camera bookmarks in some tests only position the camera, never change the model. Chromium mobile interaction is emulation, not Safari or physical-device evidence.

Each receipt records the browser's observed entry HTML SHA-256. Do not combine per-feature results from different hashes into a single release verdict. PASS covers the assertions in that case, not all requirements in the feature's skill. FAIL is a failed test, not necessarily a diagnosed regression. BLOCKED means the required environment, permission or fixture was not available. Both FAIL and BLOCKED make the runner exit nonzero. A failed precondition (e.g. no render-sharing control) does not test a share link; only a successful real round trip can prove the feature.
