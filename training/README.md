# Training-house finder (permit plans + listing photos)

Run order (all in this dir):
1. `python3 permits.py` -> candidates.csv. Socrata 3syk-w9eu, work_class=New, permit_class_mapped=Residential, permittype=BP, issue_date 2018-2024, zips 78704/78703/78702/78745. 6,467 rows. Only permit_class `R- 101 Single Family Houses` (2,639) and `R- 103 Two Family Bldgs` (223) are kept for the join (the rest are garages, ADUs, walls). That is 2,622 unique normalized addresses.
2. `~/.hermes/tools/homesearch/.venv/bin/python listings.py` -> listings_raw.json (homeharvest: sold past 1095 days + for_sale per zip). 7,021 listings.
3. `python3 match.py` -> matched.csv. Join key = normalized `full_street_line` vs `original_address1`: uppercase, strip punctuation and Unit/Apt, abbreviate street suffixes and directions. Where an address has several permits, the latest is kept. Photos come from the `photos` column of matched.csv, separated by `|` (strip the `?w=...` query); it is capped at 40 by realtor.com.
4. Plans: PR folder -> `n8ck-xkda` by project_name, or BP `masterpermitnum` = PR `folderrsn`. Then run `abc_portal.py "<PR number>" <outdir>` (skill austin-build-connect-lookup), one at a time with a 30 s gap (`runabc.sh`). Photos: replace `-w480_h360_x2.webp` with `-w1280_h960_x2.jpg` in the URL to get full-size jpgs.

## Counts
- 689 matched addresses (matched.csv). 666 have only 1 photo (the primary) and 23 have none. Listings with a full gallery are the minority: 81 matched houses have >=10 photos and 70 have >=20.
- Not yet checked: which of the 689 have an ABC Record Set. The 3 houses tried (top by newest permit and photo count) all had one.
- Caveat: many matched homes are currently for sale and not yet built (year_built 2025/2026) or are the newest-permit rebuilds. Prefer sold listings with >=20 photos for answer-key quality.

## Houses downloaded (houses/<slug>/{plans,photos})
| slug | BP | PR | photos | size |
|---|---|---|---|---|
| 4513-hank-ave | 2024-147762 BP | 2024-138803 PR | 40 | 30 MB |
| 803-herndon-ln | 2024-088517 BP | 2024-035776 PR | 39 | 102 MB |
| 4700-banister-ln | 2024-127075 BP | 2024-110348 PR | 36 | 29 MB |
| 4407-merle-dr | (duplex) | 2023-021136 PR | 38 | 28 MB |

Each plans/ has a Record Set PDF (the stamped plan set), which was verified with pymupdf: 20, 18 and 19 pages.

## Nightly at scale
Cron `permits.py`, `listings.py`, `match.py`. Take matched rows with photo_count>=20 that are not already in houses/. Run the PR lookup and `abc_portal.py` for 1-3 houses per night at most (Incapsula / login bounce risk). Delete everything in plans/ except the Record Set (the portal downloads 5-9 files) to keep each house under about 40 MB. Check `df` first, since disk is tight.
