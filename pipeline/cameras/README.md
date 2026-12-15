# Live Oak camera evidence

## Joint photo reconstruction and separate model registrations

The local research runner feeds all 38 hash-verified listing exports into one VGGT-1B attention sequence. Its per-view depth maps and OpenCV poses represent a dense reconstruction in one arbitrary frame. The lens output is a centered, zero-distortion **effective pinhole estimate**, mapped back through each photo's padding and resize; it is not EXIF, a distortion calibration, or proof of connected interiors and exteriors. Chunking query rows and DPT decoding limits memory without subdividing the global image attention. The ungated weights are noncommercial; keep this run internal. No listing photos go to an inference service.

On an Apple Silicon ML environment (PyTorch, torchvision, huggingface-hub, Pillow, NumPy, SciPy, OpenCV, RoMa, transformers, kornia and Playwright), pin upstream VGGT to `a288dd0f14786c93483e45524328726ab7b1b4ce` and download `facebook/VGGT-1B` `model.pt` at `860abec7937da0a4c03c41d3c269c366e82abdf9` using `hf download` / `hf_hub_download` (Xet). Keep larger inputs out of concurrent GPU jobs; the tested lower-memory input is 392px. Set `QA_CHROMIUM` to an installed browser and run from the repo root:

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTORCH_ENABLE_MPS_FALLBACK=1
export PYTHONPATH=/path/to/pinned/vggt
OUT=build/joint-vggt-new
GLB=build/baked/photo-vs-model/kitchen-r2/baked.glb
PREVIOUS=build/camera-contract/gallery
python3 app/qa/joint_reconstruct.py --weights /path/to/model.pt --out "$OUT/reconstruction"
python3 app/qa/joint_listing.py collect --glb "$GLB" --seeds "$PREVIOUS/results.json" --out "$OUT/matches"
python3 app/qa/joint_listing.py align --glb "$GLB" --reconstruction "$OUT/reconstruction/reconstruction.npz" \
  --matches "$OUT/matches" --out "$OUT/alignment" --log "$OUT/alignment/journal.jsonl"
python3 app/qa/listing_bake_audit.py "$GLB" "$OUT/strict" --debate "$OUT/alignment/cameras.json" \
  --masks "$PREVIOUS/masks.json" --gate
```

The tensor is square, but the contents follow VGGT's pad mode: resize the long side to the requested size, round the other to the nearest patch (14 px), then center-pad with white. Store the exact affine, including different rounding scales by axis, and invert it before interpreting focal length. Cached 392px inputs were already letterboxed (scales differed by <0.2% on the native listing images), so the systematic 1.33 `fy/fx` ratio was in VGGT's focal predictions, not introduced by reversing a square stretch. Preserve both raw axes in the artifact. The square-pixel pinhole prior pools focal lengths in log units after unpadding; this removes axis stretch, not uncertainty in focal magnitude or true lens distortion. Depth lifting and photo projection use the same corrected rays. Do not reuse an old reconstruction as a release candidate.

The cached render proposals supply correspondence search locations only. Lift the same matches through VGGT and frozen model depth, exclude padding from depth support, reserve held tiles, and exclude model/photo neighborhoods around named validation junctions. `liveoak-joint-groups.json` partitions the gallery into the exterior and separately named interior spaces from the photo inventory and opening map; provisional or unresolved identifications are labeled as such. `--groups` accepts another complete non-overlapping partition. Fit a separate proper similarity (uniform scale, rotation, translation) per group, with no borrowing across rooms. Require 3 supported views for exteriors and larger rooms and 2 for rooms with exactly 2 images; a singleton cannot establish a joint alignment. Per-view refinements use only fitting tiles and keep the lens fixed. `registration.json` separates cluster support, withheld tiles, and named controls. A missing named junction, implausible camera, or any independent reprojection over 5 native pixels blocks the photo before strict raster metrics. Neither rejected views nor partial-match diagnostics certify a camera.

**Cached-depth diagnostic after the correction:** `build/joint-lens-legacy.EK0X9d` processed all 38 exports in 15 groups using `--diagnostic-legacy` and the previous 392px depth/pose output. Kitchen (592 fitting inliers, 0.55 ft median) and dining (732, 0.74 ft) produced provisional group transforms. The exterior did not have joint 3D support; neither it nor the other 12 groups produced a transform. The worst held-out kitchen reprojection was 100.3 px versus the unchanged 5 px limit. Strict gate: 0/38, no raster comparisons; the diagnostic cannot promote a camera. Fresh VGGT inference is required to evaluate the new preprocessing.

**Previous whole-house baseline:** the 392px run jointly produced cameras and dense depth for P05–P42 in 69.1 s. Native effective `fx` ranged 464–1,225 px, `fy` 627–1,625 px; the systematic ~1.33 `fy/fx` imbalance makes these provisional lens estimates. The one transform had 1,068 fitting inliers (14,600 fit matches), supported by nine kitchen/dining/living/entry views and no exterior views. Inlier median/p90 were 0.658/1.021 ft. This is an interior-cluster fit, not verified registration of the whole house. Named holdouts exceeded 5 px in all six photos with recipes (worst per photo 109–611 px); 32 lacked independent named controls. The unchanged strict gate rejected all 38 before raster scoring (exit 1); the 280px control also verified 0/38. No geometry discrepancy can be isolated from the rejected poses. Main artifacts: `build/joint-vggt/reconstruction-392/reconstruction.{json,npz}`, `build/joint-vggt/final-392/{registration.json,cameras.json,strict/manifest.json}`.

## Render-and-compare localization

`app/qa/render_localization.py` uses the frozen baked GLB with all house layers visible. It samples cameras inside plan-room polygons (consensus room if available, all rooms otherwise), retrieves with DINOv2, and matches the shortlist with LoFTR or RoMa. RGB is rendered for retrieval; shortlisted views additionally get depth and mesh-ID passes. Correspondences are lifted from depth in scene feet and spatially deduplicated. Before pose fitting, native photo lines determine a fixed focal length and vertical principal point under a centered-horizontal, square-pixel, zero-distortion model. The lens is rejected if three orthogonal line families cannot independently pin compatible intrinsics across split line sets. Pose uses fixed-intrinsic PnP-RANSAC and joint refinement on dense points and nearby structural edges, excluding the named junctions and their line support. Two well-spread nonparallel architectural planes must support the matches both before RANSAC and among its final inliers. Whole photo tiles are excluded from the dense residual; their scores are not independent of full-photo line calibration or retrieval. Iterations and shortlisted cameras are ranked only on fitting data; named controls aren't used to fit or select either. Hundreds of dense matches can still describe one badly localized wall, so they do not replace the independent named controls. The strict raster checker is unchanged.

```sh
BASE=build/baked/photo-vs-model/kitchen-r2
OUT=build/loc-roma-new # new directory per run
export QA_CHROMIUM='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
export PYTORCH_ENABLE_MPS_FALLBACK=1
# In the local ML venv with torch, torchvision, kornia, transformers, romatch,
# opencv-python, scipy, pillow, playwright, trimesh and onnxruntime installed:
python3 app/qa/render_localization.py --plan app/legacy-rooms.js \
  --index pipeline/photo_index.json --prior build/marked-liveoak.f2BIUR/results.json \
  --glb "$BASE/baked.glb" --weights build/camera-weights/segformer.onnx \
  --controls pipeline/cameras/liveoak-render-holdouts.json --out "$OUT" \
  --log pipeline/training/cameras.jsonl \
  --step 2.75 --yaw 20 --top 6 --matcher roma --exterior-min-grade-ft=-2.5
python3 app/qa/listing_bake_audit.py "$BASE/baked.glb" "$OUT/strict" \
  --debate "$OUT/cameras.json" --masks "$OUT/masks.json" --gate
```

Pre-cache public DINOv2-small weights (the runner uses `local_files_only=True`); match weights are public and run locally. LoFTR baseline used `--step 1.5 --yaw 15 --top 16 --matcher loftr`. Results bind the photo and GLB hashes. A report's `best` row can be a preliminary fit used only for diagnostics; check `camera_verified` and the strict manifest before exporting. Mesh IDs on this merged bake resolve mainly to story layers, not named objects. Coherent signed residuals are leads, not geometry corrections; check an unaffected landmark group and plan/elevation source before moving anything.

Measured on the MacBook: RoMa gallery **0/38** strict (exit 1), 18,117 unique retrieval renders, 674 s summed per-photo time, 14.0 s median. Five photos reached 200 fitting inliers: P11 853, P16 1,398, P26 231, P29 201, P42 1,481. Held-tile median/p90 were 2.2/6.2, 2.4/3.9, 18.7/39.9, 3.0/10.8 and 2.3/3.9 native px respectively; these are matcher residuals, not independent verification. The LoFTR gallery also rejected all 38 (74,709 unique retrieval renders, 420 s summed, 3.1 s median). For a two-view rerun use `--controls pipeline/cameras/liveoak-render-holdouts.json --only P11 P26 --top 8` and the same `--only` on the strict audit. The extra P11 controls use previously recorded P03 native photo seeds scaled to the P11 derivative and the current GLB catalog opening corners; no pixel was derived from the fitted camera. P26 replaces four stale kitchen-window 3D controls with the catalog's F1-W08-18 corners. That run rejected both: P11 798 inliers, 2.8/5.5 px tile median/p90, with the first upper Bouldin sash head projecting ~6 px too high at both corners (8.0–8.4 px total, all nine other named points <5 px); P26 231 inliers, 18.7/39.9 px tile median/p90, so its larger local residuals cannot isolate geometry from camera error. No model edits were made. Manifests: `build/loc-roma-gallery/strict/manifest.json`, `build/loc-gallery01/strict/manifest.json`, `build/loc-roma-holdouts02/strict/manifest.json`.

### Four close exterior candidates: named holdouts

Rerun with `--controls pipeline/cameras/liveoak-render-holdouts.json --only P11 P16 P29 P42 --top 8` and the same `--only` on the strict audit. Photo seeds identify named junctions on the native JPEG, with line-support measurement; model points are from the separate design GLB, in scene feet. The dense fit excludes neighborhoods in both image and world coordinates around the named points, and does not rank cameras on their errors. These are manually seeded candidate identities, not an automatic semantic corner matcher. P11 already had 11 named checks; this fixture adds 31 across the other three views. The two original-photo/export pairs P03/P11 and P02/P16 are not extra independent captures.

| Photo | Named checks | Fit inliers | Held-tile median / p90 (px) | Worst named (px) | Strict |
|---|---:|---:|---:|---:|---|
| P11 Bouldin | 11 | 787 | 1.95 / 6.20 | 10.66 | Rejected |
| P16 Bouldin | 10 | 1,193 | 2.03 / 6.22 | 13.20 | Rejected |
| P42 entry/carport | 10 | 1,311 | 2.69 / 4.55 | 9.69 | Rejected |
| P29 Live Oak corner | 11 | 136 (preliminary fit) | 5.11 / 8.74 | 9.73 | Rejected |

A second diagnostic fit excluded the entire named feature being checked, then required exactly one compatible native line intersection within 8 px of its projection and agreement within 3 px of the seed measurement. Only 3/11, 1/10, 3/10, and 3/11 identities corroborated (table order). These alternate fits can themselves be poorly constrained; report this as corroboration, not proof of identity. `liveoak-exterior-corroborated.json` preserves the screened subset separately from the full seed recipes; it does not certify a pose. The unchanged release audit returned 0/4 (exit 1) for both candidate sets, hence no verified export. The prior full gallery remains 0/38; this round reprocessed only four. A three-interior-photo transfer pilot per property used cached Hank and Banister bakes and plan floor datums in an isolated browser renderer. Neither house produced a room-consistent fit (Hank 0/3, 4,032 retrieval views; Banister 0/3, 3,192 retrieval views). These are pose trials, not independent verification of either property. The four normal-color internal sheets are `build/quick/review-P{11,16,29,42}.jpg`. Independent diagnostic raster scores, without granting camera validity, were edge median/p90 2.22%/20.84%, 0.80%/7.16%, 1.40%/7.19%, and 16.00%/27.01% respectively (table order), with estimated silhouette IoU 0.470, 0.738, 0.534, and 0.514. The silhouette is a photo-only segmentation estimate, not a manually traced mask. See `build/loc-four/fresh/results.json`, `build/loc-four/strict/manifest.json` and `build/loc-four/fresh-pairs/internal-raster.json` for run evidence.

**P11 window F2-W02-9:** the original 2013 permit p12 east elevation, calibrated by its 142-inch floor-to-floor dimension, puts the rough head at about 96–97 inches above upstairs FFL. The first opening is at drawing x≈1157–1201 in the rotated 3423-pixel reference frame (the previously stored x=1222 was beyond its right jamb); at full scan resolution the outer head stroke is y≈1413–1414, while the nested trim line is y≈1418. The sill has several lines near y≈1550–1555, converging on the floor datum; the scheduled aperture sill is 3.41 inches above FFL. GLB frame and glazing bounds, using the 11 ft 10 in slab datum, are 96.26 inches at head and 3.41 inches at sill. No >1-inch head discrepancy is supported; the scan does not resolve a different sill datum at that precision. The earlier P11 fit put both heads 6.1–6.3 px above the photo; the fresh fit put them 3.7–3.9 px high and 8.7–10.0 px right. Because the pose fails independent checks and the photo and permit may show different edges, do not attribute the residual to a proven as-built change or move the model. No default geometry changes.

### Below-grade camera regression

The earlier P29 candidate was upright in OpenCV (world up projects toward image top), but its eye was 7.58 ft below first-floor datum, more than 5 ft below the modeled street/grade. An under-ground view can look inverted or lose the building without any axis conversion error. The browser regression renders three known world markers on an asymmetric, rolled camera with unequal focal lengths, skew, off-center principal point, and a high-DPI browser. Native RGB and mesh-ID centroids agree with the independent pinhole projection within 1 px, and the depth pass lifts the marks back to their world positions within 0.015 ft per axis. This checked both renderer paths without changing their conversion.

Exterior localization takes a documented conservative minimum grade in scene feet, rejects inverted or effectively underground fits before ranking, and does not turn rejected poses into a side-by-side. Live Oak's `-2.5 ft` bound is rounded down from permit p12/p13 high point C (560′-11″ versus first FF 563′-4½″) and the modeled street near `-2.16 ft`; the additional 1-ft eye clearance is a conservative screening prior, not a surveyed local street elevation. Buried and inverted synthetic fits previously returned 700 inliers at near-zero RMS; the new regression rejects both and preserves the upright, above-grade control.

Dense tile residuals use native photo coordinates and exclude the selected tiles from pose fitting and candidate ranking. They are not independent localization evidence: full-image retrieval and correspondence inference see the photo, nearby tiles can share long edges, and a confidently wrong match can be consistent across tiles. Independent named photo corners remain separate. Three re-fits had held-tile medians of 2.82, 2.26, and 2.70 px (P11, P16, P42), but worst named checks of 8.37, 13.14, and 9.84 px respectively. P29 had no usable replacement. Strict comparison: **0/4**, exit 1. Internal native-raster spot checks on the three candidates gave median/p90 2.00%/17.60%, 0.90%/6.90%, and 1.40%/7.28%, with photo-only estimated silhouette IoU 0.468, 0.735, and 0.534. The visual review rejected framing on all three. No default model changes or verified pairs. Run evidence: `build/camera-contract/four`, `build/camera-contract/after/internal-raster.json`.

The full corrected RoMa gallery also ran against the same frozen GLB: 38/38 source images processed in 661 s summed per-image time, four candidate fits reached 200 dense inliers (P11/P16/P26/P42), and none qualified for strict raster scoring. The unchanged strict gate returned **0/38**, exit 1. See `build/camera-contract/gallery/strict/manifest.json`. This is a rejection at the camera-evidence step, not 38 raster measurements.

### Fixed-lens, multiple-surface rerun

Re-rendered the previous best proposal's input view and reconstructed its inlier set by applying the frozen pose and original 5 px threshold to fresh RoMa matches (not the original sample arrays). Plane support is measured in scene feet; Z/X/Y denote the plane normal. The projection Jacobian is scaled with image width, radians, median-depth translations, log focal length and image-height principal-point units. Correlations are local linearized estimates, not calibrated confidence intervals.

| Photo | Reconstructed inliers | Plane support (inliers per plane) | Free / fixed lens condition number | Focal / wall-normal distance correlation (absolute) |
|---|---:|---|---:|---:|
| P11 | 831 (798 originally) | Z: 656/85/40; X: 19; unassigned: 31 | 2,517 / 179 | 0.998 |
| P16 | 1,072 (1,188 originally) | Z: 715/265/33/23/16; unassigned: 20 | 3,517 / 203 | 0.995 |
| P42 | 1,327 | Z: 639/115/36/31/20/19/16; X: 179/82/36/25; Y: 33; unassigned: 96 | 218 / 18 | 0.961 |

P11 and P16 substantially support the hypothesis: 94% and 98% of reconstructed inliers respectively lie on parallel surfaces. P42 does have significant off-axis support, so planar concentration alone does not explain its framing error. With the lens locked, neither 3D scatter nor parallel facade offsets satisfy the surface check. A contributing surface needs at least 12 matches (16 for the 200-inlier fit), 6% of the remaining inliers, spread through three distinct 12×8 photo tiles and at least 0.40 ft robust spread on both in-plane axes. The stricter surface check is scoped to architecture aligned to the scene axes.

Full MacBook rerun: **0/38 verified**, strict gate exit 1. Of 38 native photos, 32 did not yield a stable supported calibration under this lens model. P18/P19/P24/P28/P33/P41 reached pose fitting; none reached a usable pose. At the proposal level, 26/36 failed the two-surface check before or after residual filtering, nine lacked enough raw matches or fixed-lens consensus, and one lacked image coverage. No candidate reached strict raster measurements; do not interpret this as 38 measured raster failures. No new review pair or verified export was produced. Artifacts: `build/fixed-photo-lens-gallery/{results.json,journal.jsonl,strict/manifest.json}` and `build/audit-camera-degeneracy.log`. Regression exercises a planar wall plus clutter, parallel surfaces, second-surface loss during fitting, and a fixed photo-only lens despite biased match data.

## Numbered native-photo corners

`app/qa/marked_listing_cameras.py` uses the frozen unmerged design GLB and matching bake from the previous camera runner. Two verified model families independently identify the room and visible walls from labeled plan views. Only their shared walls and exact, unique landmark-to-mark matches are used. Marks come from intersecting supported OpenCV line segments on the native photo, not from a camera projection or a model's pixel guesses. A camera still needs at least six fitting points and three withheld points, with every withheld reprojection within 5 px, before the unchanged strict audit can compare the rendered result. Raw replies, native segments, image/model hashes, and rejection reasons stay in the run directory. Use hosted inference only for photos and plan derivatives approved for that route.

```sh
BASE=build/baked/photo-vs-model/kitchen-r2
OUT=$(mktemp -d build/marked-cameras.XXXXXX)
PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with onnxruntime --with scipy --with opencv-python --with pillow \
  python3 app/qa/marked_listing_cameras.py --house liveoak --root . \
  --index pipeline/photo_index.json --prefix photos/mls/ --plan app/legacy-rooms.js \
  --design "$BASE/design.glb" --glb "$BASE/baked.glb" --weights build/camera-weights/segformer.onnx \
  --out "$OUT" --log pipeline/training/cameras.jsonl --models cc/claude-sonnet-5-5 codex/gpt-5.6-sol
PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with scipy --with opencv-python --with pillow --with playwright \
  python3 app/qa/listing_bake_audit.py "$BASE/baked.glb" "$OUT/strict" \
  --debate "$OUT/cameras.json" --masks "$OUT/masks.json" --gate
```

For a pilot pass, give the same `--only` IDs to both commands. An initial four-photo Claude/GPT pilot found six exact shared marks in exterior P29 and two in kitchen P26. Neither had enough controls; the other two views lacked wall agreement. The gate rejected all four. Avoid expanding the batch on a slow route until both models return usable image reads. A complete photo manifest with zero verified comparisons is a rejection, not a camera pass. The raster check still requires matching edges in both directions, silhouette overlap, and measured held-out render junctions. Do not tune the pose to these checks.

Full Live Oak Claude/GPT run (initial catalog): strict audit **0/38**, exit 1. The two readers did not agree on a usable view for 22 photos. The other 16 had fewer than nine shared landmarks. Nonzero exact shared marks: P10 2, P15 2, P18 3, P21 2, P26 2, P28 2, P41 2; all other photos 0. Median 39.6 s/photo (concurrent calls across photos); no camera reached holdout scoring, so there are no holdout or raster residuals. Case artifacts: `build/marked-liveoak.f2BIUR/strict/manifest.json`. The catalog now includes split island worktops; the initial run did not use that addition.

## Independent named pointers (previous baseline)

Use the unmerged design GLB and its corresponding frozen bake. The design GLB supplies model-space junctions and a numbered plan sketch. Neither pointer sees the other's output or projected photo coordinates. Use `--models A B` for different local Ollama models, or the default for two blind prompts to the same model (not independent model families). Reject missing, reused or disagreeing picks (>2% of width) and require a supporting native-image edge intersection. Fit from the remaining controls, reserve about 30% for the 5 px reprojection check, and run the unchanged native-raster gate on the bake. The report stores raw replies, per-landmark status, model/photo hashes and elapsed time. Use a fresh output directory per run.

```sh
BASE=build/baked/photo-vs-model/kitchen-r2
OUT=$(mktemp -d build/named-pointers.XXXXXX)
PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with onnxruntime --with scipy --with opencv-python --with pillow \
  python3 app/qa/named_listing_cameras.py --house liveoak --root . \
  --index pipeline/photo_index.json --prefix photos/mls/ --design "$BASE/design.glb" \
  --glb "$BASE/baked.glb" --weights build/camera-weights/segformer.onnx \
  --out "$OUT" --log pipeline/training/cameras.jsonl
PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with scipy --with opencv-python --with pillow --with playwright \
  python3 app/qa/listing_bake_audit.py "$BASE/baked.glb" "$OUT/strict" \
  --debate "$OUT/cameras.json" --masks "$OUT/masks.json" --gate
```

For generated properties supply `--root` with the local listing folder, omit `--index` and `--prefix`, and use the matching design/bake artifacts. The strict browser command above remains Live Oak-specific. Start a new pointer on a small exterior/interior pilot: a general-purpose vision reader can give syntactically valid JSON while recycling the same point for unrelated corners. Do not spend a full gallery run on that model before it demonstrates distinct, image-supported observations. The catalog currently supplies opening/frame and island corners, not ceiling or stair points.

## Proposer / critic camera run (S6–S7)

`app/qa/train_listing_cameras.py` accepts a frozen baked GLB, native photo inventory/directory, registered floor polygons, and a local ONNX SegFormer B0 ADE20K model (Xenova export, `onnx/model.onnx`, SHA-256 `3e5c18a4be395f16646438d54c42377ddc202edfa33d5eced0c9506de75c44c2`). It runs locally. The semantic masks are photo-only estimates, not reviewed annotations; exterior neighbors, interior furnishings, glass, and occlusion can lower IoU or contaminate edge evidence. Keep the raw overlays internal.

```sh
GLB=build/baked/photo-vs-model/kitchen-r2/baked.glb
OUT=$(mktemp -d build/camera-debate.XXXXXX)
PYTHONDONTWRITEBYTECODE=1 uv run --python 3.12 --with onnxruntime --with scipy --with opencv-python --with trimesh --with pillow \
  python3 app/qa/train_listing_cameras.py --root . --plan app/legacy-rooms.js --legacy --glb "$GLB" \
  --index pipeline/photo_index.json --prefix photos/mls/ --controls pipeline/cameras/liveoak-lines.json \
  --weights build/camera-weights/segformer.onnx --out "$OUT" --log pipeline/training/cameras.jsonl --house liveoak
PYTHONDONTWRITEBYTECODE=1 uv run --with scipy --with opencv-python --with pillow --with playwright \
  python3 app/qa/listing_bake_audit.py "$GLB" "$OUT/strict" --debate "$OUT/cameras.json" --masks "$OUT/masks.json" --gate
```

The proposer searches plan-room eyes and exterior stations, associates long native segments to model creases, and robustly refines pose, focal, vertical optical center and radial distortion. The critic uses separate named photo/3D junctions, reporting signed residuals; wrong-view feedback switches seeds rather than tightening the same fit. Critic landmark coordinates are not optimization targets. The unchanged raster judge can consider the first passing frozen candidate only after the 5 px projection check; no named holdouts means no approval. The journal records each rejection, not a training-weight update. For a generated property, omit `--legacy` and use its registered `house.json` and listing photo directory; `photo-index.json` in the output preserves per-photo identity and the provisional interior/exterior classification. The Chromium audit command above uses the Live Oak editor/inventory; candidate generation on another house is not a strict browser verification there.

Run results: Live Oak **0/38**, 190 proposals, median 0.69 s/photo for proposal and criticism (not render time); 36 lacked named holdouts, two failed the 5 px limit. The best worst-point error from the new proposals was 552 px for P12 and 197 px for P26, versus 30.7 / 360.9 px in the original line-first method. Neither method passed, and nearest-edge association selected wrong views despite strong fit support. The four diagnostic reference views scored 0.46–0.54 IoU against the automatic estimates; none were accepted. Hank generated 200 proposals for 40 photos, Banister 175 for 36; neither had a verified camera. One Banister photo also lacked enough detected lines. Next evidence to acquire: named, plan-supported junctions across several visible planes; retain the original line-first calibration as a comparison rather than replacing it with the anonymous edge-fit winner.

## Exterior residual lens bend

Use `app/qa/exterior_lens_audit.py GLB NEW_OUT` with OpenCV, SciPy and Pillow, then run `listing_bake_audit.py GLB NEW_OUT/strict --debate NEW_OUT/cameras.json --masks MASKS --only P06 P11 P12 P16 P29 P32 P37 P41 P42 --gate` with Playwright. The pilot uses a one-coefficient centered radial model on the native JPEG; a physical camera profile or a valid transform for an Upright/cropped export is not inferred. Native gradient traces, with duplicates collapsed, estimate the bend without seeing the model. Separate full traces must corroborate the correction before it is applied. Compatible uncropped EXIF or independent orthogonal photo lines fix the effective matrix; preset disjoint architectural junction groups test the frozen pose. The existing native-raster judge compares against unchanged JPEG pixels (including warping the render and its mask for a validated nonzero coefficient). The strict thresholds did not change.

Live Oak result (`build/lens-final.0Goj0W/audit`): **0/9 exterior listing exports verified**, no strict raster comparisons and no pairs. Eight lacked sufficiently distributed edge traces. P16's proposed correction improved held-trace median straightness by only 0.034 px, with incompatible split coefficients, so it was not applied. Of the four views with disjoint point sets, P16/P29/P42 also failed to constrain a stable effective focal matrix. P11's uncropped EXIF control fit correctly kept the other seven junctions within 2.26 px, but missed the withheld first upstairs sash by 9.73–16.00 px. Both heads projected ~8.5–9.1 px high and ~9.4–13.2 px left, equivalent to about 7.6–8.1 in vertically and 8.4–11.7 in horizontally on a constant-depth image plane. This is not a measured wall/window displacement. A cold default-editor scene check reproduced 142 in floor separation, −24 in carport elevation and 276 in parapet top above first FF (permit pp12–13); these gross heights do not explain the photographed sash miss by themselves. The permit sash head check described above supports the existing head height. Reconcile the sash/frame edge and cross-story horizontal registration against the measured sources, not by moving the house to fit a rejected pose.

### Entrance-side sash: permit and second capture

The withheld P11 feature is the first narrow **upstairs east/Bouldin opening `F2-W02-9`**, not the entry door or the end-wall window. Raw FPG upper-plan marks `7A8/7AA` span 34 in; `A23/A25` and `9D7/9D9` locate its neighbors. The cold default editor's visible frame and glazing bounds for all three are 3.41–96.26 in above the upstairs finished floor. Permit pp12–13 agree on the first/second FF datums (563′-4½″ / 575′-2½″, difference 142 in). Page 12's east view shows this opening; the west/north views are not second views of the same sash. Re-reading the native embedded scan, the first rough head spans both jambs at y≈1413.1–1414.4 in the rotated 3423-pixel reference, with the inset line at y≈1418. The head is ≈96–97 in AFF; the crowded base strokes are near FF, not evidence for an 8-in drop. The older x=1222 pick is outside the jambs (confirmed blank at the head); x≈1180 is inside. No exact written sill/head callout was used: these are elevation line measurements calibrated by the written story heights. No opening geometry was changed.

P16 is a different capture from P11 (not the P03 original of P11). The fresh exterior audit with the whole sash excluded from pose fit could not independently calibrate the effective lens of the edited P16 export. As a diagnostic only, reprojecting the existing frozen dense P16 proposal, which excluded named junction neighborhoods, put the two held heads 9.0–9.7 px high (about 7.5–8.0 in at the proposed image-plane depth) but its sill residuals were −5.2 / +1.5 px vertically, and a separate fireplace corner missed by 6.9 px. P11's fresh fit used seven other corners (1.74 px RMS); the withheld heads were 8.5–9.1 px high and the sills only 0.4–1.4 px low, with substantial horizontal misses. In both frozen poses an 8-in translation worsened both sill reprojections; in P11 it also put the sill 4.59 in below the permit's upstairs FF. A real as-built sash-size difference, selection of a frame vs. trim edge and misregistration remain hypotheses, not measured causes or grounds to move the window. The unchanged exterior gate rerun verified **0/9**, with no accepted camera or strict raster pair. Local receipts: `build/window-check.j4DqxO/` (`default-mesh.json`, `withheld-sash-comparison.json`, `retry/lens-results.json` and `retry/strict/manifest.json`).

### P11 control spread and horizontal permit check

The dense fitting set was not literally one wall, but it was dominated by it: 656/831 reconstructed fitting matches on the main Bouldin plane, 781/831 (94%) on parallel planes, and only 19 on the perpendicular plane. The seven named fitting controls likewise used five points at Z=0 and two at Z=1.17 ft: 28.08 ft along the wall, 12.12 ft vertically against a 23 ft parapet, and 3.83 in RMS from their best-fit plane. The normalized projection Jacobian had condition numbers 1,919 with focal/vertical optical center free and 129 with the lens fixed; the local focal/camera-to-wall distance correlation was +0.9999. This diagnoses weak depth leverage, not a failure of the independently fixed lens.

With the target sash's four corners still withheld and the same EXIF matrix and 5 px cutoff, a middle-sash head corner measured on full-resolution P03 (the original of P11) and scaled to P11 extended the fit to 19.86 ft high. Worst withheld error fell from 16.00 to 6.95 px, but it still failed. Three measured candidate junctions at the carport pier/canopy/slab were tried to bring in a perpendicular return and lower elevations. Without the added head the fit accepted just one pier point, lost the original house corner by the carport (14.0 px), and still missed the target by 6.89 px. With the head and pier points together there was no consensus at 5 px. Fascia endpoints and the other middle-sash head did not have unambiguous edge support. Do not promote any of these candidates or count the pier as verified second-wall coverage. The 9–13 px leftward residual at the original pose shrank to 0.6–5.4 px after adding just the higher point, without moving the sash.

**Sideways, independent of the photo:** On 2013 permit PDF p12, `01 East Elevation`, the two printed 40 ft spans calibrated the horizontal axis (2.269 and 2.255 px/in on the upright 5134 × 3317 embedded scan). No written dimension to the target jambs was identified; this is a scaled ink read. Relative to the enclosed carport-side edge, the permit puts the first upper sash center about 479 in toward Live Oak versus 473 in in the measured FPG model. Its visible outline reads about 28 in wide versus the FPG jamb span of 34 in (7A8/7AA). The ground-floor Bouldin window F1-W04-464 is about 388 in farther toward the alley than the target center in the elevation, vs 376 in in the measured model. The other upper centers read about 3 in toward Live Oak and 3 in toward the alley relative to their FPG counterparts, so these line picks do not support one uniform story shift. The permit is a design drawing; edge conventions and as-built differences are unresolved. The permit center is toward Live Oak from the model, the opposite direction from moving the model right to compensate for the original P11 image residual. Keep the measured jambs and heights. No camera or raster pair was promoted. Local receipts and replay probes: `build/p11-station-audit/{pose.json,permit-station.json,refit.py,permit_station.py}`.

## Line-first listing comparison

Run from the repo root with a fresh output directory:

```sh
PYTHONDONTWRITEBYTECODE=1 uv run --with scipy --with opencv-python --with pillow --with playwright \
  python3 app/qa/listing_bake_audit.py build/baked/photo-vs-model/kitchen-r2/baked.glb \
  build/listing-line-audit --cameras pipeline/cameras/liveoak.json --approved-exteriors
```

Set `QA_CHROMIUM` to an installed Chromium executable or install Playwright Chromium first. `liveoak-lines.json` stores manually identified axis/feature seeds tied to native photo hashes, not camera settings. LSD measures real line support and junctions. The solver initializes a centered, square-pixel camera from three orthogonal line families and two physical junctions, then jointly refines pose and focal length without fitting the holdouts. A withheld junction over 5 native pixels rejects the camera. The native-raster render must separately pass bidirectional edge median <1% and p90 <2.5% of width, house-mask IoU >0.90, and every named held-out render junction <1.5% of width (at least three). Supply independent binary PNG photo masks at native resolution via `--masks masks.json`: each photo ID maps to `{"file":"relative.png","photo_sha256":"…","mask_sha256":"…"}`. The model mask comes from the visible baked house layers, excluding site and sky. Missing mask, missing correspondence, or an unknown view fails closed. `--approved-exteriors` renders diagnostic-only reference poses; those can never pass. The manifest gives a reason per photo and individual measurements wherever supported.

Strict Chromium rerun (`--gate`, 38 listing images, exit 1): 0 verified, 38 withheld. The four earlier references all passed the old one-way 2% rule; all four fail both new edge criteria even without masks. The values below are diagnostic reference-render scores, not verified camera scores.

| Listing photo | Bidirectional median / width | Bidirectional p90 / width | Photo mask IoU | Largest camera holdout |
|---|---:|---:|---:|---:|
| P12 | 1.51% | 8.10% | Not measured | 30.67 px |
| P16 | 1.50% | 5.67% | Not measured | No solve |
| P11 | 2.00% | 16.13% | Not measured | No solve |
| P42 | 1.49% | 4.42% | Not measured | No solve |
| P26 | No calibrated render | No calibrated render | Not measured | 360.85 px |

For P12 only one of three rendered junctions was resolved (6.66 px on the reference pose); P16, P11 and P42 have no registered listing holdouts. The other 33 listing images have no verified pose and were not rendered for comparison (P29, P40, P13, P28, P17, P23, P10, P38, P21, P20, P05, P27, P35, P30, P34, P14, P15, P25, P07, P33, P31, P18, P19, P09, P22, P36, P24, P39, P08, P06, P37, P32, P41). No independently marked photo segmentation was available for this run; no IoU is inferred from a model mask. Each photo has its own status in `build/lineup-strict.oNItsx/manifest.json`. No geometry was changed to force a match.

## Original exterior registration audit

Run `QA_CHROMIUM='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' uv run --script app/qa/projection_check.py` from the repository root. It opens the actual default editor and writes `build/proj/report.json` plus photo overlays. Cyan is measured-plan projection, gold is the installed glazing projection, and white crosses are candidate photographed jambs. Exit 1 means evidence is incomplete or fails. Offsets are along the wall, not pixel distances.

Controls in `liveoak-controls.json` are native-pixel edge picks paired to the scene-feet plan/elevation frame. Some trim or vertical datums are provisional; look at the recorded residuals rather than assuming a label is correct. Keep the target opening and separate validation controls out of the fit. Control reports separate accepted fitting points, rejected points, and held-out points. Lightroom XMP marks P01/P02/P04 as perspective-corrected and cropped; an EXIF focal length alone is not their export lens. The projective model fits effective image intrinsics; it does not undo arbitrary nonlinear retouching. Rescaled MLS copies are not independent views. SIFT + image homography gave 577/536/569/534 supporting matches for P01/P12, P02/P16, P03/P11, and P04/P42 respectively, all at 0.625 scale.

## Measured-landmark run (R55)

`liveoak-controls.json` pixel values are search seeds, not observations. `liveoak-landmarks.json` records the expected directions of the two physical edges and which landmarks are ground controls. The projection CLI measures each junction with OpenCV LSD at native resolution, logs both line segments and missed picks, and saves `build/proj/P*-landmarks.jpg`. A missing designated holdout blocks validation. A good edge intersection does not prove the source plan point names the same physical surface.

| Capture | Measured / attempted | Fit RMS | Worst withheld error (old → measured) |
|---|---:|---:|---:|
| P01 | 14/15 | 1.61 px | 23.08 → 20.50 px |
| P03 | 11/12 | 4.85 px | 214.72 px → unmeasurable (no supported junction for the designated holdout) |
| P04 | 14/16 | 7.20 px | 44.42 → 52.11 px |

None passed the unchanged 5 px holdout limit. `build/proj/registration.json` records the separate ground-only attempt: P01/P03/P04 yielded 0/5/7 usable ground fitting controls respectively, below the 8/6/8 minima even before ground holdouts. No usable photo-derived X/Z translation or spread exists. P12/P11/P42 and P16 are derivative copies and do not count as independent views. The permit's enclosed east edge is aligned within the 3-inch tolerance; it is not a two-axis registration. The current FPG overlap shift (−43 in X, +2 in Z) remains unchanged. Next acquisition target within the existing photos: independently matched ground-floor corners/jambs on both faces of the building, with independent elevation heights and separate holdouts; do not fit on the upper floor to make up the count.

The full 42-photo visual crosscheck independently returned 47 UNVERIFIED, 19 FAIL, 4 PLAN_ONLY (previously 49/17/4 on identical inputs). Both changes were UNVERIFIED → FAIL; none became PASS. This visual pass used the existing approximate render cameras, not these rejected metric candidates.

## EXIF-fixed rerun (R56): registration not established

At 1600 × 1067, the 36 mm sensor gives P03 (33 mm) `fx=fy=1466.67 px`, `cx=800`, `cy=533.5`, assuming square pixels, centered full-width export and negligible distortion. P11 has nominal `916.67 px` at 1000 px wide but is the same capture. P01 (45 mm, nominal 2000 px), P02 and P04 (33 mm, nominal 1466.67 px) have Lightroom crop/Upright flags, so nominal EXIF values are not their effective JPEG matrices. The code records the source hash and XMP flags. Edited views must still pass the same independent holdouts with an effective projective camera.

| Photo | Old → new worst held-out residual | Ground fit / ground holdout controls |
|---|---|---|
| P01 | 20.50 → 20.50 px (effective projective) | 0 / 0 |
| P03 | Unmeasurable → unmeasurable (fixed K cannot reach 5 px consensus on the measured mixed-story controls; upper holdout still missing) | 5 / 0 |
| P04 | 52.11 → 52.11 px (effective projective) | 7 / 0 |

No frozen ground camera passed; photo-derived ΔX/ΔZ are both unknown. On permit pp. 12–13 the two finished-floor datums are 563′-4½″ and 575′-2½″: 142 in apart, matching the default editor. The p12 enclosed east right edge, matched to p10/p11 (FPG 18/664), expects zero relative X offset and measures −1 in in the editor. Its nominal +1 in correction is within tolerance and is not independent evidence of Z. The other elevation outline picks mix planes (see `app/qa/elevation-notes.md`), so the permit does not yet supply a defensible two-axis translation. Keep the wall-overlap shift (X −43 in, Z +2 in) provisional and unchanged.

Fresh visual report: 42/42 comparisons; 15 FAIL / 51 UNVERIFIED / 4 PLAN_ONLY / 0 PASS. This is not an improvement in geometric validation. Unmodified publish and independent release checks blocked. The separate generated-house validator was unchanged at 19 PASS / 8 FAIL / 7 SKIP (owner subset 11 / 6 / 6); a scratch pipeline run using the installed Chrome for its renderer took 9.066 s with warmed caches and returned `validation_failed`.

## Historical baseline (before native edge measurement)

- Raw DXF mark 446 and the cold editor agree: window jambs at **0.00 and 3.25 ft**, measured from the courtyard corner toward Bouldin. Marks 473/467 are the 12-ft slider, starting at 3.75 ft. No measured reversal or five-foot scene shift was found. Do not move these cuts to agree with an unvalidated image fit.
- P01: **1.17 px RMS** on 9 controls, but **23.08 px** maximum held-out error and two rejected trim/shoulder correspondences about 50 px off. The two candidate lower-window edges back-project to **1.44 and 4.64 ft**, approximately **1.4 ft farther toward Bouldin** than the installed sash. This is diagnostic only, not a surveyed correction. A crop review also identified the leftmost glazing bay as a separate window, but the cut and visible frame are not necessarily the same edge.
- P03: **7.74 px RMS**, held-out point **214.72 px** off. P04: **7.50 px RMS**, held-out point **44.42 px** off. Both are diagnostic, not placeable camera evidence. P02 and unique MLS end/courtyard views P29/P37/P41 still lack registered controls.
- `check.py --release` includes the metric audit; the separate all-photo gate also blocks. Existing visual inventory still describes the end assembly as one door and requests the previously rejected photo-only street slit. Treat those as conflicts to resolve with independently registered photos, not directions to edit the surveyed cuts.
