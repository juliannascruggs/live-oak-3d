# 900 W Live Oak · Model notes

## Open locally

From the project folder, run `python3 -m http.server --bind 127.0.0.1 --directory app 8765` and open `http://127.0.0.1:8765/index.html`. The editor itself is static (no build, backend or account). It uses Three.js 0.169.0 from jsDelivr and WebGL 2. Relative asset URLs support static subdirectory hosting; nothing was published.

## Scenes and walking

Run `uv run pipeline/scene_service.py` from the project folder to open or create scenes at `http://127.0.0.1:8765/`. A static checkout also opens the built-in scenes; additional addresses need the local service. Address jobs save source evidence and permit previews under `build/scene-library/`. The preview does not claim terrain or site alignment, listing-photo finishes, or camera verification that did not pass. Edits, History and camera bookmarks stay in this browser by address; deleting an entry removes those local saves, not the source files.

In **Walk around**, desktop trackpad scroll looks, pinch steps, and clicking reachable floor walks to it; WASD and arrows still work. On touch, the left joystick moves and the right pad looks. Tapping the model selects rather than moving. Use **Orbit** for the existing touch Orbit gestures.

## Shop (D31/D32/D34)

Run `python3 pipeline/shop_service.py` on the same machine as the browser, alongside the editor's static server. Shop includes three Wolf dual-fuel ranges and two MSI oak floors with dated product-page data. Live search and product URL lookup use the local service and return reference cards only if placement specs are not verified. The service also fetches the floor swatch so canvas/GLB can use it without cross-origin image restrictions. No ordering or accounts are involved.

Range substitution needs a modeled cabinet run at the source appliance. The cutout is 36 in and the hood and utilities need installer verification. Flooring uses modeled room polygons (gross, before fixed cabinetry), 10% waste and whole cases; these products use a staggered preview at the stated maximum plank length, not a board count or installed quote. Shop's material prices exclude labor, tax and shipping. Local desktop/iPad-touch acceptance: `uv run --with playwright --with pillow python app/qa/shop_products.py`.

## Scale and source geometry

The Floor Plan Graphics 2022 DXF contains 3,088 LINE and 132 TEXT entities on layer 0. The printed `59'9` label sits beside dimension line `5B9`, whose endpoints span 717 drawing units. That gives **717 in ÷ 717 units = 1 in/unit**, or **1/12 ft per unit**. Seven other dimension lines confirm the scale, including both floors. The left upper depth in the brief (19′11″) differs from the DXF label and line `BE3`: both say **19′1″**. The 10-inch difference is a source discrepancy, not a scaling error; the model uses the measured DXF.

| DXF LINE | Dimension | Geometry at scale | Error |
|---|---:|---:|---:|
| 5B9 | 59′9″ | 717 in | 0 in |
| 5CB | 22′9″ | 273 in | 0 in |
| 5EF | 15′6″ | 186 in | 0 in |
| BDA | 62′5″ | 749 in | 0 in |
| BE3 | 19′1″ | 229 in | 0 in |
| C7C | 16′6″ | 198 in | 0 in |
| C34 | 38′4″ | 460 in | 0 in |
| C3D | 7′8″ | 92 in | 0 in |

`derive_plan.py` selects wall LINE handles and traces exterior faces, filtering out dimensions, fixtures and hatch strokes. It emits `plan-data.js` in feet. It uses the DXF stair runs and facade positions to estimate the upper floor translation (−779, −176.622659 DXF units relative to the original sheet); alignment is not a new survey. The front measure reads the projected overall span, not the lengths of the offset segments at the recessed entry. In Measure you can also tap any two visible surfaces. Corner buttons snap to the original dimension references, and go through the same distance calculation as surface picks.

## Exact in the model vs. approximate

- **Modeled to the stated dimensions:** 11′10″ floor-to-floor; 10′0″ lower ceiling; 9′4″ upper ceiling; 23′0″ parapet; carport slab 2′0″ below first floor; skewed ~46 × 127.7 ft lot, with about 25 ft to the modeled street-end building line. GLB export converts feet to standard glTF meters and keeps both stories, all placed objects and roof regardless of the current view.
- **Interpretive:** 32 selected DXF interior wall runs; their interior swing-door cuts remain from v1 and have not been comprehensively rescheduled. The exterior opening schedule below distinguishes DXF-measured horizontal spans from photo-only estimates. Heights, glazing subdivisions and some opening types remain estimates. Some interior wall/finish joints, stair and fixture details are simplified.
- **Roof/deck:** the drainage model pitches along the short axis at 1.7% (assumed, not measured). The deck surface is level at the entered lift above the modeled roof high point. Its 42 in guard and movable stair, furniture and 8 × 8 × 3 ft hot tub are concept objects, not construction details. Check fit, structure, loading, waterproofing, required clearances and access separately.

## Known limits

- The editor is for visual design, not permits or construction. Walk mode uses simplified wall collisions, not stair climbing or full furniture/grade collision. Switch stories using Ground only / Hide roof in Walk around. The exterior stair is a movable concept placeholder, not automatically fitted to the house or railing.
- **Product pages:** Tell Ace and Materials first read same-origin prepared records, then try the public product page directly if its host allows browser access (CORS). For a blocked page, prepare its metadata locally with `python3 pipeline/product_fetch.py 'https://example.com/product'` (or `--html saved-page.html`). The static editor reads the generated record only if `app/data/products/` is served next to it; the single-file build can only use direct browser fetches unless those records are deployed separately. If specs or a usable image are missing, the editor asks once; a direct image URL is also accepted. JSON saves image URLs, not image bytes. GLB embeds textures available when exported.
- **Tell Ace requests:** unhandled requests stay in that browser’s queue and can be downloaded as `design-requests.json`; nothing is sent automatically.
- Local browser saves are device- and address-specific; take a JSON backup to move the design. QA is browser automation, not an on-device iPad or Unreal Engine import test.

## Edit surfaces (Phase 3)

Open **Edit surfaces**, then click or tap directly on the model. Shift-click or tap more surfaces to add them. Drag across the model to select the surfaces under the pointer, or turn on **Select area** to drag a box. Switch to another tool to orbit normally. **Ground only** exposes the lower interior from above.

- **Add geometry** uses the picked point and story. For a doorway, select a single straight interior wall section, then choose **Opening in wall** and enter its width and height. Use **Undo** / **Redo** (also ⌘/Ctrl-Z and Shift-⌘/Ctrl-Z) for edits made here. These are design concepts, not construction details. Wall geometry edits affect the selected section; the legacy shared floor slab is not deletable one room at a time.
- Type or speak “this is a kitchen island,” “make this walnut,” or “delete this.” The mic fills the command field so you can check the words before applying. Where browser recognition is unavailable, the recording can be downloaded and shared with Ace; nothing is sent automatically. Unknown typed commands are kept in the Tell Ace queue.
- Label presets add modeling details such as an overhanging stone top or a cushioned window seat. **Download label examples** exports source-linked examples; the Unreal ZIP includes them too. The export does not retrain the pipeline or look up a matching retail product automatically.
- Edits save in browser storage and travel with JSON backups and the Unreal package. Undo history resets on reload. See `unreal/ops-format.md` for the handoff format; live Unreal sync is not part of this build.

## Reproduce

- Run Phase 3 acceptance: `PYTHONDONTWRITEBYTECODE=1 uv run --with playwright --with pillow python app/qa/design_tool_phase3.py`. It exercises actual mouse and emulated iPad touch input, geometry raycasts, JSON restore, and the Unreal export. Speech recognition is simulated at the browser callback; real microphones and the browser speech service require separate device testing.

- Check the approved exterior and D7–D9/D11: `PYTHONDONTWRITEBYTECODE=1 uv run --with playwright --with pillow python app/qa/design_tool_outdoor.py --output build/quick`. `--exterior-only` runs the release gate: it renders the source revision named in `qa/baselines/owner-approved-2026-12-13/COMMIT` and the current default in isolated Playwright contexts, then requires pixel equality in all four approved views. Keep the approved revision in Git history; no JPEG files are required.
- Generate and verify a private video tour: `uv run --with playwright python pipeline/tour.py` then `python3 app/qa/check_tour.py build/tour/tour.mp4`. Use `--design` with a saved design JSON to tour an edited house. Requires Chromium and ffmpeg.

- Run design-tool acceptance: `uv run --with playwright python app/qa/design_tool.py`. Install Playwright Chromium first, or point `QA_CHROMIUM` at a compatible executable. Catalog pages and images are offline fixtures. For offline Three.js too, point `QA_THREE` at a local `three@0.169.0` package (defaults to `build/node_modules/three`). The test writes desktop and iPad screenshots in `build/quick/`.
- Run desktop QA: `uv run --with playwright python app/qa/check.py`. The script serves the static files on loopback and creates six screenshots and a GLB in `app/qa/`.
- Regenerate the DXF extraction (not needed to run the website): `uv run --with ezdxf python app/derive_plan.py`.

## Revision 2 exterior opening schedule

Wall numbers are zero-based and follow each floor’s DXF outline (start point shown as model X/Z feet). Jamb is an inch offset forward from the listed wall start; heights and sills are in inches above that floor. The FPG DXF/PDF governs horizontal geometry. The 2013 p12/p13 elevations establish floor and ceiling levels but do not label individual sash dimensions; listed sill/head dimensions are estimates informed by elevation proportions and photos, not field measurements. A slider is counted as one rough opening, not one per panel.

| Wall | Start X/Z (ft) | Facade | Type | Jamb (in) | Width (in) | Height (in) | Sill (in) | Horizontal source | Vertical / photo cross-check |
|---|---|---|---|---:|---:|---:|---:|---|---|
| F1/W04 | 11.58 / 0.00 | Bouldin | entry | 241.0 | 36.0 | 96 | 0 | FPG LINE 28C | 001_img4 / 002_img6 |
| F1/W04 | 11.58 / 0.00 | Bouldin | stacked | 464.0 | 34.0 | 82 | 18 | FPG LINE 26F | 001_img4 / 002_img6 |
| F1/W05 | 59.75 / 0.00 | Carport end | frosted | 73.0 | 10.0 | 78 | 15 | FPG LINE 253 | 002_img6 |
| F1/W06 | 59.75 / -15.50 | Interior lot side | slider | 81.0 | 70.0 | 96 | 0 | FPG LINE 274 | 020_img22 / 022_img23, primary |
| F1/W06 | 59.75 / -15.50 | Interior lot side | slider | 213.0 | 95.0 | 96 | 0 | FPG LINE 296 | listing courtyard/hall glazing; operation inferred |
| F1/W07 | 30.33 / -15.50 | Courtyard return | window | 12 | 18 | 84 | 12 | Photo only; inferred jambs | 016_img16, inferred jambs |
| F1/W07 | 30.33 / -15.50 | Courtyard return | window | 67 | 18 | 84 | 12 | Photo only; inferred jambs | 016_img16, inferred jambs |
| F1/W08 | 30.33 / -22.92 | Courtyard long wall | backsplash | 18.0 | 78.0 | 15 | 38 | FPG LINE 402 | 011_img15 |
| F1/W11 | 0.00 / -16.33 | Live Oak end | window | 0.0 | 39.0 | 84 | 12 | FPG LINE 446 | 004_img1 / 038_img39 |
| F1/W11 | 0.00 / -16.33 | Live Oak end | slider | 45.0 | 72.0 | 96 | 0 | FPG LINE 473 | 004_img1 / 038_img39 |
| F1/W11 | 0.00 / -16.33 | Live Oak end | slider | 117.0 | 72.0 | 96 | 0 | FPG LINE 467 | 004_img1 / 038_img39 |
| F2/W02 | 21.67 / 1.00 | Bouldin | window | 9.0 | 34.0 | 82 | 20 | FPG LINE 7AA | 001_img4 / 002_img6 |
| F2/W02 | 21.67 / 1.00 | Bouldin | window | 216.0 | 34.0 | 82 | 20 | FPG LINE A25 | 001_img4 / 002_img6 |
| F2/W02 | 21.67 / 1.00 | Bouldin | window | 330.0 | 34.0 | 82 | 20 | FPG LINE 9D9 | 001_img4 / 002_img6 |
| F2/W03 | 63.25 / 1.00 | Carport end | window | 93.0 | 11.0 | 78 | 23 | FPG LINE A74 | 002_img6 |
| F2/W04 | 63.25 / -15.50 | Interior lot side | window | 73.0 | 34.0 | 79 | 22 | FPG LINE A43 | p12/p13 elevation proportions |
| F2/W04 | 63.25 / -15.50 | Interior lot side | frosted | 183.0 | 11.0 | 76 | 25 | FPG LINE A3E | 034_img35, room correspondence inferred |
| F2/W06 | 46.83 / -17.50 | Interior lot side | ribbon | 5.0 | 82.0 | 35 | 67 | FPG LINE A17 | 024_img26 / 025_img27 |
| F2/W08 | 39.17 / -15.50 | Interior lot side | window | 80.0 | 34.0 | 79 | 22 | FPG LINE 9E2 | p12/p13 elevation proportions |
| F2/W08 | 39.17 / -15.50 | Interior lot side | window | 328.0 | 34.0 | 79 | 22 | FPG LINE 78D | p12/p13 elevation proportions |
| F2/W09 | 0.83 / -15.50 | Live Oak end | window | 47.0 | 70.0 | 70 | 32 | FPG LINE 788 | 004_img1 |

| Facade | Ground | Upper | Total |
|---|---:|---:|---:|
| Bouldin | 2 | 3 | 5 |
| Carport end | 1 | 1 | 2 |
| Interior lot side | 2 | 5 | 7 |
| Courtyard return | 2 | 0 | 2 |
| Courtyard long wall | 1 | 0 | 1 |
| Live Oak end | 3 | 1 | 4 |
| **Total** | **11** | **10** | **21** |

## Revision 2 site and validation

- **Horizontal evidence:** 19 scheduled exterior spans project FPG LINE endpoints directly onto the corresponding wall axis; 2 fireplace-flank windows have inferred jambs from photos. The count test checks the scene against that schedule, not against a field inventory. Interior swing-door layout, ambiguous opening types (including the 95 in opening on F1/W06), muntins and exact corner-window construction are not field-verified.
- **Site registration:** `site-data.js` uses approximately N30°E for house +X based on the A100 long-lot bearings and the north-up Esri roof axis. A100 and p09 put the carport near the alley with a Bouldin approach; the modeled drive is 22′6″ wide. The Esri z20 mosaic at `source/v2/esri-z20.png` stitches nine tiles (columns 239534–239536, rows 431786–431788); it corroborates approximate site relationships, not covered structures or utility anchor measurements. The utility wall follows FPG’s end wall, with fittings and screening interpreted from 001/002/hidden-005. Pole locations, wire heights, the guy anchor, neighbor envelope, tree trunk and actual elevations remain approximate. No pool or spa was added from the proposed work shown on A100.
- **Visual gaps:** some wall/trim joints show fine seams. The lifted deck has no modeled supports. Existing v1 wall junctions, interior collision and stair access are simplified. The camera match is manual, and the shots are not a photoreal or construction-document comparison.
- **QA:** `qa/results.txt` is the fresh automated run. `qa/compare.md` pairs the three requested references and captures; the 038 reference is taken inside the courtyard, not from a public street. `source/v2/qa-red.txt` contains baseline results before the fixes.
