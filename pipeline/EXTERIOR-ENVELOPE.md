# Exterior envelope regression

`python3 pipeline/check_shell_batch.py MANIFEST.json OUTPUT` runs the same editor mesh builder with and without the new envelope against identical input JSONs. The manifest maps case names to scene directories containing `house.json` and optional `site.json` / `facades.json`. Each direction sweeps the interior mesh bounds on a 0.42 ft grid; 48 views per model. Strict acceptance remains zero interior-first rays. Do not count legitimate glazing as a leak, and do not use the location heuristic to discard rays. Its categories are plan-relative leads, not proven causes or counts of unique physical holes.

The outer face is independent of the room solids. It reuses a sourced outline, projects hosted apertures onto nearby parallel face runs, leaves documented unlidded openings as unresolved rather than inventing a panel, and generates an exterior rim at registered floor levels when there is no installed band. The rim is a facade strip, not a slab across a stair opening. Roof contact uses the underside of the lowest eligible roof facet; awnings and glass aren't bearing planes. Existing independently reconciled facade skins and rims take precedence. Missing roof evidence leaves the existing flat preview cap explicitly unverified, not a verified roof. A provisional wall-envelope outline is not proof of the conditioned boundary, especially at covered porches. This pass does not infer porch roofs, register missing stories, or fix incomplete roof plans.

## Paired measurement (December 15, 2026)

Location columns are **percentages of after rays**, not percentages of leaks. `—` means no rays attributed or rounds to zero. The heuristic roof column refers to a projected entry station, not a proven missing facet. It did not attribute any after rays to the covered-area category; unresolved rays can still originate there. The denominator is 12 modeled inputs (Merle units separately), not the raw permit corpus.

| Model | Before → after | Rays after | Ground wall | Interstory | Upper wall | Wall-to-roof | Roof plane | Opening | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hank | 29 → 29 | 948,853 | — | — | — | — | .001 | .002 | — |
| Banister | 31,640 → 22,902 | 641,165 | — | — | — | — | 3.565 | — | .007 |
| Herndon | 37,815 → 11,108 | 494,167 | .194 | <.001 | .305 | .005 | 1.313 | .007 | .424 |
| Raleigh | 73,683 → 20,498 | 1,169,961 | .001 | .002 | .320 | .047 | — | — | 1.381 |
| Merle A | 13,168 → 1,338 | 531,205 | .011 | .005 | — | — | — | — | .236 |
| Merle B | 29,327 → 2,394 | 486,978 | .009 | .170 | — | .039 | — | .029 | .244 |
| 12916 Staywell | 44,086 → 2,139 | 501,671 | .230 | .087 | — | — | — | — | .109 |
| 13008 Staywell | 44,076 → 1,842 | 501,593 | .169 | .087 | — | — | — | — | .111 |
| Osimiri | 66,242 → 3,456 | 494,510 | .340 | .359 | — | — | — | — | <.001 |
| Riversdale | 66,288 → 2,978 | 575,232 | .342 | .176 | — | — | — | — | .001 |
| Lucinda | 2,369 → 1,421 | 198,003 | .240 | .003 | — | — | — | — | .475 |
| Live Oak (generated DXF, not saved editor) | 37,522 → 37,522 | 374,145 | .393 | .001 | .047 | .097 | — | 3.185 | 6.306 |

Raw manifest and reports: `build/exterior-envelope/cohort.json` and `build/exterior-envelope/final/`. Inputs are the saved Hank/Banister scenes, the roof-equipped Herndon preview, the Raleigh/Merle/Live Oak `turn-ratchet` snapshots, and five metric-raster inputs from `whole-stairs-fresh`. These totals are not interchangeable with earlier local-floor-only counts: those used a different scene/denominator. Ten improved, two were unchanged, none met the strict rule (446,245 → 107,627 interior-first samples).

The seven Chromium walk routes retained their room reach: Live Oak 27/27, Hank 18/18, Banister 20/20, Herndon 18/22, Merle A 7/7, Merle B 4/10, Raleigh 13/20. This is a ratchet, not a clean walk pass. Four Live Oak default views were pixel-identical to pre-change HEAD; three views already differ from the recorded owner-approved revision. JS suite: 29/31; Hank's zero-ray assertion and Banister's scheduled window width (4.84 vs 5 ft) were reproduced on pre-change HEAD. No release.

## Lot previews and carport repair

Herndon p4 path 527 supplies the separate carport slab and four column knockouts; the p4 east elevation corroborates the four supports. Each support must meet one complete lower roof facet across its footprint. The carport remains open. Do not reclassify this opening as a missing garage door or derive the slab from the roof perimeter. The Herndon lot preview uses the real 3DEP tile, p2 parcel controls (2.75 ft max residual), and p4 registration with 4 and 14 withheld wall stations. Its relative grade preview still has about 2.2 in of local terrain intrusion; no absolute datum or foundation contact claimed. Banister uses its saved LiDAR scene. Neither preview clears visual or shell release checks.

The repeat shell audit on the **unchanged 12 frozen inputs** reproduced every preceding count (107,627 sampled rays after envelope, zero strict passes); these counts do not include the newer Herndon lot assets. Automatic roof retry confirmed no additions for Raleigh (no closed vector faces with attached slopes), either Merle unit (no readable pitch callouts), Hank (no matching architectural pitch sheet), Banister (scale ambiguity), or Herndon (incomplete room coverage for the automatic single-assembly candidate). The existing independently reviewed roofs stay in place.
