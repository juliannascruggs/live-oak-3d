# Thin-face bake triage

Result: no common root cause demonstrated. Keep the original bake and materials. All bake variants used the same round-10 design GLB (SHA-256 `3adc604afb98f174d9b62307e03e5b173a80576a14972aa72c42505f93441803`). Run `bake_thin_probes.py` under Blender to compare the same visible face stations independently of atlas packing. The values below are 8-bit display luma, not linear radiance. The 24-sample Metal bakes retain the existing AgX settings.

| Face | Baseline | Albedo only | Lighting only | Reconnect coplanar triangles before charting | Nearby 18 W test light |
|---|---:|---:|---:|---:|---:|
| Window stile 3 | 0 | 0 | 0 | 18 | 0 |
| Window stile 21 | 2 | 38 | 163 | 1 | 7 |
| Window stile 45 | 0 | 38 | 46 | 1 | 0 |
| Bath partition return | 1 | 1 | 0 | 44 | 3 |
| Door leaf, middle | 2 | 219 | 0 | 8 | 179 |
| Door leaf, high | 4 | 219 | 5 | 3 | 135 |

- A constant-emission bake is the coverage control: temporarily replace material outputs with constant emission (linear RGB .5), bake `EMIT` at the same UVs and resolution, save without denoising, then probe the face. This still read 0–3 at the failed stile-3 and bath-return stations, but ~201 on the other stiles and door. Failure therefore precedes scene lighting on some faces, not all. Stile 3's sampled disconnected triangle was ~0.76 texel wide. The bath station was <0.25 texel from a triangle edge. Reconnecting coplanar triangles (within each source mesh) recovered both samples, but did not fix the door or remaining stiles. A 5 mm offset was only a diagnostic, not a justification to move plan geometry.
- Other stiles have naturally dark source paint; nonzero light-only results are not missing samples. The door returns white in the albedo pass and responds strongly to an actual light in the otherwise dark space. Neither outcome is explained by the same missing-coverage mechanism. For the traced samples, source and baked face normals matched. Forcing flat shading or changing the Smart Project angle from 72° to 60° did not fix the group.
- Matched Chromium baseline: 110 views, 27 rooms, 4 unexplained tracks and 204 geometry-edge candidates. Seven fixed matched views: 3 unexplained baseline → 11 with blanket triangle reconnection. Reject the trial. The full trial scan could not initialize its second editor context during concurrent app edits; there is no 110-view after count. WebKit launch timed out before any frame timings; no iPad-size median. No bake or app changes shipped.
