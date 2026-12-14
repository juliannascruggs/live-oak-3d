# Austin address → permit plans

Run from the project root:

```sh
uv run --with 'playwright==1.66.0' python3 -m playwright install chromium
uv run pipeline/city_plans.py '4513 Hank Ave, Austin, TX'
```

Requires system `curl`; install `tesseract` for automatic indexing of scans and outlined lettering. No City login or API key is used. Run one address at a time. The default output is `pipeline/inputs/<street-slug>/city/` (git-ignored); use a different dedicated directory with `--out`.

| Artifact | Contract |
|---|---|
| `report.json` | Result, matched/rejected-by-selection candidates, linked building permits, selected permit, attachment inventory, cache status and stage timings. Treat `status`, not file existence, as authoritative. |
| `permit_plans.pdf` | Selected intact City PDF or explicitly supplied local PDF. The original City-named attachments, including revisions, are retained separately under `attachments/<folderrsn>/`; filenames and hashes are in `download.json`. |
| `sheets.json` | One row per original one-based page, with kind/level, printed scale where detected, classification method, OCR rotation, selected filename, attachment SHA-256, permit/folder ID and source date. `unclassified` is normal for specialist sheets and uncertain titles. |
| `house.json` / `parser.log` | Optional **provisional** PDF-parser output, not verified geometry. Only generated for a City single-property case with recognized native vector floor sheets. A shared folder or OCR-only floor identification cannot select unit geometry or validate scale. |

`--lookup-only` lists current City matches without visiting AB+C. `--permit '2024-138803 PR'` chooses a matched review explicitly. `--refresh` replaces the hash-validated attachment checkpoint from AB+C. `--no-ocr` is faster but can leave legitimate plans unclassified; `--no-parse` only delivers plans and sheet evidence. If the City review is absent, `--local-pdf /path/to/existing.pdf` indexes a supplied copy without attributing it to an unverified folder. The app and original measured-DXF pipeline remain unchanged.

The lookup queries both City Open Data datasets, prefers approved residential construction/addition/remodel records, and resolves a different parent address only when a matching issued building permit points to that review's `folderrsn`. AB+C opens the exact PR case, checks the folder heading and attachment rows, and stops on login/block. It downloads likely plan attachments, not deeds or supporting forms. A stamped revision can be a partial delta: the primary PDF favors coverage of distinct floor levels, then revision rank; **do not assume the primary PDF includes every later change**. Source plans are approved design intent, not a measurement of what was built. No model is published by this stage.

Exit 0 = `plan_set` or `lookup_only`; 2 = no matching public review / no plan attachment / unverified sheets; 1 = access, transport, or processing error. A parser failure or skip is separately recorded and does not negate a successful plan retrieval.

## Live checks

| Address | PR / primary PDF | Floor / elevation pages | Result |
|---|---|---|---|
| 4513 Hank Ave | 2024-138803 PR / 20 pages | 3–4 / 5–6 (p9 interior) | Live pull + provisional 2 floors, 24.7 s (`--no-ocr`) |
| 803 Herndon Ln | 2024-035776 PR / 18 pages | 4–5 / 7–9 (p9 building tent) | Live pull + provisional 2 floors, 30.4 s (`--no-ocr`) |
| 4700 Banister Ln | 2024-110348 PR / 19 pages | 5–6 / 10–11 | Live pull + provisional 2 floors, 24.6 s (`--no-ocr`) |
| 1802 Raleigh Ave | 2025-000123 PR / 23 pages | 8–9 / 12–13 | Live download 15.0 s; reindex from cache + provisional 2 floors, 21.9 s |
| 932 E 53rd St | 2025-000109 PR / 16 pages, 5-page revision also saved | 3–5 / OCR-tagged | Live download 22.5 s; cached OCR run 49.4 s. Lettering is outlined; vector parser declined. |
| 819 Johnny Limon Way | 2025-000170 PR at 817 Johnny Limon Way / 65 pages | 3 floor / 5 elevation candidates | Live parent-lot match and PDF, 44.0 s (`--no-ocr`); geometry skipped, shared set. |
| 900 W Live Oak St | 2013-076252 BP found, no PR in Open Data / 19-page existing local PDF | 10–11 / 12–13 | Local scan indexed in 48.3 s; not a live plan fetch. |

Offline regressions: `python3 -m unittest discover -s pipeline -p test_city_plans.py`.
