# Sculpt your island — DesignEase implementation design

**Decision:** Make this a constrained 2D profile editor with a procedural 3D assembly, not a freeform mesh sculptor. A sketch supplies the silhouette and placement; words specify the intent; the same deterministic compiler turns either into an editable top, cabinet/support layout, and a set of physical checks. The user chooses any meaningful change to the silhouette. A valid mesh can be saved as a concept; it is not a fabrication release.

## 1. What already exists

Local source inspected at `ef61b46` with working-tree changes in `app/app.js`; this is a repository integration map, not a report about the live deployment.

| Source | Reuse | Do not copy |
|---|---|---|
| `app/bloom-ui.js:65–109,218–303` | Draw → preview → ideas strip; generates previews one at a time; captured pointers and world-plane ray projection. Reuse visual conventions and preview lifecycle. | Bloom draws a box, not a freehand contour. Its pointer lifecycle is not the new tool’s gesture arbiter; account for cancellation and second touches explicitly. |
| `app/cabinet-studio.js:13–45,242–295,299–329`, `app/cabinet-catalog.js` | Catalog dimensions, stock-width selection and plan/export pattern. Cabinet Studio maps words into fields and uses a stable run frame. | Do not use its private `cabinet-studio-v1` save as a second island store, mutate sections, or claim curved stock doors. |
| `app/interior.js:23–39,116` | Existing rectangular worktop, separate waterfall panels, seating setback and an island sink child; good decomposition precedent. | Keep as-built source intact, including sink. Don’t find it by label or replace a sink-bearing island invisibly. |
| `app/surface-edits.js:5,42,68`, `app/app.js:311,450–538,644–646` | Three.js XZ plan projection, selection and Tell Ace dispatcher, scene-level validation, save/history, model export and tool wiring. | Do not replay generic face scaling on procedural parts or let older cabinet/surface parsers steal explicit island commands. |

**New:** island draft UI and gesture ownership, sketch cleanup/candidate ranking, typed text patches, profile-to-parts compiler, rectangular cabinet-fit solver, physical review, dimensioned export. Build those product-specific pieces; adopt narrow geometry libraries. [Moraware CounterGo](https://moraware.com/countergo) is a credible downstream drawing/quote tool: dimensions, curves, waterfalls, slab arrangement and template handoff. It validates the workflow and use of separate pieces; its published workflow does not establish freehand/text editing of a live DesignEase scene. Don’t buy or embed it for this interaction; export a review package a shop can use alongside its existing software.

## 2. OSS evidence and choices

| Source inspected | Code evidence → recommendation |
|---|---|
| [Simplify.js v1.2.4 `simplify.js`, lines 22–112](https://raw.githubusercontent.com/mourner/simplify-js/v1.2.4/simplify.js) · BSD-2-Clause | Squared point-to-segment distance, optional radial prepass, then Douglas–Peucker. Use `simplify(span, tolMm, true)` on **open spans between protected anchors**, not a closed ring with coincident endpoints. ~1.1 KB gzip of shipped source; closed-ring policy is our code. |
| [fit-curve 0.2.0 release source, lines 15–43,56–150,345–375](https://raw.githubusercontent.com/soswow/fit-curve/b019d061ed7e994d1763a82938807ffd82c8d348/src/fit-curve.js) · MIT | Schneider-style chord-length parameterization, iterative fitting and splitting at error; returns cubic control points. API documents **squared** error. Use as a candidate generator, not a closed-loop solver or proof against overshoot; the code also squares its error argument in one retry condition. Independently measure fit error and topology. ~6.7 KB gzip of shipped CommonJS entry; bundle or audit a vendored copy. |
| [$1 JavaScript source](https://www.cs.tufts.edu/~jacob/86/lecture/download_0134.txt) · [UW project/licensing](https://depts.washington.edu/acelab/proj/dollar/index.html), BSD-3-Clause | Arc-length resampling is reusable as a technique. $1 normalizes orientation and scales width and height independently; that destroys two things the user drew. Do not use its normalized recognizer to decide actual geometry. Rank dimensions-preserving candidate fits instead. |
| [tldraw `DrawShapeUtil`](https://raw.githubusercontent.com/tldraw/tldraw/main/packages/tldraw/src/lib/shapes/draw/DrawShapeUtil.tsx) · reference only | Explicit `isClosed` and separate polygon/polyline cases support treating closure as an editor state. Do not lift tldraw or pressure-based stroke envelopes: the finger path is the **slab boundary**, not the centerline of a thick pen. |
| [clipper2-ts 3.0.0 `Clipper.ts`, lines 66–74,132–153](https://raw.githubusercontent.com/countertype/clipper2-ts/589453a8dccf8a5f21426c296031124e6136650f/src/Clipper.ts) · Boost Software License 1.0 | `difference`, `inflatePaths` and `inflatePathsD`; the offset wrapper calls `ClipperOffset`. Use in one adapter for containment, polygon overlaps, seating/support strips and inward offsets; use explicit join and arc tolerances, preserve every returned component. ~30.5 KB gzip of shipped minified MJS; initial pick over WASM. Confirm WebKit/bundler BigInt support; lazy-load and keep legal notices. |
| [Three.js r183 `ExtrudeGeometry`](https://raw.githubusercontent.com/mrdoob/three.js/r183/src/geometries/ExtrudeGeometry.js), [ShapeUtils](https://raw.githubusercontent.com/mrdoob/three.js/r183/src/extras/ShapeUtils.js) · MIT | Shape sampling → cap triangulation through Earcut → lid and side faces; the stock bevel has distinct displacement and vertical layers. Adopt stock **unbeveled** extrusion for v1; never equate its bevel dimensions with the finished outline or slab thickness. Re-check the editor’s pinned Three version before implementation; r183 is the inspected source, not an upgrade requirement. |

Sizes are gzip measurements of npm entries, not an app bundle benchmark. Package tarball integrity was checked against npm metadata; geometry and browser behavior below are implementation targets, not executed feature tests. Chaikin is fine for optional ghost-line rendering but rounds corners and shrinks the outline on repeated passes. Centripetal Catmull–Rom is a useful visual comparator, not the committed profile: it interpolates noisy samples and does not enforce corner/seat/flat-end constraints or simple topology. Full CAD kernels and mesh booleans add complexity without solving intent, cabinet fit or support. Reconsider a B-rep/CAD kernel only if downstream workflows need exact compound surfaces, reliable STEP or complex joinery.

## 3. User flow and gesture contract

1. **Tools → Cabinets → Sculpt island**; also offer it in the side panel for a selected island. Start with `Draw outline` and `Describe it`; numeric starter shapes are the keyboard-accessible alternative. On entering draw, snapshot camera/target, floor, section/visibility settings, controls and selection; show an orthographic, scale-true top view on the selected floor with overhead occluders hidden only in this mode. Select a floor, never infer it from the countertop under the pen. Text-only starts an unplaced ghost; tap to place (or use existing accessible placement UI). With a selected island, text acts on it and does not move the camera.
2. **Draw one loop** with finger, pencil or mouse. Render one thin ghost and a closure indicator; store actual plan points. Snap when end is within ~18 CSS px (tune 14–24) **and** at most 5% of perimeter (initial UX thresholds), otherwise offer `Close outline` with a visible chord or `Redraw`. A bow tie is not consent for a major topology change. Mark the crossing and retain the ink. Tiny/zero-area taps do not create a random island.
3. **Review** up to 3–4 useful, distinct variants in a Bloom-style strip: `Closest to sketch` (default), `Cleaner curves`, a recognizably fitted `Rounded rectangle`/`Capsule` when the error warrants it, and a `Flat end for waterfall` or `More seating room` variant only if it addresses the brief. No filler variations. Compare against the original ghost and disclose changed dimensions/removed concavity, lost seats, or flat-end modifications. Use the same camera/framing for thumbnails; no full room export per option.
4. **Refine** with Tell Ace or local fields: overall length/depth, local radius on compatible profiles, seating span/overhang, waterfall end, edge appearance, material, finished height. Use geometric handles; numeric controls live in the selected panel, not floating labels. Desktop keeps the canvas beside the panel; iPad uses the existing sheet below the model, with one main action in thumb reach, >=44 CSS px touch targets and no gesture area covered. Toggle Plan/3D inside the tool; explicit view changes are allowed, text edits never move the camera. Use `Add island`/`Apply changes` to commit one operation, `Cancel` to restore pre-tool view and leave persisted state untouched.
5. **Existing island:** new custom islands are natively editable. For the as-built one, first offer an adjacent concept or an explicit `Replace in this design` transaction. Hide/restore the original assembly and all bound children in one history action; require an explicit retain/move/remove decision for sink/appliances. Defer replacement if we cannot map child IDs or preserve them. Never alter source house data, never duplicate the old sink, never silently replace a selected object on a multi-selection.

**Gesture implementation:** use one pointer owner in the editor (`orbit | sculptStroke | sculptHandle | objectDrag | …`), acquired before existing handlers. `setPointerCapture(pointerId)`; read optional `getCoalescedEvents()` with event fallback and project via a dedicated Raycaster and current canvas rect (`setFromCamera`, intersect stable world plane, no mesh hit per sample). Map each hit immediately to local mm. Render ink once per `requestAnimationFrame`. Use mode-scoped `touch-action:none` on the canvas before a gesture starts, not on the page. In Draw, one pointer owns the ink; second finger cancels that draft stroke, then either hands both pointers to explicit plan navigation or requires release and a switch to Navigate; do not count on OrbitControls seeing a pointerdown swallowed by capture. In normal selection preserve existing drag, rotate, pinch/orbit, history behavior. Release/reset on pointerup, pointercancel, lostpointercapture, Escape, tab/floor switch, blur, resize that changes the projection midstroke, and unmount; a released pointer must not also select a cabinet. Test after each exit path that normal orbit works again.

## 4. Model and local compiler

All canonical dimensions in **mm**; edited positions and existing app coordinates convert explicitly at the editor boundary (`1 ft = 304.8 mm`, `1 in = 25.4 mm`). Local x is island length direction; local z is depth, clockwise or CCW is chosen in **numeric x/z space**, independent of screen up; x/z origin is fixed at placement (use profile bounds center initially, never recenter when tweaking radius). Island parent contains floor anchor and yaw; all parts, seating ghosts, fixtures and checks use that frame. Height is from **finished floor to top**. Opening signs and panel placement must not depend on sketch starting point, draw direction or current camera.

Example saved `IslandSpecV1` (explicit assumptions for the prompt “kidney-shaped island 10 feet long, seating for 4 on the curve, waterfall ends, 3-inch thick marble”):

```json
{
  "v": 1,
  "id": "isl-7",
  "label": "Kitchen island",
  "levelId": "ground",
  "pose": {"xMm": 5200, "zMm": -3100, "yawDeg": 0},
  "outline": {"kind": "preset", "family": "kidney", "lengthMm": 3048, "depthMm": 1320, "bulge": 0.18, "notch": 0.12},
  "heightMm": 914.4,
  "top": {"materialId": "marble-unspecified", "construction": "mitered-apron", "stockThicknessMm": null, "visualThicknessMm": 76.2, "edgeProfile": "eased"},
  "base": {"kind": "stock-run", "accessSide": "negZ", "catalogLineId": null},
  "overhangRequests": [{"side": "posZ", "targetDepthMm": 381}],
  "seating": {"side": "posZ", "targetCount": 4, "targetKneeDepthMm": 381},
  "waterfallRequests": [{"end": "negX", "mode": "flat"}, {"end": "posX", "mode": "flat"}],
  "cutouts": []
}
```

This is requested intent, not promised geometry; the spec above leaves curved-end waterfalls unresolved and marble stock unconfirmed. Database validator uses discriminated unions and field whitelists, finite only, cardinality/size bounds (start with max 2048 captured points, 64 persisted segments/profile, 1024 tessellated points/profile, 12 islands/scene; align with current 1 MB design import/history budget). Set min/max dimensions from product bounds with a visible error, not silent clamps. Use a versioned profile field: `preset` with template parameters or `path` with closed, stable-ID `line|arc|cubic` segments; keep `cutouts` separately as versioned fixture plan records. A line/arc analytic radius is not the same as visual edge easing. For path features store segment ID and a relative interval or endpoint anchor plus an owner-facing side label. If editing changes topology, remap only unambiguous feature anchors (position + tangent + ancestry), otherwise mark `needs-repick`. Persist the chosen canonical outline and resolved parameter edits, not generated vertices, raw pointer events, caches, or a transcript unless separately and deliberately saved. Optional raw ghost is session-local until confirmed.

Proposed boundaries (`.js` + JSDoc in the existing JS app; types below describe the interface):

```ts
cleanStroke(samples: PointMm[], settings: CleanupOptions): Candidate[] | SketchIssue
applyIslandPatch(base: IslandSpec, patch: IslandPatch): Result<IslandSpec, Conflict[]>
compileIsland(spec: IslandSpec, context: SceneContext): CompiledIsland | InvalidGeometry
buildIslandObject(compiled: CompiledIsland, materials: MaterialResolver): THREE.Group
exportIslandReview(compiled: CompiledIsland): Blob

// CompiledIsland: profile, loops, parts, cabinetModules, seams, seatBays,
// supports (proposed/verified), measuredClearances, issues, rulesetRefs, specHash.
// Issue: {code, kind:'invalid'|'review'|'advisory', featureIds, measuredMm?, limitMm?,
//         sourceRef?, message, fixes: IslandPatch[]}. Geometry and physical review are separate.
```

### Clean sketch without replacing its character

```text
capture in model mm → reject nonfinite → dedupe within ~2 mm → closure consent
if ring crosses/touches itself nonadjacently → mark intersections and stop
canonicalize winding/start after detecting closure; resample every ~10–20 mm with a cap
protect stable corners (turn angle over physical arc-length windows), straight spans,
  and meaningful concavity/inflections; smooth jitter lightly within each span
split cyclic ring at protected anchors (or deterministic opposite extrema);
  simplify each open span with RDP (~5–12 mm) and preserve the anchors
candidate A: line spans + constrained cubic fits; continuous tangent at smooth joins
candidate B: fewer cubics / larger fit tolerance, same corners and concavities
candidate C/D, only if appropriate: fit known profile or explicit feature-enabling variant
for each: adaptive flatten → check topology, error, radius/curvature, slivers, necks
rank by deviation, lost corners/concavity, complexity, requested feature feasibility
return distinct candidates; if fit fails or exceeds budget, keep original + local fix/redraw
```

- Detect anchors using turning over several samples in two world-length windows, not instantaneous angles. Keep long spans with low perpendicular residual as lines. For accepted smooth seams, match the direction of shared tangents with bounded handles; do not smooth across intentional hard corners. Can use the fit-curve source’s `fitCubic` tangent interface behind a pinned wrapper or post-fit continuity validation, but **revalidate** after changes. On a curve overshoot, subdivide/refit with shorter control handles, then fall back to a less ambitious valid path only if it stays within the preview’s deviation budget.
- Fit templates in the drawing’s pose and physical aspect ratio: evaluate oriented bounding box axes/angles (include user axis and both signs, so nearly square outlines don’t flip), match concave features and compare **bidirectional** point-to-curve distances + symmetric difference area. Initial closest-fit test goals on a curated set: p95 deviation ≤12 mm for low-noise traces, max ≤30 mm outside explicitly accepted closure, and no lost intended concavity. Set separate UX thresholds for *suggesting* template fits; do not claim these thresholds are fabrication tolerances. L/C are editable simple rings with real concavities, not convex hulls. Prefer analytic line/arc templates for rectangle, rounded rectangle, circle, capsule and filleted L; preserve ellipse/curves under non-uniform resize explicitly (arcs may become ellipse/cubic; recheck min radius). Kidney uses a small, bounded cubic template with fixed join rules; C is an open-mouth narrow-waist risk, not a polygon hole. Reserve unvalidated freeform cutouts and curved waterfall fabrication for later.
- Tessellate analytic paths by de Casteljau midpoint subdivision with control-to-chord flatness and max segment length; arc sample counts from sagitta tolerance. Use a shared ~0.5 mm chord-error profile for validation/mesh/export (coarser allowed for live ink only). Add explicit split points at seams. Run `simpleRing` on tessellation with robust segment intersections plus zero-area and nonadjacent near-touch checks. For Clipper, quantize into e.g. 0.1 mm grid once at the op boundary; keep rounding separate from fabrication tolerances. Classify holes/components by containment/fill rule. If inset splits into two usable regions, surface both with a warning; never pick the biggest silently. Do not equate valid polygon offset with structurally supported overhang.

### Text edits use the same model and checks

`parseIslandIntent(text, selection, cameraRelativeLabels?) → {targetId, basedOnRevision, patch, unresolved, assumptions}`. Deterministic parser first: signed inputs, mixed imperial (`10' 6\"`, fractions), metric, aliases, explicit add/replace, negation (“no waterfall”), count, named sides/radii. Geometry uses local semantic sides; on first use show `seating side`/`left end` as stable part IDs. Ask if “left” cannot be grounded in last preview orientation or current selection. `more room for four` is a count request, not proof four bays fit. Do not resize from inferred values or choose a replacement target silently. On a sketch, preserve geometry for material/thickness/seating/waterfall edits; template-replacement words like “make this a capsule” generate a candidate, not a silent overwrite.

Optional later LLM fallback on the existing approved Tell Ace server path: validate strict versioned JSON against the same schema with bounded numbers, enums and allowed ops only; no generated JS, meshes, coordinates from arbitrary speech, commands, new URLs, source scene files or API keys in client. Send only needed text + selected island summary, not house data or scans. Requests are revision-tagged; stale replies after another edit, cancel or selection change are dropped. Display proposed change and unresolved conflicts before applying; keep input on error. For requests the app really cannot apply, reuse the DesignEase inbox with verified delivery receipt; don’t claim `Sent to Ace` just because a patch was rejected. Voice, if exposed, gives the same editable transcript and review; drawing and deterministic editing work offline. Unspecified thickness material/stock stays unknown. `3-inch thick marble` defaults to a **3-inch look** proposal with mitered edge, explicitly not a 3-inch solid sheet; selecting solid thick stone requires sourcing and confirmation.

## 5. Parts and geometry

**Worktop:** the finished top profile owns physical extent and clearances. Use `ExtrudeGeometry` for the constant-thickness sheet only; edge treatment is separate from *plan radius*. Render a tiny eased highlight via a profile-aware inward-ring bevel or material first; any geometry bevel must stay within the nominal exterior bounds/depth and first pass topology validation. Do not use uniform stock bevel to model a thick edge. A thick-look apron is a **separate underside return** on compatible straight spans; shaped regions require verified curved/segmented fabrication or a clearly concept-only treatment. Keep visible depth at the edge separate from stock core thickness and subtract apron and support geometry from knee space. Unknown thickness may render with a labeled concept assumption; never export an invented stock thickness as final.

```js
// Compiled CCW numeric x/z outer ring, no duplicated closing point.
function makeSolid(T, outer, holes, bottomMm, thicknessMm) {
  const mm = x => x / 304.8; // DesignEase scene units: feet
  const path = (Ctor, ring) => {
    const p = new Ctor();
    ring.forEach(([x,z], i) => p[i ? 'lineTo' : 'moveTo'](mm(x), -mm(z)));
    p.closePath();
    return p;
  };
  const s = path(T.Shape, outer);
  s.holes = holes.map(h => path(T.Path, h)); // reverse winding relative to outer
  const g = new T.ExtrudeGeometry(s, { depth: mm(thicknessMm), steps: 1, bevelEnabled: false });
  g.rotateX(-Math.PI / 2); // shape +y → world -z; extrusion +z → world +y
  g.translate(0, mm(bottomMm), 0);
  return g;
}
```

**Waterfall:** v1 attaches only to a sufficiently long **straight**, identified planar span. Given an oriented edge `A→B`, obtain an inward normal from ring winding; intersect the side strip with the slab outline, and verify the proposed rectangular/miter envelope fits or show a revised outline. Render a separate vertical piece from floor to counter interface, true panel thickness, constant outer face aligned with the slab edge, no duplicated visible coplanar faces. For miter preview, create complementary 45° interface faces for equal-thickness slab/panel (or render a simplified butt joint explicitly labeled as preview); do not imply a verified miter from two intersecting boxes. Veneer/vein direction and seam IDs are explicit metadata; share slab-space UV transform across top and panel with fold mapping, not world UV that slides on rotation. Keep panel/floor-scribe allowances and hanging support separate; a decorative waterfall is not structural support. For a fully curved end, show `Flatten this end for a stone waterfall` as an outlined diff, or `Keep curve / custom curved cladding — review` with no auto-resolved part. A bent/mitered standard flat slab is not the v1 implementation of a compound-curved drop.

**Base and cabinet fit:** use conservative plan inset for visible reveals, then subtract seating knee zone, waterfall strips, utility lanes and other keep-outs. A uniform inset is a safe candidate region, not the final base. Set an access baseline using explicit `accessSide`, or fit a line through the longest straight candidate side and ask user to confirm; search several shifted parallel straight runs at catalog depths, keeping cabinet fronts aligned. Do not rotate individual rectangular modules to follow the silhouette in v1. Round ends and concave shells become custom fillers/cladding around a straight run. The dimensional solver must distinguish nominal module width, actual envelope, fillers/finished panels and clear appliance opening; persist layout locks, or re-derive only unlocked modules on shape edits. Suggested algorithm:

```text
usable = difference(inset(slab, reveal), union(seatReserve, panels, utilityKeepouts))
for each approved baseline, depth, access direction:
  find spans where entire run-depth strip fits in usable (not just frontage)
  enumerate catalog box widths + required fillers/end panels over each span
  DP/beam search by station in mm: occupied width, exact required modules,
    usable uninterrupted seating, penalty for fillers/cost/extra rotations
  for each placed rect R: difference(R, usable) must be empty within numeric tolerance;
    check footprint edges, back clearances and door/drawer swept envelopes
rank fits by satisfying stated functional constraints first; then usable storage,
  continuous front, smallest fillers, fewest custom pieces; return unfilled gaps as parts
```

Search back-to-back runs only once the single run works; qualify plumbing/appliance zones as constraints, not generator guesses. In a concave polygon the four corners may be inside and an edge still crosses the notch; the rectangle difference check is required. A curved door/filler preview is not a catalog SKU. Visualize curved skin as a sampled vertical sweep or shop-approved segmented panels (toe-kick and reveal separate); report as custom millwork, including whether bend radius is unknown. If no useful run exists, offer a wider outline, rotate baseline, or `Custom base needed`, not tiny cupboards or hidden collisions. Treat countertop overhang support as a layout constraint with its own plan and height envelopes; a ghost bracket never counts as verified substrate or anchorage.

## 6. Physical checks and review output

Use three statuses: **Fix geometry** (no committed invalid shape), **Needs review** (concept allowed, no fabrication-ready label), **Planning checks passed** (only says checks with known inputs passed; still needs field template/sign-off). Distinguish `not measured` and `pass`; don't imply code/accessibility compliance. Diagnostics include measured vs target, location, source ruleset version, and one-click *proposed* fixes without mutating the design automatically.

| Check | Deterministic evaluation / source |
|---|---|
| Fit/circulation | Use floor-level obstacles and finished cabinet/appliance/counter frontages; nearest segments alone may hit the wrong side or ignore a narrow path. Sample along labeled work/walk frontages, find paired facing frontage distances or sweep corridor widths, and include door/drawer/appliance open collisions as a separate overlay; incomplete scene = unknown. General starter profile from the [published NKBA planning guide, guidelines 6–9](https://media.nkba.org/uploads/2022/05/Kitchen-Planning-Guidelines.pdf): work aisle ≥42 in one cook / ≥48 in multiple, walkway ≥36 in. 32 in behind seating with no passage, 36 in to edge past, 44 in to walk past per that edition. Pin edition and inputs; [NKBA’s current edition page](https://nkba.org/planning-guidelines) describes newer guidance. These are planning rules, not universal code; keep project/local/accessibility profile separate. |
| Real seating | That same published profile uses 24 in clear width per diner and **15 in knee depth at 36 in height**, **12 in at 42 in bar height**, **18 in at 30 in table height**. Four seats need at least 96 in effective width **plus** unusable zones/setbacks. Sample feasible bay frames: pack non-overlapping 24-in bays along usable side; on curves test each oriented knee envelope vs base, legs, apron, brackets and adjacent bay, not just arc length. Include vertical knee room and traffic behind occupied seats; don't title a 12-in ledge `full counter seating`. |
| Cantilever/support | Measure from **actual support boundary** under the slab to the outside along local sections, include two-way corner projections, ratio and span between supports; test interference with knees. Choose exact product+thickness+substrate+approved assembly. E.g. [Caesarstone quartz manual, pp. 64–65](https://mos.caesarstone.com/media/1447/caesarstone-quartz-fabrication-and-installation-guide-v0622-gen-english.pdf) includes one-third of total depth and different thresholds for 20/30 mm and corner conditions. [Cambria technical guideline](https://www.cambriausa.com/content/dam/cusa/sales-marketing-collateral/sops/countertop-installation-technical-guideline.pdf) differs. Do not apply universal >10–12 in as structural law or “15 in safe”; unknown stone or unverified anchorage = review, and contradictory vendor rulesets = verify with supplier/fabricator. |
| Slabs, pieces and seams | Use usable trimmed stock for actual SKU/lot, not nominal slab headline; [Cambria specification](https://www.cambriausa.com/content/dam/cusa/sales-marketing-collateral/product-technical-information/product-specification-sheet-english.pdf) lists multiple nominal formats. Treat ~126×63 in only as a scenario, not a catalog default. Check each flattened part (top + panels + aprons) against stock with margins, allowed rotations/grain and kerf. Cheap conservative first pass: fit permitted oriented bounding boxes, no claim they nest together. If no whole-piece fit with unknown supplier mark unknown; with verified stock propose explicit seam alternatives or resize; check seam location/support, narrow webs, radius, sink/cooktop separation, visual grain and installation access. Don’t promise slab count from square footage or claim shop-ready if nesting/handling is unchecked. |
| Construction | Check unsupported widths, cabinet backs and moving envelopes, seams next to cutouts, minimum inside radii/webs, apron-seat collisions, plinth/waterfall fitting on actual floor, fixtures versus plumbing/electrical and ventilation. Record project and vendor provenance; human fabricator confirms slab lot, field dimensions, substrate, anchor/steel plan, edge profiles, seam and access. |

**Review package:** dimensioned SVG/PDF (true dimensions, scale bar, plan/top and end elevation, selected origin/units, part labels, seam lines, cabinet layout, measured clearances), canonical JSON, part/cabinet schedule with stock vs custom, rule versions and unresolved issues; GLB is preview. Optional later DXF in mm with line/arc/spline fidelity, always labeled review until the fabricator validates their importer and field template. No machine toolpaths, orders or quote guarantees.

## 7. Integration, sequencing and acceptance

**Files to add:** `app/island/{spec,profile,fit,poly,layout,checks,compile,render,intent,export}.js`, `app/island-ui.js`, optional `app/island/worker.js`, corresponding unit fixtures and `app/qa` journey. Keep geometry/intent pure JS testable under Node; keep DOM and render allocation on main thread. `app.js` wires callbacks via the existing editor, level roots, same palette and unified history; add a validated optional `islands` collection to v1 design, default `[]` for old designs, typed selection IDs `island:<id>`, history validation/serialization, restore, direct adapter for move/rotation/finish/delete/duplicate, and GLB/export inclusion. Inspect actual `redraw`/export filters, visibility, generic direct edits and scene migrations before wiring; only one component generates the island mesh. Save high-level geometry in one transaction and reduce history payloads if the import cap is approached (do not raise limit without measuring). Reversible source replacement must be represented inside that transaction. Preview group excluded from selection, picking, persistence, estimates and export; preview transforms and status are separate from saved design. Dispose replaced geometry and owned materials/textures explicitly, not shared library materials. Keep last valid render during a failed refinement. If persistence fails, report unsaved and allow download. Unknown version or invalid import cannot overwrite prior state. Persist unknown/unresolved review state or regenerate it from versioned inputs; never restore an obsolete “passed” status after material/pose/regime changes.

**Build order:**
1. Pick fixtures and add red tests; single rounded-rect or capsule seed → orthographic placement → pure compile → 3D preview → Apply → Undo/redo/reload/JSON/GLB. Prove selection/history and coordinate conversions first.
2. Pointer draw slice, topology/closure and fitting, paired variants and fallback. Run on real iPad Safari as well as Chromium and simulated WebKit. Build standard straight-run fit once silhouette is stable.
3. Implement seating envelopes, separate waterfall/apron parts, rule provenance, report layers and demo scenarios. Release flat waterfalls and stock runs first; custom curved end/unsupported layouts are correctly labeled concepts.
4. Wire deterministic Tell Ace patches into that same confirmation flow; offline keyboard/text path, then optional model fallback behind flag. Add dimensioned review package before describing output as usable for fabricator discussions. QA on fixtures before production; use a local or private test scene, no mutation of owner’s repository design data.

**Acceptance matrix:**

| Test | Must observe |
|---|---|
| Jittered rectangle, ellipse, asymmetric kidney, rotated/off-axis capsule, concave L/C, never-called-close long open stroke, bow tie, duplicate/coincident points | Same physical result for equivalent draw directions/starting points within tolerance; no reorientation or squashing; intended kidney asymmetry survives; long gap offered, not auto-closed; self-intersection marked, not quietly unioned. Plot raw, fitted and diff overlays for golden fixtures. |
| Concave offsets and cabinet fit | Inset splitting/emptiness surfaces review; cabinets never cross a notch even when four corners are inside; no collision with doors/appliance swings, knee or waterfall envelope; unknown catalog never invents SKU. |
| 10-ft kidney, four curved seats, both waterfalls, 3-in thick marble | Exactly 3048 mm length, target four not guaranteed, unchanged curve pending explicit flat-end choice, 76.2 mm visual thickness separate from stock; per-bay count and measured limits shown; support review required for unverified product. Compare before/after closeups for mirrored normals, aligned panel faces, no z-fight, top height and underside clearance. |
| Numeric dimensions and support boundaries | Property tests check winding, valid closed meshes after coordinate weld for each solid, positive volume, no zero-area triangles, requested extents, seams and exact mm↔in conversion. 41.9 vs 42.0 in in the specified rule profile; 12 vs 15 in at 36-in counter height; paired panel/apron/priced stock cases unknown vs pass. Test 45° poses and both end signs. |
| Pointer cancellation and camera | Draw on desktop and real iPad, rotate after apply, introduce second finger and release, lose capture, switch floor, Escape, redraw from outside the canvas via capture. No phantom commits; controls restore; no selection misfires; text updates never move the camera. Phone controls don't cover canvas; typed starter can do the full flow without drawing. |
| Text, save and export | “No waterfall”, mixed-unit edit, selected/not-selected ambiguous side, unknown term, timeout/stale replies, a malformed import, legacy scene and sink-preserving replacement. One intentional edit = one history row; Undo/redo restores shape/children, reload preserves pose and profile, unrelated objects unchanged; review package and GLB agree on dimensions. |
| Interaction budgets (targets, not measured) | Main-thread ink update ≤16.7 ms/frame p95; first clean candidate ≤250 ms p95 on target iPad after lift, alternatives ≤750 ms p95 excluding first lazy module load. Start with one preview and queue others; if p95 misses move fitting/boolean/layout to a worker with revision tokens, keep one latest draft and cap point/segment counts. Budget memory by testing 50 successive edits and confirm GPU resources don't grow without bound. |

**Design references, not fabrication specifications:** [Molteni Physis](https://www.molteni.it/en/eu/product/physis) → half-bullnose section and visually thick edge, independent of the plan outline; [Arclinea Kora](https://arclinea.com/en/collection/kora/kora%2C-the-curve-as-a-new-accent-for-the-kitchen/) → tangent rounded corners and material continuity; [Boffi Cove](https://www.boffi.com/en/italian-luxury-kitchens/indoor-kitchens/cove-kitchen) → sculpted top with dedicated seating side; [CEA Atoll](https://www.ceadesign.it/en/news/4-news/780-atoll) → continuous organic perimeter and material-specific skin. These inspire useful starter treatments (rounded, soft-ended, organic), not claims that their custom work is replicable in any stock material. A separate wood bridge or compound-curved skin can be a later distinct part; don't disguise it as today’s stone overhang.

**First build slice:** draw or choose a rounded profile in the existing kitchen, see source/clean outline plus a cabinet-fit and seating preview, commit one editable island, undo it, then reopen the saved scene. If that slice cannot preserve the sketch and normal editor behavior, solve that before adding more styles or AI.
