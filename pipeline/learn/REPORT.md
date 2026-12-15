# Austin permit reconstruction — round 1

The named Hermes `learning-loop` was a self-review workflow with no Austin mode. Its new Austin lane ran intake, build, challenge, score, and readback and preserved the original outputs.

Five cached City Record Sets (96 pages) qualified for internal shadow evaluation: three from 2024 and two from 2025. The 5,649 plan-review records are leads, not downloaded plans. No new PDFs were downloaded; public portal navigation timed out or stayed blank. One shared permit and one local-copy-only plan were excluded. There are no sealed holdouts and no independently labeled training examples yet.

Four fresh floor models: Raleigh 3 pass / 3 fail / 4 unknown; Hank 4/2/4; Banister 5/2/3; Herndon 3/3/4. East 53rd 0/0/10: no supported vector floor sheet. Counts are checks, not accuracy percentages. All four models missed some room-label coverage and failed the connectivity proxy. That does not prove a browser walker gets stuck. Site footprint, independent elevation agreement, and photos were not scored. No candidate or model weights changed. A cross-family reviewer was not invoked.

First round: 101 seconds, cached permits. The scheduled command reproduced all recorded check statuses in 119 seconds. The enabled three-hour local shadow job has a 15-minute ceiling, an overlap guard, and no model spend; it does not gather plans, tune parsers, or publish. The older agent training job remains paused.

Local workflow receipts: `~/.hermes/workflows/learning-loop/runs/20261214-175642-ae59/scorecard.md`, `verification-debt.md`, `run.md`, and `evidence/corpus.json` in the same folder. Scheduled-command replay: `20261214-181145-25c32b`.

Next evaluation work: separately enumerate source room labels and entry/portal geometry, compare to fresh parses before interpreting graph failures, and add a source-derived geometry check on grouped unseen plan families before evaluating a parser fix.

## Updated three-hour lane

- `20261214-193543-29948f`: manually verified through the Hermes cron script runner in 108.4 seconds. Indexed 13 City sets (five more than round two), built eight fresh vector models, read 11/11 raster/outlined sheets with 148 OCR label candidates, and verified the Claude-family response with cited evidence. The live downloader was already running; the job consumed its verified output without starting a second process.
- Room IDs did not explain the failures: renaming room IDs left every reach verdict unchanged, with no duplicate room IDs or dangling opening-wall references in eight models. Eight of 28 legacy polygon misses were explicitly outdoor labels; 20 were not. Keep the legacy score and the narrower diagnostic separate. The reachable-room graph and OCR are not independent correctness evidence.
- Raster extraction produced provisional line-ink cells and OCR boxes. No independent metric scale, raster floor models, sealed group evaluation, or production promotion was verified.

## Measured raster prototype and self-fix gate

Run `20261214-194848-9813fe`: 20 verified City sets, 12 fresh vector floor models, and 18/18 raster sheets with 236 OCR label candidates. **0/18 raster sheets verified scale; no raster house check moved from unknown to pass or fail.** Hank and Banister's four rasterized vector controls also lacked a verified scale, so wall RMS was not measurable. Do not treat the synthetic success as field accuracy. Live Oak's separate default-editor Chromium route was 27/27, and a fresh DXF with cached site and facade evidence returned 24 pass / 3 fail / 7 skip. Neither is a paired candidate receipt.

The raster test reads a fully image-only, dimensioned two-room plan, locates wall centers and thickness in feet, and creates enclosed room polygons. An 8% horizontal stretch and a sheet without scale both abstain. The reader requires a unique OCR-read printed ratio and dimension lines with visible endpoint marks in both axes, agreeing within 1%; it saves image-space marks and the converted geometry. The reported scale applies to that sheet, not to the as-built house. Portals, printed room-area validation, diagonal or broken boundaries, and multistory registration are not verified by this path.

Self-fix follows the challenge stage and writes its decision into the private run. `--self-fix` enables at most one allowlisted paired-wall experiment; it stays off by default and holds without a reviewed sealed split, frozen source controls or a completed advisory challenger. The candidate builds into a separate directory. Judge each house and each protected metric on the same evidence; missing coverage on changed geometry, a changed cohort, an individual regression, or no measurable wall gain keeps the baseline. An evaluator-owned Live Oak receipt must bind to the exact pair and preserve its browser and named DXF results. A fixture shows that a wall gain on Hank cannot hide a room-area loss on Banister. No source code is written by the experiment, and no result is installed in the editor.

Next: recover small dimension text locally at native crop resolution on the real scans, then compare output against independently picked wall and portal marks before trusting any change. Independent reach controls for changed raster geometry are not implemented, so the gate currently holds that kind of candidate rather than accepting an unscoreable change.
