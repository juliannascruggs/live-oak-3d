# Exterior photo detail acceptance

Photos 1–4 below are owner order: `site_img4`, `site_img6`, `site_img3`, `site_img1`. Cross-checks use the MLS corner (`hidden-005_img2`), entry (`015_img7`), fence (`037_img38`) and courtyard (`038_img39`) views. Photo-estimated geometry is not surveyed.

| Feature | Evidence and editor check |
| --- | --- |
| Carport ceiling | Photos 1–2 and owner correction: dark closed ceiling, two visible circular recessed lights. Probe checks complete soffit, no exposed joists, two flush light faces. Two is a visible minimum, not an electrical schedule. |
| Rear screen | Photos 1–2: brown horizontal boards beyond the rock bed, not an opaque panel across a bay edge. Probe checks a sourced slat run outside the bay with a gap at the outer end; existing open-side and rock-bed checks also run. |
| Entry | Photos 1–3 and MLS 015: one tall glass leaf, dark exterior frame, low black threshold. Check transparent pane and two jambs, step against landing and measured openings. The adjacent window is independent and stays in place. |
| Upper dark inset | Photos 1–2, MLS corner and FPG 7AA/A25/9D9: three horizontally divided sashes on the long elevation, not two. Keep all three measured stations and the separate narrow return sash. Probe samples near-charcoal boards. The straight-on photo camera can still hide one sash behind foreground elements; do not infer a missing aperture. |
| Roof edge | Photos 2–4 show a level cream profile. Check common top datum across parapet and projecting surround and no unsupported dark wrap. Preserve the drain plane behind the visible parapet. |
| Live Oak end | Photo 4 and MLS 038 show the near-square two-pane sash and small staggered cladding above the sliders. Jambs stay at FPG 788; reduced glass height is within the 3 in p12 tolerance. Remove the unsourced projecting side canopy; retain measured openings. The adjacent house’s dark volume is not an opening in Live Oak. |
| Front fence | Photos 3–4 and MLS 037/corner: dense gray horizontal boards in dark frames, masonry mailbox corner and a low masonry plinth on the return. Probe checks the run, boards, corner and plinth; exact bay widths are approximate. The exposed Bouldin approach stays open. |

Run `app/qa/check.py` for the default scene probes and measured overlay. Render owner views with `app/qa/v4/exterior.py --output build/v7`. Visual comparison is separate from mesh checks: the first review found apparent entry landing depth and window visibility still vary by view, and a thin cap may be visible in photos. Do not treat a mesh pass as a claim of pixel-perfect similarity.
