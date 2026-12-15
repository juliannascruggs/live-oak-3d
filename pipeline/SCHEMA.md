# Shared schema (all units: feet; plan coordinates x east, y north; z up from first-floor finished floor)

## house.json (from parse_plan.py)
{
  "source": "...dxf", "units_per_ft": 12,
  "floors": [ { "level": 0, "z": 0, "ceiling": 10.0, "outline": [[x,y],...],
     "walls":   [ {"id":"w12","a":[x,y],"b":[x,y],"t":0.42,"exterior":bool,"src":"dxf:5B9,5BA"} ],
     "openings":[ {"id":"o3","wall":"w12","kind":"door|window|slider|opening","at":ft_from_a,"width":ft,
                   "hinge":"a|b|null","swing":"in|out|left|right|null","sill":ft|null,"head":ft|null,"src":"..."} ],
     "stairs":  [ {"id":"s1","poly":[[x,y]..],"run_dir":[dx,dy],"treads":n,"up_to":1,"src":"..."} ],
     "fixtures":[ {"id":"f1","kind":"toilet|tub|shower|vanity|sink|range|fridge|washer|dryer|fireplace|closet|island|counter|desk|skylight|builtin","poly":[[x,y]..],"rot":deg,"src":"..."} ],
     "rooms":   [ {"id":"r1","name":"bedroom|bath|powder|kitchen|living|closet|laundry|hall|stair|carport|other","poly":[[x,y]..],"src":"..."} ] } ],
  "carport": {"poly":[[x,y]..],"z":-2.0,"posts":[[x,y]..],"walls":[...]} | null
}
Upper floor coordinates use the ground-floor origin. Permit `registration_src` identifies stair-local alignment; it is not an independent facade registration check.

A registered permit stair (straight or return) has `risers`, `up_to`, and `flights` (`poly`, unit `run_dir`, `steps` counting the two end risers, and `base_step` measured from the departure floor). `landings` give a `poly` and riser station `step` (including split landings). The destination floor records the actual aperture in `stair_openings`. Room polygons can have interior `holes` that must not render as walkable floor. `boundary_status` identifies provisional room boundaries recovered from discontinuous wall ink; it does not establish a doorway.

Permit `labeled_spaces` counts individual extracted label anchors separately from `rooms`. A ledger entry records `room_id` or null and `status` (`assigned`, `shared face`, `unassigned`). `uncounted_floor_faces` still supply floor support but are not room targets. `local_steps` contains sourced tread/threshold polygons and their `rise` relative to the story datum, without opening the next story. A raised room and its associated doorway use `floor_offset` in feet. A measured porch swing can specify `open_angle_deg` and `threshold_extension_ft` between its two verified floor approaches.

For private scan/outlined previews, `floor_coverage` compares floor meshes against the provisional clear interior in the page frame, not against an independent as-built trace. `circulation_traces` are separately sourced floor-only repairs, not a change to `outline` or `rooms`. `floor_voids` are explicitly supplied, sourced no-floor polygons; missing evidence is not proof that an upper slab has no stair or double-height void.

An interior wall with a reviewed stair-over-wall crossing may carry `under_stair: [{start, end, top, src}]` (one span currently compiled). Stations are feet from endpoint `a`; `top` is feet above the wall's floor. Only that span changes in the render and collision solid; the source wall footprint and room polygons stay unchanged. A tread-derived top with an assumed construction allowance is provisional, not a measured soffit.

## facades.json (from read_photos.py)
{ "sides": { "north|south|east|west": { "floors": { "0": {"zones":[{"material":"stucco_white|cmu_gray|wood_black|wood_light|glass|metal_black","from":0..1,"to":0..1,"src":"photo:img6#left"}],
                                               "openings_seen": n, "sconces": n },
                                          "1": {...} },
                            "ledges":[{"z":ft,"depth":ft,"from":0..1,"to":0..1,"src":"..."}],
                            "projections":[{"kind":"fireplace|bay","from":0..1,"to":0..1,"depth":ft,"floor":0,"material":"..","src":".."}] } },
  "interior": [ {"photo":"..","room":"kitchen","hints":["island parallel to back counter, ~4ft away", ...]} ],
  "orientation": {"street_front":"north|...","notes":".."} }
`from`/`to` are fractions along the side, left→right as seen from outside. Alternatively, a reviewed zone can carry `wallMarks` and its corroborating `photos`; the builder applies it only to the exterior run containing those marks, not to the entire side.

`fixture_evidence.json` supplies reviewed observations by floor and stable ID. `marks` names DXF lines bounding the feature; `boundsDxf` is a reviewed native-drawing rectangle when the fixture is not drawn. Use `nonstructuralMarks` only for identified enclosure or fit-out marks that must not participate in structural parsing. Cite the source and label estimated dimensions as provisional. Fixture output can carry `mount: "ceiling"`, `height` and `base` (feet above the finished floor for floor-mounted items). A ceiling-mounted skylight record represents the visible fixture, not a surveyed roof cut.

## site.json (from read_site.py)
{ "lot":[[x,y]..], "driveway":[[x,y]..], "walks":[[[x,y]..]], "neighbors":[{"poly":[[x,y]..],"height":ft,"src":".."}],
  "trees":[{"at":[x,y],"r":ft,"h":ft,"lot":"own|neighbor","src":".."}], "poles":[[x,y]..], "wires":[[i,j]..], "fences":[{"line":[[x,y]..],"kind":"..","src":".."}],
  "ground":"gravel_orange|grass|..." }

## Rule: every object has "src". build.js refuses objects without src (R1).

## Exterior geometry evidence

- `opening_height_picks.json`: calibrated elevation views with FF rows and spacing, and ordered facade runs of stable opening IDs and `[x, sillRow, headRow]` picks. Generate `opening_heights.json` with `uv run python pipeline/elevation_openings.py`, then regenerate the editor plan. Missing picks remain provisional datums, not permit-verified heights.
- An approach record locates the entry by stable opening ID and wall, names the arrival paving anchor, and supplies the footprint width, landing span, tread/riser constraints, grade datum citation and two or more photo IDs. The current orthogonal site adapter lives in `app/site-data.js`; it does not infer approaches from an unregistered photo alone.
