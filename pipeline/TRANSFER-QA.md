# Historical mistake transfer QA

Run from the repo root with Node 24, Three 0.169.0 in `build/node_modules/three`, the cached Hank and Banister vector permit sets in `pipeline/inputs/`, and the Live Oak source DXF in `source/`:

```sh
out=$(mktemp -d build/transfer.XXXXXX)
PYTHONDONTWRITEBYTECODE=1 uv run --with shapely --with pymupdf --with ezdxf --with matplotlib \
  python3 pipeline/transfer_regression.py "$out"
```

The command reparses each source, builds production `pipeline/build.js` geometry, injects each defect separately, and writes `report.json` with the baseline diagnostic count and the new, named diagnostic. `MISSED` or `UNEXERCISED` returns nonzero. A pre-existing error never counts as a catch. Run this as a QA test, not as proof that a clean model matches its real house.

| Injected defect | Hank | Banister | Live Oak | Detector |
|---|---|---|---|---|
| Room dropped | Caught | Caught | Caught | `transfer_scene_checks.mjs` / rooms |
| Cabinet line promoted to wall | Caught | Caught | Caught | same / walls |
| Window on wrong wall | Caught | Caught | Caught | same / openings |
| Window at wrong station | Caught | Caught | Caught | same / openings |
| Window wrong width | Caught | Caught | Caught | same / openings |
| Window wrong head height | Caught | Caught | Caught | same / openings |
| Floating foundation | Caught | Caught | Caught | same / grade |
| Invented fence with misleading citation | Caught | Caught | Caught | same / site |
| Upper story shifted | Caught | Caught | Caught | same / registration |
| Roof coverage removed | Caught | Caught | Caught | same / roof |
| Coplanar overlapping meshes | Caught | Caught | Caught | `app/qa/overlap_check.js` |
| Unsupported desk through exterior wall | Caught | Caught | Caught | `fixture_clearance.py` |

Scope: this covers the requested reconstruction mutations, not all 48 rows in `MISTAKES-ANALYSIS.md`. Frozen parsed geometry is the fixture oracle for rooms, aperture measurements and story stations; it cannot catch an intake omission or wrong plan interpretation shared by the control. Roof coverage uses outline-derived samples, not a permit roof reconstruction. Grade and site use synthetic source controls; those tests do not verify the real properties' grade or fencing. The suite runs the generic validators on the generated output/transferred fixture data; it is not installed in a publication or address-intake path.

Live Oak's separate default-editor Chromium walk reached 27/27, and its fresh DXF build with cached site/photo reads returned 16 pass / 1 fail / 6 skip on the 23 historical acceptance rows (24/3/7 overall).
