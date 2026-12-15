# Austin new-construction corpus — 2026-12-14

## Round 2 intake update

The public UI downloader saved six additional PDFs (265 pages, all 2026 applications) in the first batch. Four had recognized floor sheets; one of those was titled “Pages from …-record.pdf” and was not admitted as a complete Record Set. Two had unverified floor sheets. Round 2 admitted three new cases plus the five cached cases (eight total; six native floor-model builds). The sheet index for the six new PDFs has 30 native-text vector pages, 230 OCR-classified or attempted pages, and five OCR failures. It recorded seven floor, two site, 29 elevation and 12 section pages; labels do not establish completeness. No training/holdout assignment was made. `data/acquisition.jsonl` records subsequent acquisition results privately.

**Discovery index, not training data.** The date window is inclusive, 2023-12-14 through 2026-12-14, on *plan-review application date*, not listing date or date of construction. Scope is City of Austin R-101 and R-103 new construction PR metadata, plus a non-exhaustive new-home listing discovery pass and two legacy leads with matching City PDFs. A mailing address of Austin is not proof of City jurisdiction. No new images or PDFs were saved.

| Application year | City plan-review cases | Exact single-case address joins | Training-ready gold |
|---|---:|---:|---:|
| 2023 (partial) | 59 | 0 | 0 |
| 2024 | 1,781 | 2 | 0 |
| 2025 | 1,860 | 1 | 0 |
| 2026 (through Dec 14) | 1,949 | 7 | 0 |
| **Total** | **5,649** | **10** | **0** |

- 38 leads: 36 advertised new-home leads and two legacy listing leads whose current status was not verified. 28 had publication signals beyond a model name or ambiguous floor-plan tab (26 David Weekley print-plan controls, one Brohn address floor-plan section, and one legacy search result explicitly identifying a 2D floor plan). These signals do not verify that the depicted options are the ones built. Ten exact single-case joins (nine with publication signals), two ambiguous cases/units and 26 without an exact match in the scope. No sold-listing sweep was performed.
- Six filename-identified, hash-checked Record Sets already cached locally under `pipeline/inputs` matched in-window PR IDs; page counts **16, 18, 19, 20, 23, 65** (median 19.5). Existing indexes classify floor plans and elevations in all six, and site plans in five. This is an availability sample, not a random sample; one set is multi-address. The requested 20-PDF download sample was not completed. No PDFs/photos were transferred to the laptop.
- **4700 Banister Ln** (`2024-110348 PR`): listing search explicitly mentions a 2D floor plan; cached 19-page Record Set with indexed floor sheets pp. 5–6. Exact address-level reference pair; independently comparing layout and clearing both sources remain outstanding.
- **908 Redd St** (`2026-029366 PR`, plan C403): builder search identifies a print plan and AB+C public UI confirmed `RECORD SET.pdf` on the exact case; not downloaded. **803 Herndon Ln** (`2024-035776 PR`): cached 18-page Record Set; a listing tour's floor-plan section alone did not establish that a drawing exists.
- Existing `training/matched.csv` contains 689 legacy matches with 81 rows having ≥10 photos. It was used to scope legacy availability, not reused as licensed media intake. Its issue-date window and matching rules differ from this snapshot.

## Access and rights

| Source | Decision |
|---|---|
| [Austin Open Data terms](https://data.austintexas.gov/stories/s/ranj-cccq) / PR dataset `n8ck-xkda` | Published API, dataset marked public domain. Fetch only selected case fields, pace requests at ≥2 seconds, never collect owner/contact fields or use the join to identify individuals. |
| [Austin Development Services Records & Research](https://www.austintexas.gov/development-services/records-and-research) / AB+C | Public folder inspection using normal UI; no login or access-control workaround. Public records access does not grant training rights over privately authored plans. No new PDFs downloaded. |
| David Weekley Homes | Robots reviewed. Terms limit website/material use to personal, noncommercial use and prohibit deep links. Discovery references use search-index facts and page IDs only; no media reuse or direct plan URLs in the delivered index. |
| Brohn Homes | Robots reviewed. Linked Clayton terms limit use to personal/noncommercial and don't license images. Discovery facts only; no floor-plan graphics, renderings or listing photos retained. |
| Brookfield Residential / KiliGray | Robots and applicable policies reviewed; Brookfield terms bar automated agent harvesting and KiliGray robots disallow training crawlers. Excluded from export. |
| JamesEdition / MLS Tours | Search-index mentions used as legacy leads only; no media accessed for training and no reuse clearance established. |
| Matrix, Compass, Zillow, Redfin, Realtor.com | No account access, no scraping and no new intake. |

To promote a candidate, obtain recorded training rights for both assets (including any planned transforms or sharing), acquire the authorized versions, and compare the exact address/unit, elevation/options, floors and effective permit revision at sheet level. Permit plans are not as-built. Group repeated builder plan families and shared permit projects before creating training/evaluation splits. Do not treat a marketing plan name, a PR case or a public PDF as gold. The discovery exporter deliberately emits no trainer inputs.

## Reproduce from repo root

```sh
python3 pipeline/corpus/harvest_permits.py --as-of 2026-12-14 --out pipeline/corpus/run/permits.json
python3 pipeline/corpus/harvest_new_construction.py --discovery pipeline/corpus/discovery-2026-12-14.json --permits pipeline/corpus/run/permits.json --portal-checks pipeline/corpus/portal-checks-2026-12-14.json --out pipeline/corpus/run
python3 -m unittest discover -s pipeline/corpus -v
```

`run/candidates.csv` is the review list. `run/index.json` is the provenance and join manifest, and `run/permits.json` is the City metadata snapshot. All stay local on the mini; no media files are tracked. The committed discovery and portal-check JSON files are small metadata manifests required to reproduce the join.
