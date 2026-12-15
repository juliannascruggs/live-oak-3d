# Address → terrain → permit site → floors (S2–S4)

## Existing entry points

The address-stage CLI reuses `city_plans.py` / `city_portal.py`, `parse_plan_pdf.py`, and the rigid fit in `generated_exterior.py`. It does not modify the measured Live Oak editor. The importable entry points are `run_topo`, `run_site_plan`, and `run_placement` in `scene_pipeline.py`; `root` allows a caller to isolate job artifacts.

```sh
uv run pipeline/scene_pipeline.py '4513 Hank Ave'
uv run pipeline/scene_pipeline.py '4513 Hank Ave' --stage placement
```

The default command looks up the current AB+C folder. `--cached-city` explicitly reuses the City cache under `pipeline/inputs` and does not check freshness. With incomplete upstream evidence the CLI exits 2; inspect per-stage status, not file existence. See `CITY-PLANS.md` for Chromium setup and OCR.

## Artifacts

- `build/scenes/<address>/topo.json`: City OmniParcel, East/North in EPSG:2277, US survey feet, NAVD88 elevations. `origin_xy` is the City address point. Vertex Z is offset from `terrain.origin_elevation_ft`. The cropped floating-point raster extends 32 feet past the parcel bounding box; the rendered mesh starts at the pixel centers. Its grid, triangle indices, source URLs, source acquisition dates and actual cell size accompany the mesh. One verified 1 m bare-earth 3DEP tile must cover the whole crop. Native-scale sampling is used where the mesh budget allows. Oversized bounds use a coarser grid of the same tile, still covering the parcel; actual cell size and margin are recorded. No fallback to flat, incomplete or surface elevation. The City/TxGIO search did not identify a suitable current City DEM ImageServer; this adapter uses federal 3DEP. Tile seam mosaicking is not yet supported.
- `site-plan.json`: approved folder, attachment hash and page; a dimension-calibrated rigid transform with a held-out corner, county perimeter agreement and an independent labeled street check where available. `sheet_to_local` records the images of PDF points `(0,0),(1,0),(0,1)` in local feet. `partial` means the page is placed but no complete building footprint was isolated. `ready` means *at least one* source-bound footprint, not a complete permit feature inventory. When the lot registers but no labeled footprint is isolated, the slab fallback checks the printed slab area and binds actual lot-line-to-slab offsets on both axes, with a third face held out. Minimum building lines do not locate the slab. This is horizontal placement only, not a zoning or grade check. Newer unreadable approved revisions block rather than silently promoting an older sheet. Availability and recency apply to the selected public AB+C folder, not records the City does not expose or more complex sets.
- `placement.json`: rejects stale input, unsupported scale, ambiguous rotation and missing upper-floor controls. A fallback fits wall faces to the site footprint and checks separate withheld perimeter runs when the inferred floor shell disagrees. It never promotes a wall-fit or an unverified vertical datum to `ready`. The wall-fit preview uses the site footprint for the ground outline. Use an explicitly compatible benchmark for absolute FFE; otherwise estimate from the permit’s stated average or minimum clearance over unchanged LiDAR. Block when neither is available. The foundation is a terrain-contact preview envelope, not a footing or as-built claim.
- The local `scene_service.py` uses the same stages. A blocked alignment keeps the permit-only preview separate from terrain. Rebuild a saved example from its prior live intake: `uv run pipeline/scene_snapshot.py build/scenes/<id> app/data/scenes/<id>`. The original files and comparison audit remain in the intake directory. For browser QA: `uv run --with playwright==1.66.0 --with pillow python app/qa/lot_editor.py` (local service on 8877).

## Real-address checks

| Address | Live bare-earth LiDAR (2017 acquisition, 1 m native) | Permit site | Floor / datum / grade |
|---|---|---|---|
| 4513 Hank Ave | 8,995.43 sq ft GIS lot, 68×58 grid; 5.1 s | Fresh `2024-138803 PR`, Record Set p2. Main residence located; 1.993 ft max parcel residual, 8,950.75 sq ft from drawing, 52.7 s including City intake. | Printed elevation rows pp5–7: 11.688 ft floor separation. The parser shell is 2,581 sq ft vs. 2,022 sq ft site silhouette, so no floor-to-site transform. 245 perimeter samples imply 0.713–1.661 ft below design FFE **if** permit and LiDAR use the same datum, which is not established. Not verified foundation contact. Placement check 0.08 s. |
| 4700 Banister Ln | 9,242.95 sq ft GIS lot, 60×59 grid; 4.2 s | Fresh `2024-110348 PR`, Record Set p3. Curved permit lot aligned at 0.713 ft max residual, 9,285.99 sq ft from drawing, 30.9 s including City. No complete footprint recovered from the multiple fills. | Assumed architectural scale; no released floor registration, level alignment, or grade contact. |
| 900 W Live Oak St | 5,814.28 sq ft GIS lot, 50×58 grid; 15.5 s | Live lookup found no public Plan Review match (2.6 s). The cached local scan is not proof of City freshness. | No independently registered result to compare to the historical −43 in shift / 142 in rise; neither copied into the automatic pipeline. |
| 803 Herndon Ln | 7,222.91 sq ft GIS lot, 54×54 grid; 7.1 s | Cached plan has insufficient dimensioned vector lines for this method. | Blocked rather than guessing. |

### Placement rerun

| Address | Permit footprint / floor fit | Level, grade and result | Time |
|---|---|---|---|
| Hank | p2 gray hatch 2,022.40 ft²; p2/p3 table 1,535 conditioned + 488 garage = 2,023 ft², with 427 ft² of separately drawn/scheduled porches. The inferred 2,580.99 ft² shell is not homologous. Rigid fit using floor walls: 80 withheld stations across 7 runs; 1.02 in p90, 1.52 in max. | 11.688 ft story rise; 245 samples imply 0.713–1.661 ft clearance if datum matches. Editor preview, not verified grade. | 5.1 s original DEM, 52.7 s original site/City; snapshot rerun 2.438 s site, 1.322 s floors. |
| Banister | p3 seven contiguous fill pieces, 2,091.80 ft² including attached perimeter areas; 12.3% above 1,632+230 ft² schedule. GIS 9,242.95 vs permit 9,285.99 ft², 0.713 ft parcel fit. p5/p6 scale checked in both axes (≤0.14 in); 73 withheld stations across 5 runs: 1.36 in p90, 24.78 in max. | 11.5 ft story rise; 222 samples imply 0.826–2.951 ft clearance if datum matches. Editor preview only; localized wall discrepancy remains. | 4.2 s original DEM, 30.9 s original site/City; snapshot rerun 1.194 s site, 0.602 s floors. |
| 2502 Park View Dr | Cold intake `2024-113806 PR`. 13,331.39 ft² GIS parcel; no unique dimensioned vector boundary match with held-out corner, so no footprint/floor/grade acceptance. | Unplaced permit preview only. | 6.607 s DEM, 47.735 s City/site, .003 s placement rejection, 54.49 s wall clock. |

### Ground contact and cold-run follow-up

- Hank: the permit puts FFE 1 ft above average adjacent grade. Applied to unchanged LiDAR, the estimated first floor is 688.82 ft NAVD88. Browser rays along 251 foundation stations and intermediate checks found 0.11 in maximum gap and 0.13 in maximum burial.
- Banister: the permit calls for 6 in minimum clearance around the slab. Applied to LiDAR, the estimated first floor is 667.18 ft NAVD88. Across 231 stations, maximum gap/burial were 0.24/0.14 in. The single-color footprint still has an unresolved 12.3% area excess over the conditioned-plus-garage schedule. Both browser tests detected an intentionally lifted foundation.
- Park View: SP1/SP2 draw the boundary as separate dash strokes; the reader now recovers these dimensioned courses. Even with all four corners used for fitting, the measured SP1 corners had a 3.62 ft maximum residual against the simplified City ring. Travis County GIS returned essentially the same ring. The held-out gate remains unchanged, and neither site sheet supplied a verified full building fill. Placement stays blocked until the corner positions and footprint can be independently verified.
- PDF indexing now overlaps up to three page OCR jobs. Same Banister PDF and machine: 18.58 s serial → 16.08 s, with identical manifests. This does not accelerate a City outage or timeout.

| Fresh address | Terrain | Permit/site | Placement | Wall clock |
|---|---:|---|---|---:|
| 1805 Barbara St | 23.19 s, ready | 49.67 s, City Open Data timeout | blocked | 141.15 s |
| 7707 Watson St | 20.93 s, ready | 207.91 s, AB+C search timed out | blocked | 259.24 s |
| 908 Redd St | 10.11 s, ready | 174.89 s, AB+C page timed out | blocked | 192.40 s |

The foundation envelope is a development preview, not structural geometry or a surveyed as-built elevation. The live Design Studio was not published.

### Three fresh address cases

Each address started in a new output directory without a local plan. Times are wall seconds; site registration is the site-stage time less City intake (which includes report overhead). A placement preflight rejection is not a floor build.

| Address | LiDAR + parcel | City metadata / attachment / page index / provisional floor parse | Site registration | Placement | Total |
|---|---:|---:|---:|---:|---:|
| 1504 Princeton Ave | 4.84 | 0.76 / 20.31 / 7.60 / 2.31 | 1.75, blocked | 0.002, preflight | 37.76 |
| 1703 Pasadena Dr | 4.15 | 0.59 / 35.60 / 5.29 / 1.97 | 1.79, ambiguous | 0.002, preflight | 49.41 |
| 4208 Bellvue Ave | 7.07 | 0.69 / 23.87 / 15.90 / 2.40 | 3.36, blocked | 0.002, preflight | 53.32 |

All three acquired official Record Sets; all three stopped at site registration. The provisional parser emitted one floor per case, with zero openings; these outputs are not usable models. The registration fix solves a shared rotation between survey bearings and GIS when an independently labeled right of way corroborates the solution. It also separates proposed site plans from existing/demolition and construction views. The unchanged fit gate rejects ambiguity and residuals above 3 ft.

Cold rerun: Princeton (35.76 s) stopped at a public portal timeout; replay of its original PDF still cannot reconcile all corners of the curved parcel. Pasadena (30.49 s) still had competing registrations. Bellvue (68.05 s) reached `partial` on proposed site sheet p4, with a 0.4724 ft maximum registration residual. Registration itself took approximately 10.76 s; placement took 0.118 s and stopped without a verified building footprint. There were no editor bundles, shell checks, browser walks, or photo stages to score. No publish. Same-evidence controls reproduced Hank (1.9937 ft), Banister (0.713 ft), and the Park View rejection.

### Independent map controls and editable preview

- **Pasadena:** The whole-page vector parse reads the wrong dominant cluster on A2.0 (two plans plus schedule). The source-hash-locked `scene_reviewed_pasadena.py` scopes ink and text to one viewport per story and uses reviewed wall perimeters. It fits A1.0's design lot with three corners, withholds the fourth, and checks the full GIS boundary (2.37 ft). Two orientations passed the geometric fit. The accepted front puts the exact street label 5.57 ft from the mapped centerline and the curb crossing inside City paving feature 1079033; the alternative misses those by 167.32 ft and 108.53 ft. The 2023 paving is evidence of the frontage, not of the new house. The current unattended path still stops at its competing orientations; the reviewed path makes a private editable preview.
- **Bellvue:** Aerial-derived City Building Footprints 2023 feature 1176280 outlines the historical main house (2,340 ft²); feature 1308902 outlines the separate 388 ft² structure. The independent 2017 USGS Central B1 point cloud returned 968 class-6 points over six feet above local ground inside the main outline (p95 height 17.81 ft), versus 149 inside the small structure. These predate the record set for a new second unit and garage removal. They corroborate the historical structures, not the approved new footprint. Do not substitute them for the new unit or use the bare-earth DEM as roof evidence.
- **Princeton:** A normal public-browser retry retrieved Record Set `2025-002757 PR` (same SHA-256 as in the previous successful intake). One bounded retry is now allowed for search timeouts only (not an access challenge or partial download). The survey's curved frontage is an eight-segment run embedded in a path with straight sides. Recover the curve by separating the sharp corners, then keep the independent whole-boundary check. The best diagnostic survey-inset alignment against the GIS ring was 5.35 ft on the full boundary, with a 5.56 ft corner miss; it remains blocked at 3 ft, not replaced by a straight chord.
- **Editor evidence:** Pasadena's two-floor reviewed preview has 184 parsed wall segments and 48 opening candidates; these counts are not a plan-accuracy score. Chromium opened the model on real LiDAR terrain, saved and reloaded a design edit, and exported a clean GLB. Ground-level walk reached all 7 reconstructed ground rooms; whole-house walk reached 7/18 and shell closure failed (6,071 interior-first rays). Roof, stairs, attic, carport and porches are omitted; window details and reconstructed grade are not certified. Keep local only. Hank and Banister retain 1.9937 ft and 0.713 ft respectively; Park View still rejects. The comparison is not a release-gate pass.

Fresh intake (`build/cold-address-final`), seconds:

| Address | Terrain | City + site | Placement preflight | Total | Reviewed editor |
|---|---:|---:|---:|---:|---|
| Bellvue | 9.143 | 56.787 | 0.096 | 66.034 | No new-unit footprint |
| Pasadena | 3.512 | 66.158 | 0.003 | 69.678 | Two floors, edit persisted, GLB exported; 7/18 walk |
| Princeton | 7.868 | 39.130 | 0.002 | 47.017 | No accepted parcel fit |

Pasadena's reviewed preview is a separate, explicitly invoked step, not included in the cold automation time. It reproduced identical house and terrain JSON from the fresh intake.

### Unattended design-viewport follow-up

The shared address stage now reads a separately captioned and scaled design viewport instead of projecting design ink through the survey inset. It joins property strokes, fits three corners with a fourth withheld, checks the complete boundary, then compares the drawn street label and driveway crossing with independent City geometry. Missing/ambiguous controls block; the mapped driveway is not imported as proposed paving.

| Address | Run | Stage reached | Ground / upper walk | Shell closure |
|---|---|---|---|---|
| Pasadena | 39.70 s cold (4.19 s LiDAR, 35.29 s City + site, 0.22 s placement; diagnostic replay 0.90 s) | Parcel oriented, 2.336 ft max; both floor viewports parsed; no verified footprint | Not run on unattended output | Not run on unattended output |
| Princeton | Same Record Set and GIS replay | Blocked at 3 ft; curved frontage recovered but does not register | Not run | Not run |
| Hank / Banister / Park View | Same-evidence controls | 1.9937 ft / 0.713 ft / remains rejected | Not rerun | Not rerun |
| Bellvue | Same-evidence control | 0.4724 ft; no verified proposed footprint | Not run | Not run |

- **Pasadena:** both parcel orientations fit within 3 ft. The accepted street label is 5.44 ft from the mapped centerline and the captured crossing is inside feature 1079033. The opposite orientation is 167.48 ft from the street and 108.55 ft from the crossing. A separate reader isolates both p3 plans (185 walls and 55 opening candidates in total) and reads an 11 ft 6 in story rise from the repeated p6/p7 chain. It does not verify horizontal story registration. Placement logged one tread-bank candidate per level but no compiled story stair. Raw vectors show a solid bank and a dashed return on each plan; the nine full-width-line detector cannot consume the dashed bank. Roof p4 is now recognized by slash pitch captions; no closed filled facets with attached arrows pass the automatic compiler. The 2,969 sq ft closed site stroke group is not the 2,036 sq ft scheduled house footprint; accepting it as the wall perimeter would mix categories. No automatic shell, foundation or editor export was generated. The separately re-rendered reviewed preview still shows rough edges at grade and an unfinished entry; it is not the unattended result.
- **Princeton:** on p2 the survey annotates a 65.90 ft arc at radius 456.77 ft. The eight drawn chords sum to 65.925 ft at the survey scale; the end-to-end chord is 65.867 ft, a difference of only 0.058 ft. The county frontage between matched corners has three simplified vertices and a length of 75.34 ft. Both frontages bow outward relative to their chords; the GIS bow is about 1.51 ft versus 1.20 ft on the survey. The adjacent straight courses also disagree in length (approximately 134.86 vs 129.64 ft and 128.46 vs 125.06 ft). The 5.35 ft whole-boundary residual is not explained by flattening the permit arc: the worst corner is at the frontage-to-side junction (5.56 ft), with discrepancies continuing along the adjoining straight runs. GIS area is 8,986.96 sq ft vs 8,648 sq ft written in the permit. Keep the 3 ft gate and do not edit either source; the recorded plat/survey and parcel GIS should be reconciled before placement.

### Dashed-return and line-only roof replay

The address run recovered Pasadena's paired solid/projected nosings on A2.0 and compiled an 18-riser return (two flights and landing), using the 11 ft 6 in assembly on pp6–7. Removing the upper projected ink leaves the stair unbuilt. The p2 dashed site ring measures 2,380.31 ft², corroborating the 2,036 ft² first-level row plus the 344 ft² carport exemption. This is a mixed envelope, not a verified conditioned-wall perimeter. The roof reader matches 31 pitch arrows on p4 and finds 24 bounded line-only candidates; tier/height/coverage verification and roof installation are still unresolved. Bellvue's p4 parcel fits but the proposed 541 ft² ADU footprint is not isolated; the older imagery does not verify it. Neither address produced an unattended editor bundle or passed a browser walk or shell test in that run.

### Cold mixed-outline and proposed-unit run

`uv run pipeline/scene_pipeline.py '<address>' --output-root build/address-tier-final` retrieves current permit evidence and writes stage JSON; a placed preview or verified placement also writes an `editor/` bundle. The preview does not change the strict exit code.

| Address | Cold stage sum | Stage reached | Browser walk (ground/upper) | Exterior shell |
|---|---:|---|---|---|
| Pasadena | 49.52 s | Placed editable LiDAR preview; subsequent placement replay and Chromium GLB export passed | 3/9, 0/10 | 3,667 leaks / 466,783 rays |
| Bellvue | 68.63 s | Proposed ADU site footprint isolated; interior placement blocked | Not run | Not run |

- **Pasadena:** p9 slab perimeter minus two drawn porch cuts gives 2,380.14 ft². It registers to p3 with 8 fit stations and 3 held-out stations across both axes. Against p2 the combined boundary has 99.9833% IoU, 0.0044 ft maximum and 0.0029 ft p95 residual (drawing-to-drawing, not surveyed position). The parcel fit remains 2.3357 ft. The drawn carport joint gives 332.23 ft², not the scheduled 344 ft² exemption; do not claim that their separate perimeters passed. Grade is estimated from permit clearance on the unchanged LiDAR. The rendered preview is recognizable but has rough lower edges and a flat placeholder roof.
- **Bellvue:** the explicitly proposed p4 line loop matches p11's ground drawing at 253.63 vs. 253.70 ft² and 0.0054 ft maximum boundary difference. The 541 ft² label is total area, not the ground footprint. The retained residence and garage marked for removal are not substitutes, and historic imagery is not proof of completion.
- **Roof:** a noded edge graph yields 27 arrow-bearing candidate cells; 7 upper-tier faces have a matching scaled elevation projection. The other cells, tier breaks, roof-to-floor registration and enclosing coverage do not pass. The seven planes are saved in roof sheet coordinates in the placement audit only, not installed. The roof remains a flagged preview cap; no publication.
- Hank and Banister same-evidence parcel fits remain 1.9937 ft and 0.713 ft; Park View still rejects. This run did not rerun the seven-house walk matrix.

### Pasadena shared-parser cold replay

The City adapter and the vector-house suite already invoke the same `parse_plan_pdf.py`. The City adapter passes indexed architectural floor and datum pages; the parser splits the side-by-side viewports, then uses its normal room, door and stair passes. The slash-column door table lives outside the viewports and is now read before cropping. Its 26 unique schedule rows are evidence, not 26 verified openings. The 12 ft slider callout matched native jambs. The unused address-specific model builder was removed.

- Fresh unattended stage sum: **40.911 s** (10.700 s terrain, 29.465 s City + site, 0.746 s placement). Chromium reached **8/8 counted ground-floor faces and 10/10 upper faces**, versus **3/9 and 0/10** on the same-input pre-change replay. The inventory changed, so the denominators are not paired. First forward key: 5.87 ft. The path rises 11 ft 6 in through all 18 riser increments without a floor switch. A separate upward mesh-ray sample on the current preview route found 9.36 ft minimum overhead clearance (192 points, including the provisional cap; not final-roof clearance).
- **Not a strict whole-house pass:** the front porch label's mapped face is clipped by the conditioned slab boundary; several abbreviated room labels are not yet in the vector reader's inventory. Pantry and mud labels share the open ground face and are not separately verified rooms. The current exterior check also fails: 5,227 interior-first hits in 611,957 sampled rays (different sample inventory from the previous run).
- **Lower roof unfinished:** matching profile stations instead of the full elevation extremes gives each accepted east/west projection three fit stations and one withheld station. Among 27 bounded cells, seven upper and three lower provisional planes match elevation profile endpoints. Other cells, roof-to-floor registration and tier seams remain unresolved; none of these planes is installed. The freshly rendered LiDAR preview still shows the flat placeholder and rough wall/foundation edges. No release.

### Unattended double-entry and porch replay

A new address-only Pasadena run produced a placed preview in **36.23 s** stage sum (3.08 terrain / 32.24 City and site / 0.91 placement). The shared parser joined compact room titles and identified the six-foot double entry from the printed schedule, both jambs, and both swing arcs. The 12 ft slider remains independently jamb-backed. The registered slab cuts now provide separate outdoor floor surfaces, not part of the conditioned outline. Chromium reached **10/10 ground targets including the front porch and 10/10 upstairs**, with a continuous 11 ft 6 in climb and no misses among 25 retained label anchors. This is a **browser route pass on a preview**, not full house acceptance: the entry is a clear aperture, not rendered double leaves; the porch finish datum is provisional; pantry/mud and one closet share an open face; and the six unresolved hosts are window candidates, not six doors. The roof remains a flat cap (10 of 27 candidate planes have elevation matches, three lower; no registered enclosing roof assembly). The shell check failed with 6,978 interior-first hits in 625,948 rays. No publish.

Two other cold attempts fetched Austin permit files but produced no walkable bundle: 3309 Goodwin Ave (`2025-013274 PR`, 48.62 s stage sum) stopped at site registration without a verified vector survey/site sheet; 3001 Breeze Ter (`2025-013484 PR`, 69.46 s) stopped at permit sheet verification.

### Cached permit replay: Pasadena, Breeze and Goodwin

- **Pasadena:** Of 27 roof-plan cells, 10 have a whole sloped edge matched in the registered east/west elevations; 16 have no homologous sloped edge in those views, and one cell contains two opposed pitch arrows. The north/south views did not pass the independent profile registration. Missing profile evidence is not a measured height conflict. A seam can transfer a known height only when the drawing independently identifies it as continuous; a shared projected edge alone can also represent a tier break. The candidate roof still failed independent two-axis floor registration; a trial overlay also left enclosed rooms uncovered. Kept the flat preview cap; strict enclosure remained 6,978 interior-first hits in 625,948 rays.
- **Breeze (2025-013484 PR):** pp1/5 of the stamped set render identically. Identical artwork and native text in one attachment now count once, while different artwork remains eligible as a competing view. From p1's named loops and p2's separate lower-level and garage area schedule, the site stage placed all three plan footprints on the mapped lot: 1,338.04, 433.39 and 433.39 ft² against 1,338, 434 and 434 ft². Parcel fit maximum 1.0085 ft. Cached registration took 8.678 s; no fresh portal time is included. Full editor placement is still blocked on assigning floor sheets to the three structures and verifying their story/grade datums. The pictured design is permit intent, not as-built.
- **Goodwin (2025-013274 PR):** unattended cached replay still rejects the site sheet (0.342 s). Page 1 has filled vector bands for the lot courses and outlined letters for bearings, not missing linework. Full-sheet OCR misreads several bearing characters; do not coerce them to GIS bearings.

- **Prior controls:** Hank/Banister parcel fits 1.9937/0.713 ft; Park View still rejects. Ten independently traced area errors matched the prior baseline exactly. Fresh Chromium reach for that replay: Live Oak 27/27, Hank 18/18, Banister 20/20, Herndon 20/22, Merle A 7/7, Merle B 4/10, Raleigh 19/20. Live Oak DXF validation 24 pass, 3 fail, 7 skip. These are regression controls, not a release pass.

### Follow-through on archived drawings

- **Pasadena:** registered the south and north architectural elevations (p6) to the floor plan (p3), with fit jambs from the ground floor and independent upper jambs withheld. Maximum withheld station errors: south 0.00 in (2), north 0.12 in (3). The south and north roof profile trials add candidate matches, but the independent roof-plan shift still fails fit-station/holdout checks. Roof remains uninstalled; the replay is not a new closure or walk pass.
- **Breeze:** the drawing index now assigns floor/elevation/roof pages to House 1 (6–7 / 9–10 / 11), House 2 (14 / 16–17 / 19), and House 3 (21 / 23–24 / 26). Both viewports now parse on each combined sheet; the 11×17 reduction scale does not apply to the full drawing. The lower floor shapes still need verified category-matched rigid fits, and the written site floor elevations are not on a verified LiDAR datum. No three-building release bundle.
- **Goodwin:** recovered four filled-band centerlines using adjacent transcribed lengths of 100.14, 65.01, 100.14, and 65.00 ft. Without substituting GIS bearings, the reviewed result has 1.81 ft held-out corner error, 1.62 ft full-boundary error and 5.83 ft from the street label to the mapped centerline. The derived area is 6,508.94 ft² vs GIS 6,510.88 ft². This is a reviewed lot reading, not a legal survey or an unattended editor scene.

### Unattended multi-building placement

The numbered-building path parses each indexed plan independently and solves a complete one-to-one footprint assignment. An edge requires a rigid, non-mirrored fit, no more than 1% area difference, and at least 99% overlap; names only break geometry ties. Ambiguous rotations, overlapping site loops, or incomplete assignments block the whole lot. Each building has a separate elevation chain, terrain tie and foundation; a local permit elevation is not a LiDAR datum. At present the path consumes existing numbered site loops; it does not discover all outlined-letter or composite layouts.

| Cold-address evidence, followed by placement replay where applicable | Result | Browser walk / shell |
|---|---|---|
| 3309 Goodwin Ave — 68.22 s stage sum | Fresh AB+C and LiDAR; registered parcel (1.8101 ft withheld corner), but no complete site building loops or verified per-unit floor parse | Not run; no editor bundle |
| 3001 Breeze Ter — 79.94 s intake, 53.70 s placement replay | All three site loops registered (1.0085 ft parcel residual). Each building independently reads 11 ft 4 in finished-floor rise; the site FFE values (101.00, 98.75, 99.00 ft) lack a verified tie to LiDAR. House 1's preliminary fit still has 54.11 ft² excess and 2.22 ft² missing; the two rectangular footprints do not resolve a unique orientation. Upper horizontal registration also remains unsupported. | Not run; no editor bundle |

### Interstory and roof preview checks

**Rule: do not infer a roof from a floor outline or from leak rays.** Unreviewed record sets now attempt a separate vector roof reconstruction instead of falling through the reviewed-file list silently. The reader matches closed face fills to drawn pitch arrows, registers using homologous drawing runs with held-out checks on both axes, and requires labeled side-drawing eave, ridge, plate and ground-floor controls. It installs only a supported single continuous assembly; scans, unresolved tiers, ambiguous pitch or missing coverage remain explicitly unverified. This geometry check does not approve the whole exterior.

| Private test scene | Automatic roof outcome |
|---|---|
| Herndon | The automatic single-assembly path rejected this set. The reviewed stepped path reuses p6 faces and p5 registration (four held-out lines), restores two unarrowed continuation faces and four skylights, and anchors four roof sections separately to p7/p8. Named enclosed rooms are covered on both floors. The p9 written ridge is 9.57 in below the p7 profile, so this is a local preview. The 48-view check improved from 49,565 to 39,386 interior-first rays after the roof, returns and separate stair-cut interstory band; the exterior shell is still not closed. |
| Raleigh | p11 has vector slope annotations over raster roof boundaries, with both steep and low-slope assemblies; no roof installed. |
| Merle A/B | p7 has a composite roof and roof deck. There are closed vector outlines, but no readable pitch callouts in the supported format and unresolved story registration; no roof installed on either unit. |
| Hank and Banister | Existing reviewed assemblies retained as controls. The 48-view scan stayed at 29 / 31,640 interior-first samples respectively; neither is a strict closure pass. |

- Banister: the second-story room finish slabs did not reach the outside wall line or fill the 18-in plate-to-FFE interval. Register the p3 conditioned upper-floor diagram (1,446.36 ft², printed 1,446) separately from its balcony and lower floor. Fit its wall faces without scaling (60 withheld stations on four runs: p90 2.17 in, max 3.20 in). Extrude the rim up from the p10/p11 lower plate, preserving the registered stair cut. The scene test fires 570 rays across the built band; the synthetic half-inch lift must open a detectable strip. This is not a structural or cantilever verification.
- Hank: A6 roof plan and A3/A4 elevations identify three 4:12 shed dormers and three 8:12 lower canopies. The joined preview replaces the host skin under the dormers, rather than layering them over it. The original parent roof's pitch-break disagreement, other subsidiary profiles, and 11 pre-existing wall-top conflicts remain explicitly provisional. The fragment check follows actual height-matched joints or documented tier closures back to an assembly, and rejects both a lifted skin and an internally joined floating assembly.
- An opening assigned past its host wall cannot emit a wall strip or sash in space. Retain its ID as unresolved rather than resizing or deleting it from permit data. Current previews flag 12 such spans on Hank and six on Banister; these are not verified window placements.
- Live Oak control: the approval marker at `db92ea6` points to `63f3164`. Fresh pixel counts for views 1–4 were `0/0/0/0` at `0f4906d`, `0/0/0/827` after the withdrawn built-in change at `e49a871`, `0/30/0/1750` at `8743abd` (interior clearance edits), `0/0/3/2021` at `bbb17ea` and `71a7a7f`, and `0/24/3/4553` at `99d5619` (photo-backed kitchen fit-out). The last values were unchanged at `0323bab`, `2168ec5`, and the current default editor. Do not attribute this to the address-scene roof or lot path or rebaseline without approval.

### Ten-address cold benchmark

Two unattended passes used fresh City and terrain requests and isolated outputs for the same ten addresses. The largest baseline stop was site registration (8/10); four of those never found a candidate site sheet. Preserve real lot-qualified and abbreviated plot titles in the page index. A matching title only nominates a page for the existing parcel checks. For outlined plans, prefer the standalone street label over repetitions of the civic address; the existing mapped-road and four-course checks still apply.

| Address | Baseline first stop | Rerun first stop | Cold seconds before → after |
|---|---|---|---:|
| 7107 Eagle Rose Rd | Site sheet not found | Same | 65.58 → 69.73 |
| 8510 Basil Hayden Ln | Competing parcel fits | Same | 65.97 → 70.36 |
| 4701 Bridwell Ln | Terrain sample budget | Same | 3.69 → 3.85 |
| 7241 Dunaway Pass | Ambiguous street label | Street label resolved; no usable course lengths | 93.63 → 150.83 |
| 8821 Pallas Cat Dr | Parcel corners unverified | Same | 58.94 → 64.66 |
| 1413 Corsac Way | Site sheet not found | Same | 94.81 → 65.62 |
| 4619 Banister Ln | Site sheet not found | Candidate found; four-corner registration not supported | 60.27 → 95.85 |
| 5706 Rotunda Vw | Site sheet not found | Candidate found; four-corner registration not supported | 116.79 → 76.00 |
| 3406 Peregrine Falcon Dr | Parcel corners unverified | Same; additional site candidates rejected | 89.07 → 67.23 |
| 10920 Tallsalt Dr | Terrain sample budget | Same | 5.17 → 3.06 |

Both passes: 8/10 verified permit sets, 8/10 stopped at site registration, 2/10 at terrain, 0/10 editor bundles. Reindexing and replaying the original attachments against the original terrain reproduced these changes independently of portal timing. The fix reduces the missing-sheet subcause from four to two but does not improve end-to-end yield. No tolerance changes, per-address overrides, browser-walk claims for this cohort, or publication. Raw receipts: `build/cold-address-20261215/`.

### Terrain budget and independent outline rerun

Ten fresh, sequential attempts with a four-minute per-address cap; all completed. Terrain and verified permit coverage both rose from **8/10 to 10/10**. Six produced provisional vector floor parses, versus four previously. Site failures on the cold run: three missing readable vector site sheets, two unsupported outlined parcel geometries, two unverified complex parcel corners (one also hit the outlined check), one competing registration, one missing course-length evidence, and one with no supported filled survey strokes. All ten remained unplaced. The final-code replay on the exact newly downloaded inputs aligned one permit lot, not a house footprint. No editor bundles or browser/shell scores for these ten.

| Address | Previous stop | Final evidence from cold attempt + same-input replay | Cold seconds |
|---|---|---|---:|
| 7107 Eagle Rose Rd | No site sheet | No readable vector site sheet | 86.02 |
| 8510 Basil Hayden Ln | Competing parcel fits | Permit lot aligned on replay (0.1244 ft); no isolated footprint or verified p7 scale | 112.70 |
| 4701 Bridwell Ln | Terrain budget | Terrain ready (6.90 ft cells), permit downloaded; no readable vector site sheet | 85.24 |
| 7241 Dunaway Pass | No course lengths | No usable course lengths | 112.05 |
| 8821 Pallas Cat Dr | Parcel corners | Complex parcel corners still unverified | 72.65 |
| 1413 Corsac Way | No site sheet | No readable vector site sheet | 70.29 |
| 4619 Banister Ln | Outlined parcel registration | Redundant GIS vertices removed; no supported filled survey strokes | 82.92 |
| 5706 Rotunda Vw | Outlined parcel registration | Outlined geometry still unsupported | 73.45 |
| 3406 Peregrine Falcon Dr | Parcel corners | Complex parcel corners still unverified | 63.17 |
| 10920 Tallsalt Dr | Terrain budget | Terrain ready (8.41 ft cells), permit downloaded; outlined parcel still unsupported | 54.92 |

The fallback queries Austin's `Building Footprints 2023` for eligible older permits. It checks capture date before geometry, one approved single-unit plan set and its hash, written dimensions on both axes, a rigid shape fit (≤1 ft boundary distance, ≥94% IoU, existing area/rotation tolerances), full lot containment and a withheld front-to-street control. Grade and story checks are separate. The City layer was captured before all ten permits, and the state LiDAR-derived building-footprint probe returned no local candidates around their address points. Bare-earth elevations contain no roof returns. No fallback was accepted; do not count this as improved placement yield. Cold receipts: `build/cold-address-outline/`; final replay: `build/cold-address-outline-final-replay/`.

### Setback placement rerun

All ten fresh runs finished below four minutes, with terrain and verified permit sets in all ten. One setback-verified slab (up from zero), no fully registered floor models or editor bundles. The final-code paired replay recovered two plot sheets the earlier run did not successfully read, but that did not establish their boundaries.

| Address | Previous first rejection | Cold result / final-code paired clarification | Seconds cold |
|---|---|---|---:|
| 7107 Eagle Rose Rd | No readable site sheet | Plot recognized; insufficient usable course labels | 88 |
| 8510 Basil Hayden Ln | Lot aligned, footprint unresolved | Slab placed; no unambiguous floor-wall fit | 76 |
| 4701 Bridwell Ln | No readable site sheet | Portrait plot recognized on paired replay; parcel geometry unsupported | 61 |
| 7241 Dunaway Pass | Course captions unusable | Same | 143 |
| 8821 Pallas Cat Dr | Complex parcel corners | Same | 65 |
| 1413 Corsac Way | No readable site sheet | Same | 66 |
| 4619 Banister Ln | No supported filled survey strokes | Same | 68 |
| 5706 Rotunda Vw | Unsupported parcel geometry | Same | 61 |
| 3406 Peregrine Falcon Dr | Complex parcel corners | Same | 78 |
| 10920 Tallsalt Dr | Unsupported parcel geometry | Same | 71 |

Basil Hayden Record Set p1: parcel residual 0.1244 ft, slab measured 2061.92 sq ft vs 2062 scheduled, site offsets 5 ft 1 in and 5 ft at the sides and 33 ft 4 in to the rear, worst post-fit offset discrepancy 0.0935 ft. Floor sheets pp7/9 independently measured at 9.0119/9.0131 pt per ft. Floor-to-slab, story and grade remain separate from the accepted horizontal slab. The private receipts are under `build/cold-address-setback/` and `build/cold-address-setback-paired/`.

**Basil Hayden private follow-through (same permit bytes):** `resume_slab_stack.py` takes an existing setback receipt and explicit floor, companion-note, and elevation sheet numbers. It is not an unattended stage of `scene_pipeline.py`. Witnessed overall dimensions agree with the fixed slab to 0.245 in on held-out axes. The street-facing fit does not certify the whole wall inventory: roughly 11% of inferred wall solid area falls outside the 0.65-ft slab buffer, mostly at the front, and five inferred spans were restricted. The two floor viewports register by common wall stations and independently numbered stair nosings; the permit shows 16 risers of 7 9/16 in, a 10 ft 1 in floor separation and typical 9 ft 1 in plates on each story. Absolute floor height in the preview is estimated at 625.19 ft from the old bare-earth DEM, not a survey. Recovering exploded swing strokes with real jambs yielded 18 door apertures; Chromium moved 5.88 ft on its first real key press and climbed from the ground spawn to three upstairs targets, but reached only 6/20 reconstructed spaces (9/25 parsed label anchors). Keep the editor bundle private; envelope, room access, and double-height/variable-height details remain unresolved. Bundle and receipts: `build/basil-finish/editor/`.

**Unattended placement replay:** A checked setback slab can now invoke the numbered-stack rebuild without explicit sheet numbers. Base plans, stair-note sheets and elevation sheets must be unambiguous and from the same hash-verified Record Set. The replay uses the native room-title, label-leader, gray-wall and clipped-swing checks; inline opening sizes require two jambs and four wall returns on the locally corroborated pen. Two opposed faceted swings use the outer jambs as one aperture. On the same Basil permit bytes, Chromium reached **19/21 reconstructed spaces and 23/25 parsed label anchors**, moved 5.90 ft on the first key press, and climbed continuously from the ground spawn. The front porch now has a separate face. The garage and one upstairs closet remain unreached. The upper open-to-below floor boundary and the front wall inventory are not verified. Shell check: 1,090 leaks in 752,721 rays. Do not publish or count as a strict pass. Private replay: `build/basil-address/double/8510-basil-hayden-ln/`.
