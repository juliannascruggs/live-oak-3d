# DesignEase — soft-close hardware and cabinet inserts

**U.S. supplier snapshot, December 16, 2026.** [`hardware-rules.json`](hardware-rules.json) expands the 24-SKU baseline to 112 exact order references, including 28 IKEA drawer kits and 19 Blum slide configurations. This is a planning-tool export, not a live editor feature or fabrication approval. Each priced item records its seller, purchase unit, source and observation date; retained offers may date to December 14.

## What the planner must know

| Selection | Required inputs | Never infer from |
|---|---|---|
| Hinges and plates | Platform, construction, front style, actual overlay or inset reveal, leaf W/H/thickness/loaded weight, hole pattern or available boring zone, hinge-center span, swing obstructions | Box width or a nominal front label |
| Drawer slides | Platform, actual inside depth from the drawing’s front datum, spacing between rail mounting planes, clear height, mounting method, front style, actual box length and stock thickness, total moving load | Outside depth or nominal slide name |
| Inserts | Insert role, mounting type, applicable construction, clear opening, internal pocket and obstructions, front type, hand and travel where relevant | Nominal box width, closed part envelope alone, or model suffix |

Treat `opening_screen` as a dimensional candidate. Keep manual-review lines out of the automatic shopping list. An unknown requirement is not zero; a part without a verified match is not interchangeable. Verify hardware fastening, boring and actual motion against the exact drawing before ordering or drilling.

## Hinges and plates

Use the [Blum U.S. concealed hinge manual](https://d2.blum.com/services/BEC003/concealedhinges_ep_dok_bus_%24sen-us_%24aof_%24v18.pdf). For supported frameless work, start with screw-on nickel CLIP top BLUMOTION:

| Application | Hinge | Plate selection |
|---|---|---|
| Straight-arm full overlay | `71B3550`, 110° | `173L6100` (0 mm) or `173L6130` (3 mm), whichever yields the specified overlay at the actual bore distance |
| Shared panel / partial overlay | `71B3650`, 110° | Same plate choices; the cranked arm has a different fixed distance |
| Frameless inset | `71B3750`, 110° | `173L6100`; use inset reveal and plate setback, not the overlay equation |
| Full overlay in front of an inner drawer | `71B7550`, 155° | 0 or 3 mm; verify installed door, hinge arm and drawer clearance at the actual opening angle |
| Blind corner | `79B9550` is a 95° specialty inset hinge | Use the blind-corner diagram and trial fit, not the standard 0 mm plate. `71T6550` is 170° **self-closing, not soft-close**, and is not a default blind-corner substitute. |
| Compatible face-frame wraparound | `38N355B.06` / `.08` / `.10` for ⅜ / ½ / ⅝ in overlay; `39C355B.22` for 1⅜ in | No separate plate. Check exact frame profile, cup geometry, reveal and application. |

For overlay, use **OL = FD + B − H** in mm: `B` is edge to cup rim, `H` is plate height, and `FD` is 11 mm for the above straight arms or 1.5 mm for the half-cranked 110°. At `B=5` mm, the straight arm gives 16 mm overlay with the 0 mm plate or 13 mm with the 3 mm plate. For these 35 mm cups, center = `B + 17.5 mm`. For the inset hinge and 0 mm plate, `reveal = 7 − B`, and move the standard plate position back by door thickness + 1.5 mm. Check Blum’s minimum reveal table for the actual edge profile and thickness; matching the nominal overlay alone is insufficient. Order one plate per CLIP hinge and add appropriate fasteners.

Count per leaf using **both height and loaded weight**, including pulls and door-mounted storage. The export uses a conservative preliminary screen: **2** at up to 36 in and under 15 lb; **3** at up to 56 in and under 30 lb; **4** at up to 76 in and under 45 lb; **5** at up to 96 in and under 60 lb. These are planner screening limits, not transcribed chart breakpoints or a load warranty. The outer hinge centers must be farther apart than the door is wide; if that cannot be achieved, or the door exceeds the screen, confirm a layout with Blum rather than adding hinges by guesswork. Any nonstandard door requires the exact chart/configurator.

## Wood drawer sizing and purchase quantities

Sources: [Blum TANDEM](https://d2.blum.com/services/BEC003/tdmbmn_ep_dok_bus_%24sen-us_%24aof_%24v15.pdf) and [Blum MOVENTO](https://d2.blum.com/services/BEC003/movento_ep_dok_bus_%24sen-us_%24aof_%24v7.pdf). Use each row’s dimensional table and mounting method. For a new drawer select the longest compatible row, then verify load and price the entire assembly. A replacement drawer must match the existing box length and preparation; a shorter runner is not a substitution. Examples for the 3 mm overlay setback:

| Drawer length | TANDEM 563H minimum inside depth | Direct-mount MOVENTO 763. minimum inside depth |
|---|---:|---:|
| 9 in | 266 mm | — |
| 12 in | 328 mm | 325 mm |
| 15 in | 404 mm | 401 mm |
| 18 in | 480 mm | 477 mm |
| 21 in | 557 mm | 553 mm |

A nominal 24-in case commonly accommodates 21-in runners, but the measured depth decides. A **nominal 15-in box does not accommodate a 15-in drawer** on these rows. Inset and behind-door applications need their own setback and clearance check. 27estore/custom cases need measured mounting planes and manufacturer hole or blocking verification; they are not automatically a Blum drilling pattern.

- **Inside drawer width = mounting-plane opening width minus the runner series’ deduction:** 42 mm for 563H and the listed MOVENTO rows; **49 mm for 563F**. Outside drawer width adds both measured side thicknesses. At 500 mm opening and two 16 mm sides on 563H: 458 mm inside, 490 mm outside. On 563F with two 19 mm sides: 451 mm inside, 489 mm outside. Standard locks require at least 170 mm inside drawer width.
- Use the exact rear notch and hook drawing. Standard rows use 13 mm nominal bottom recess and at least 7 mm top clearance. Opening height minus maximum box height: 21 mm TANDEM / 23 mm MOVENTO. Rail width spacing and clear front aperture are separate checks.
- One runner **pair** and one lock of each hand: TANDEM `T51.1901 L` + `T51.1901 R`; MOVENTO `T51.7601 L` + `T51.7601 R`. No cross-family substitutions. Direct side mount does not add rear brackets. The specified face-frame rear-attachment rows add two supports: `295.3750.03` for standard TANDEM H/F, `295.3700.21` for the listed 9-in rear socket within its 266–282 mm depth range, or `295.3750.02` for MOVENTO 763H. Do not use rear-mount maximum depth as a universal depth limit.
- 563H, 563F, 763., 763H and 769. are separate families/variants in the sizing table. 563F is the thick-side option in the 21-in row. The U.S. static/dynamic ratings are not equivalent, and the stated dynamic ratings reference tests on 21-in drawers. Confirm actual loading, runner screw locations and wide-drawer stability. Specialty narrow, powered, inset and side-mount cases are not auto-approved.
- **Example BOM:** compatible 21-in, side-mounted TANDEM 563H: `563H5330B` pair ($20.55) + one of each `T51.1901` lock ($1.86 each) = **$24.27 before screws, freight and tax**. Fasteners are a separate order line where required.

## IKEA SEKTION

Use [IKEA’s U.S. buying guide](https://www.ikea.com/us/en/files/pdf/e5/d4/e5d4911b/sektion-bw_mar_2026.pdf) and exact case/front assembly instructions. [UTRUSTA 110° `805.248.82`](https://www.ikea.com/us/en/p/utrusta-hinge-w-b-in-damper-for-kitchen-80524882) is the ordinary compatible side-hung hinge ($16/2); [153° `104.272.62`](https://www.ikea.com/us/en/p/utrusta-hinge-w-b-in-damper-for-kitchen-10427262/) is the wide-angle option for compatible doors in front of inner drawers ($24/2). Aggregate actual hinge counts by SKU and round up to whole packs. For horizontal fronts use the specifically supported [UTRUSTA lift/push-open kit](https://www.ikea.com/us/en/p/utrusta-hinge-push-open-for-horizontal-door-white-40465417); the [side-hung push opener](https://www.ikea.com/us/en/p/utrusta-push-opener-80230224) is a separate system. Follow documented damper settings; do not promise push-open plus soft-close on the same side-hung configuration.

**MAXIMERA is a complete drawer kit with runners**, not a bare slide. Match exact listed nominal width, depth label and low/medium/high option, plus the compatible decorative or inner front. A 24 × 24 high `102.656.79` is a $59 kit before the front. The 17¾-in high kit is not a 14¾-in kit. No current U.S. SEKTION-compatible EXCEPTIONELL order SKU was verified; [IKEA UK EXCEPTIONELL](https://www.ikea.com/gb/en/p/exceptionell-drawer-medium-with-push-to-open-white-00447821/) is not U.S. fit evidence. Do not add generic Blum locks or substitute a METOD runner.

## Rev-A-Shelf and corner selection

| Role | Candidate / blocking constraint |
|---|---|
| Single 35 qt, nominal B15 | `4VLWCSC-1535DM-1`, **$210.99**; overlay face frame 11.50 W × 19.88 H × 21.63 D in; frameless use the stricter 11.75 × 20 × 21.75. The retailer’s 10¾-in width is not an opening. |
| Double 35 qt, nominal B18 | `4VLWCSC-1835DM-2`, **$224.99**; face-frame overlay 14.50 × 20 × 21.75, frameless overlay 14.75 × 20 × 21.75. The other seller’s `-18` suffix listing stays separate until confirmed. |
| B21 waste; premium/inset | Preserve exact 35/50 qt and door-mount configurations. The 21-in double 50 qt drawing calls for **22.125 in** depth, not the retailer’s 21¾. Do not use an overlay SKU as an inset substitution. Where construction minima or suffix fit are not resolved, require review. |
| Vertical/spice/base organizers | Catalog 448 standard and soft-close 5/8/9 versions separately. Conflicting product/opening widths on the 5 and 8 soft-close rows block automatic ordering. Check full-height space, bracket sweep and attached front. Rollout `4WDB-15SC-1` is a behind-door kit, with matched ⅞-extension soft-close runners included. |
| Blind corner and LeMans | `5PSP-15SC-CR` needs **15 × 22 × 21.66 in** aperture, *and* a separate blind pocket and motion check; 18-in 5PSP has its own row. Kesseböhmer LeMans II `2503880005` is a right-swing alternative, not a Rev-A-Shelf product; confirm exact handing, damper contents and opening range. |
| Lazy Susan | Separate pie-cut 24/28-in diameters; confirm 26–32 in post height, rotating door configuration and unobstructed rotation. Do not use shelf diameter as rectangular opening width. |
| Tray divider, pantry, sink/tip-out | Verify brackets, adjusted frame height, plumbing, false-front geometry and loaded travel as applicable. Tip-out set includes hinges; it is not designated soft-close. |
| Cutlery, knife and pegs | Measure clear **drawer interior** at its narrowest point and closed loaded height. For trimming, verify template/cut margins and usable compartment size; knife removal and handle clearance require manual review. |

## Where to buy

Start with [Woodworker Express](https://www.woodworkerexpress.com/), an [authorized Rev-A-Shelf reseller](https://rev-a-shelf.com/find-a-dealer/authorizedwebresellers). Its [published standard ground tiers](https://www.woodworkerexpress.com/shipping-policy.html) are $7.95–$32.95 before exclusions or freight. Same-day **dispatch** is not arrival. [Woodworker’s Hardware](https://www.wwhardware.com/delivery-options) is the preferred exact listing for the B18 value double and the TANDEM rear bracket, and advertises qualifying free ground over $200. Check Home Depot pickup at the destination on tied SKUs; compare CabinetParts, Hardware Hut and Amazon only for the same model, finish, pack and seller terms. The tall pantry carries listed LTL charges, so compare the complete delivered baskets. IKEA hardware stays with IKEA. Prices are evidence snapshots, not a claim of lowest market price or live stock/checkout ETA.

Run `python3 research/kitchen-2027/validate_hardware_rules.py` from the project root. The checker validates unique SKUs, rule references, purchase units and key dimensions; no live editor or physical installation was tested.
