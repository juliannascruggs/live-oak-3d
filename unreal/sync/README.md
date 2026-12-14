# Push a design to the MacBook (D18)

Keep `/Game/DesignStudio/House` open in Unreal Editor and stop Play. From the project root on the Mac mini:

```sh
uv run --with playwright python pipeline/ue_sync.py /path/to/design.json \
  --screenshot build/unreal/sync-1.png --eye 11 5.5 -4 --look-at 6 2 -5
# Or use the exact snapshot already exported by the browser:
python3 pipeline/ue_sync.py /path/to/unreal-design.zip
```

The JSON route restores the design in the real web editor in an isolated browser, then exports it. The ZIP route sends the exact scene, useful for textures only accessible in the original browser. A missing custom image on JSON restore fails rather than substituting a finish. Install Playwright Chromium first or set `QA_CHROMIUM` to an existing Chrome for Testing binary. Run only one push at a time.

The laptop bridge uses its existing loopback-only Unreal Remote Control over SSH. A fresh scene imports next to the previous one for verification, then replaces only the tagged managed hierarchy. Lights and PlayerStart are outside that hierarchy. Actor tags carry stable web surface/object IDs and semantic labels. Repeat the same ZIP and expect `changes: 0`. Snapshot revisions are keyed to the JSON and exact GLB bytes, not just an operation count. Keep the original map backup and do not edit managed actors by hand; a later push replaces them. Old asset revisions remain on disk; do not remove them blindly while a map or backup refers to them.

This is an Ace-triggered push from a saved design. The hosted editor has no automatic background connection to the MacBook. Walkthrough collision and appearance parity were not certified.

Recreate the demo by running `uv run --with playwright python app/qa/design_tool_d18.py`. It makes real web edits and writes the browser screenshot, JSON and ZIP under `build/unreal` without pushing the test design unless explicitly requested.
