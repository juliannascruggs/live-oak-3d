# Address → terrain → permit site → floors (S2–S4)

## Existing entry points

The address-stage CLI reuses `city_plans.py` / `city_portal.py`, `parse_plan_pdf.py`, and the rigid fit in `generated_exterior.py`. It does not modify the measured Live Oak editor. The importable entry points are `run_topo`, `run_site_plan`, and `run_placement` in `scene_pipeline.py`; `root` allows a caller to isolate job artifacts.

```sh
uv run pipeline/scene_pipeline.py '4513 Hank Ave'
uv run pipeline/scene_pipeline.py '4513 Hank Ave' --stage placement
```

The default command looks up the current AB+C folder. `--cached-city` explicitly reuses the City cache under `pipeline/inputs` and does not check freshness. With incomplete upstream evidence the CLI exits 2; inspect per-stage status, not file existence. See `CITY-PLANS.md` for Chromium setup and OCR.

## Artifacts

- `build/scenes/<address>/topo.json`: City OmniParcel, East/North in EPSG:2277, US survey feet, NAVD88 elevations. `origin_xy` is the City address point. Vertex Z is offset from `terrain.origin_elevation_ft`. The cropped floating-point raster samples the parcel bounding box with at least 30 feet of margin. Its grid, triangle indices, source URLs, source acquisition dates and actual cell size accompany the mesh. One verified 1 m bare-earth 3DEP tile must cover the whole crop. No fallback to flat, coarse, incomplete or surface elevation. The City/TxGIO search did not identify a suitable current City DEM ImageServer; this adapter uses federal 3DEP. Tile seam mosaicking is not yet supported.
- `site-plan.json`: approved folder, attachment hash and page; a dimension-calibrated rigid transform with a held-out corner, county perimeter agreement and an independent labeled street check where available. `sheet_to_local` records the images of PDF points `(0,0),(1,0),(0,1)` in local feet. `partial` means the page is placed but no complete building footprint was isolated. `ready` means *at least one* source-bound footprint, not a complete permit feature inventory. Driveways, setbacks, and trees are not yet extracted as geometry. Newer unreadable approved revisions block rather than silently promoting an older sheet. Availability and recency apply to the selected public AB+C folder, not records the City does not expose or more complex sets.
- `placement.json`: rejects a stale terrain/permit pairing, assumed plan scale, ambiguous rotation, incompatible plan silhouette, missing upper-floor controls or a missing vertical benchmark tie. Stair registration is reused when the parser cites paired sheets. Absolute placement requires that the permit benchmark explicitly shares the DEM datum and units. Floor-to-grade samples (roughly 1 ft apart) do not prove foundation bottom contact or justify changing bare-earth samples. No published editor output is implied by these files.

## Real-address checks

| Address | Live bare-earth LiDAR (2017 acquisition, 1 m native) | Permit site | Floor / datum / grade |
|---|---|---|---|
| 4513 Hank Ave | 8,995.43 sq ft GIS lot, 68×58 grid; 5.1 s | Fresh `2024-138803 PR`, Record Set p2. Main residence located; 1.993 ft max parcel residual, 8,950.75 sq ft from drawing, 52.7 s including City intake. | Printed elevation rows pp5–7: 11.688 ft floor separation. The parser shell is 2,581 sq ft vs. 2,022 sq ft site silhouette, so no floor-to-site transform. 245 perimeter samples imply 0.713–1.661 ft below design FFE **if** permit and LiDAR use the same datum, which is not established. Not verified foundation contact. Placement check 0.08 s. |
| 4700 Banister Ln | 9,242.95 sq ft GIS lot, 60×59 grid; 4.2 s | Fresh `2024-110348 PR`, Record Set p3. Curved permit lot aligned at 0.713 ft max residual, 9,285.99 sq ft from drawing, 30.9 s including City. No complete footprint recovered from the multiple fills. | Assumed architectural scale; no released floor registration, level alignment, or grade contact. |
| 900 W Live Oak St | 5,814.28 sq ft GIS lot, 50×58 grid; 15.5 s | Live lookup found no public Plan Review match (2.6 s). The cached local scan is not proof of City freshness. | No independently registered result to compare to the historical −43 in shift / 142 in rise; neither copied into the automatic pipeline. |
| 803 Herndon Ln | 7,222.91 sq ft GIS lot, 54×54 grid; 7.1 s | Cached plan has insufficient dimensioned vector lines for this method. | Blocked rather than guessing. |

These are development results and not survey or as-built claims. All three stages have **not** passed together on a real house. The live Design Studio has not been published from these results.
