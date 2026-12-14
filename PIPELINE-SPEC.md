# House-to-3D pipeline: build spec (v1 of the TOOL, not one house)

Goal (from Julianna's original voice memo + Dec 7 correction): a system that turns ANY house into an accurate, editable 3D model AUTOMATICALLY in about 20 minutes (for a house 2× this size), with no owner feedback. 900 W Live Oak is the gold test case. Read LESSONS.md first; every rule there must become code and an automatic check.

## Inputs (per house folder)
- `plan`: a measured floor-plan DXF (preferred) or a PDF/PNG (later: vectorize). Live Oak: `source/*013877WithDimensions.dxf` (1 unit = 1 in; ground floor drawn lower-left, upper floor upper-right).
- `photos/`: listing photos (exterior + interior).
- `site`: address/lat-lon → aerial tiles (Esri World Imagery) + lot dims.
- Optional `heights.json` (floor-to-floor, ceiling) — default 10'/9' with 1'10" structure if missing.

## Pipeline stages (each is a script with cached JSON output; total runtime logged)
0. `uv run pipeline/city_plans.py '<Austin street address>'` → City permit plan PDF and a page-level source manifest under `pipeline/inputs/<address>/city/`. The stage can hand native vector floor sheets to `parse_plan_pdf.py` for a provisional `house.json`; the measured DXF remains preferred. See [Austin plan intake](pipeline/CITY-PLANS.md) for the interface and live evidence.
1. `parse_plan.py` → `house.json` floors[]: walls (centerline, thickness, from paired parallel lines), openings (door: gap + arc → hinge, swing, width; window: gap + parallel thin lines → width), stairs (tread line arrays → run direction, landing), fixtures (symbol classifier by geometric signature: toilet, tub, shower, sink/vanity, range, fridge, washer/dryer, fireplace, closet), rooms (polygons from wall graph). Fully deterministic, no AI. Floor alignment: match exterior outlines + stair positions.
2. `read_photos.py` → `facades.json`: one batched AI-vision pass per exterior photo with a STRICT JSON schema: which façade, per-floor material zones (from fixed palette: white stucco, gray CMU/brick, dark/black wood, light wood, glass, metal), horizontal ledges/overhangs with relative height, sconces, visible openings count. Interior photos: room type + cabinetry/island placement hints. Parallel calls; cache by photo hash.
3. `read_site.py` → `site.json`: lot polygon, driveway/walk, neighbor footprints, trees (on which lot), poles. Aerial vision pass with schema; can be minimal in v1.
4. `build.js` (generic, in the existing web app) → loads house.json + facades.json + site.json and builds the 3D scene. NO house-specific code. Replace the hand-made model.js geometry with this; keep all existing editor features (walk, measure, materials, add objects, roof deck, yard, save/load, GLB export).
5. `validate.py` → automatic checks from LESSONS.md R1–R7 (reachability flood-fill through doors, every bedroom/bath has a door, stairs not inside rooms, no overlapping walls, fixture count = plan symbol count, material palette only from photos, overhang logic, provenance on every object, runtime ≤ 20 min) + the Live Oak acceptance tests (`tests/liveoak_acceptance.json`: encode all 23 owner corrections from BRIEF-v4.md as machine-checkable assertions, e.g. "no material colored blue", "carport north side open", "stair start is left of the path after turning right from entry", "door exists between ground bedroom and its bath", "coat closet with door under stair", "upper floor exterior = stucco white + black wood only", etc.).
6. `run.py <house_dir>` runs 1→5, prints a timed report and a pass/fail table.

## Deliverables for this pass
- The pipeline scripts above under `pipeline/`, `tests/liveoak_acceptance.json`, and the web app reading the generated JSON.
- A run on 900 W Live Oak: report with stage timings, validation table, and how many of the 23 acceptance items pass.
- Screenshots of the generated result to `pipeline/out/liveoak/` (top-down cutaway per floor, plus 2 exterior views) and side-by-sides with the FPG plan crops / photos.
- Honest list of what still fails and why (which rule, which stage).

## Constraints
- Vision helper (only way to see images): `cd ~/.hermes/hermes-agent && timeout 250 venv/bin/python -c "import asyncio,json;from tools.vision_tools import vision_analyze_tool;print(json.loads(asyncio.run(vision_analyze_tool('<abs path>','<question>')))['analysis'])"`. For the pipeline's own photo stage, call that same function from Python (import tools.vision_tools with the hermes venv python), asking for JSON.
- Python: `uv run -q --with <pkg> python` (ezdxf, shapely, numpy ok). Playwright: `PLAYWRIGHT_BROWSERS_PATH=$HOME/Library/Caches/ms-playwright uv run -q --with playwright python`.
- Disk ~4 GB free. No publishing, no git push, contact no one.
- Write code early. Prefer deterministic geometry over AI everywhere possible.
