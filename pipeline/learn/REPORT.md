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
