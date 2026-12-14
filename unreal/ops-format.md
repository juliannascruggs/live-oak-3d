# Web surface edits → Unreal handoff

Design JSON remains `version: 1`. `surfaceOps` is optional for older saves and defaults to `[]`. It is an ordered list of active edits; Undo removes the latest transaction from the list, Redo restores it. Undo history itself is session-local. Operations are scoped to the design's `house` key.

Every operation has an `id` (unique within the design), `kind`, and `target` (a stable ID, never a Three.js UUID). Room floors use `floor:room:<zero-based-level>:<room-id>`, placed objects use `object:<object-id>`, added geometry uses `added:<add-operation-id>`, and catalog meshes use a hash of story, source identifiers/name and source-local placement. The selection UI may append `/east`, `/top`, etc. to wall IDs to identify a picked side. Geometry edits currently act on the underlying wall section; the selection face is not part of the persisted target. Source mesh IDs are reproducible for the same source geometry, not a migration contract across changed drawings or model revisions.

| `kind` | Extra fields | Replay |
|---|---|---|
| `add` | `shape`: `box`, `wall`, `shelf`, `island`, or `built-in`; `size: [width, depth, height]` in inches; `at: [x,y,z]` bottom-center in scene feet; `yaw` in radians about +Y; `level` zero-based | Create the new solid under `added:<id>`. `target` records its placement anchor. |
| `delete` | none | Omit target geometry. |
| `opening` | `station` in signed wall-local X feet from section origin; `w`, `h` in inches | Cut a floor-level aperture with jamb-side solids and a header. |
| `split` | none | Divide the simple wall section at its midpoint. |
| `extend` | `axis`: `width` or `height`; `amount` in inches | Widen around center or extend upward from the original base. |
| `move` | `delta: [dx,dy,dz]` in inches | Translate added geometry or supported placed objects in scene axes. |
| `finish` | `finish`: key in the editor's material palette | Update finish on target. |
| `label` | `label`: user text, up to 120 characters | Store semantic label and apply supported concept preset. |

Direct editor changes use the optional `directEdits` list. `move` stores world-space `delta` in inches; `delete` removes the modeled object; `face` stores a mesh `part`, local plane `normal`, topology vertex and triangle indices, and an outward signed `amount` in inches. Design Studio replays the active list before the GLB is exported; Unreal receives the resulting mesh, not a second application of the edits. Direct IDs are stable within the same source model and topology. The browser backup also carries `history.entries` and `history.cursor`; this UI timeline is intentionally not sent in the Unreal ZIP.

Scene axes are Three.js Y-up; retain existing GLB/Interchange conversion, don't apply a second scale or axis conversion. The Unreal ZIP carries a complete edited `design.glb` (meters), `design.json`, and, when present, `app/data/labels.jsonl` (one training example per active labeling operation, with house, surface ID, source, story and preset). The GLB has `extras.surfaceId` and `extras.semanticLabel` where applicable. For idempotent imports, replace the managed scene for the house from a complete snapshot; don't add the same delta to an already edited scene. A connected Unreal sync consumer and Unreal screenshot verification are separate from this export contract.
