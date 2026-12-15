# Raster wall evidence (shadow evaluation)

The wall-band reader extracts filled bands and overlapping opposing faces without requiring a closed room. It retains light ink, measures in the page frame, and heals only tiny breaks along a stroke. Candidate bands do not establish a wall inventory, openings, a closed floor, or cross-story registration. The real-scan scale gate is unchanged: a printed ratio and marked dimensions in both axes must agree within 1%.

## Controlled comparison

Use the private corpus manifest from the scale audit with the vector parser pinned to `b8c9c8a`. Render the four full floor sheets at 200 DPI; only grayscale pixels and the controlled render scale enter detection. The comparison uses the unshifted vector parse and the known page-to-image transform, without fitting against the walls. The reference is its pair/fill output, not an independent human trace. Opening carriers and derived returns are excluded. Banister uses the vector parser's nominal ¼-inch scale assumption. Both directions use nearest same-axis centerline distance, sampled every inch along the full runs. Full-set RMS includes misses and false positives; in-tolerance-only RMS does not.

| Sheet | Reference length within 2 in, old → new | Candidate length within 2 in, new | Full-set RMS, reference → candidate / reverse |
|---|---:|---:|---:|
| Hank p3 | 27.7% → 55.7% | 72.3% | 24.4 / 159.9 in |
| Hank p4 | 40.1% → 53.1% | 68.0% | 27.8 / 134.0 in |
| Banister p5 | 25.7% → 97.7% | 71.9% | 2.09 / 59.5 in |
| Banister p6 | 29.6% → 96.8% | 86.0% | 1.72 / 54.2 in |

**0/4 passed** the combined 90% wall-length recall and 2-inch bidirectional RMS gate. The old baseline is the former paired detector given the same known image scale, not the previous OCR replay that stopped at scale. Page schedules and other drafting marks still yield stray bands. On Hank, several long reference runs have no wall-width opposing ink through their midsections, or appear interrupted by other strokes. Do not bridge these gaps or decide which vector pairs are true by optimizing the score. Trace reference wall faces separately from symbols, then test image-derived wall assembly and opening recognition against those traces.

## Real scans

The four previously passing sheets were rerun privately as a diagnostic, not a promotion. All four again passed scale: 12916 Staywell p8 yielded 151 bands, 13008 Staywell p8 yielded 151, 13028 Osimiri p8 yielded 135, and 13301 Riversdale p8 yielded 177. Staywell artwork is repeated. All bands are unverified candidates, not counts of true walls. No metric floor or `house.json` was emitted; no house-level geometry checks moved out of UNKNOWN. Door and window reconstruction remains unverified.

## Reproduce

With Tesseract available on PATH, use `uv run --no-project --with opencv-python-headless --with pymupdf --with shapely python3 -B` followed by:

- `-m unittest discover -s pipeline/learn`
- `pipeline/learn/raster_benchmark.py <private-evidence>/corpus.json <new-benchmark-dir> --require-pass`
- `pipeline/learn/replay_scale_passes.py <private-evidence> <new-replay-dir>`

The private run directory `20261214-200914-ba20e1` contains `raster-wall-baseline/`, `raster-wall-benchmark/`, and `raster-wall-replay/`. These contain source-linked JSON and overlays; do not publish permit imagery.
