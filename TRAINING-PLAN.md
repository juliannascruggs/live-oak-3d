# Self-training plan — House-to-3D (v0, Dec 7 2026)

Purpose: PURPOSE.md, items 1–4. Let the system get smarter around the clock on every house it can reach, without Julianna.

## Core idea: houses that come with their own answer key
A house that has BOTH a plan (the truth) AND photos (the input) is a free training example. The system:
1. Builds the 3D model from the photos and the plan the way it would for a customer.
2. Renders the model from the same viewpoints as the real photos.
3. Scores it automatically, with no human:
   - plan consistency: walls, doors, windows and stairs match the plan (all the R2/R3 checks);
   - photo match: per-side material zones, window counts and overhangs read from the photo vs. from the render (R4/R5);
   - pixel and shape similarity of the render vs. the photo, from matched cameras;
   - time per house (R7).
4. Logs every miss with its rule (R1–R7) to a learning log. Recurring misses become new rules, new checks, or fixes to how a stage reads plans or photos.
5. Re-runs the regression set, including 900 W Live Oak and her 23 checks, before any change is kept. The score has to go up and nothing old can break.

## Data sources (checked Dec 7)
- **City of Austin permits:** 27,990 new residential building permits issued since 2020. Their plan-review cases (62k since 2020) often carry the full architect plan set (floor plans, elevations, roof) in Austin Build + Connect. We already have a working downloader for that site.
- **Listings:** a listing feed with 75 to 100 photos per home (already used for buyer maps). New builds usually have pro photos plus a floor plan image.
- **Aerial:** Esri World Imagery for every address.
- Join: address → permit plan set + listing photos + aerial = one training house. Start with 78704 / 78703 / 78702 new builds from 2018 to 2025 that are listed or recently sold.

## Loop
- A **training job** runs continuously, a few houses an hour, within limits. It's gentle on the city site (one browser, slow pace) and has a disk budget: keep only the derived JSON plus a few crops, and delete the raw PDFs after parsing.
- **Nightly report** to topic 2448: houses processed, average time, scores per rule, top 3 recurring misses, and what changed in the tool. One short message, numbers only.
- **Weekly:** pick the worst rule and fix that stage. Re-run the regression set and post before/after numbers.

## Stage order (what has to exist before the loop is worth running)
1. The pipeline works end to end on Live Oak (in progress: parser, photo/site readers, generic builder, validator).
2. Plan-set reader for permit PDFs (vector pages → walls/openings; image-only pages → vectorize).
3. Camera matcher: estimate where each listing photo was taken from (vanishing lines + plan) so renders line up with the photos.
4. Auto-scorer (above), then the training job, then the nightly report.

## Beyond plans: the Art Basel benchmark
Photo-only houses (no plan) are the real goal. Once enough houses have plan + photo pairs, train or tune the photo-to-layout reader on them, and look at current photo-to-3D models (Gaussian splats / NeRF from listing photos; single-image depth and room layout). Track the public state of the art weekly and bring in what beats our own stages.

## Limits (honest)
- Disk: about 4 GB free. The loop must stay small, or wait for the external drive.
- AI-vision cost and quota: batch, cache, and use cheap passes first.
- City site: rate-limit, no bulk scraping that could get blocked; respect their terms.
