"""Compile registered, separately elevation-anchored vector roof assemblies.

The reviewed schedule names source faces and worked elevation picks, not meshes.
Plan gradients are expressed in PDF coordinates (y down). All heights are feet.
"""
from math import dist

from shapely import constrained_delaunay_triangles
from shapely.affinity import affine_transform
from shapely.geometry import Polygon
from shapely.ops import unary_union

from auto_permit_roof import (floor_frame, loops, plan_skylights, ppf,
                              register_roof, roof_cells, segments, text_rows)
from permit_roof import check_shell, height

HERNDON = '87f2a3731e79f2dbb1be1365c3aedae0b95c563121b6a0aa94947c4d8afc29c7'
# (level, source paths, elevation page, floor datum path, eave y, peak y).
# p7 north / p8 west at 1/4 inch per foot. Eaves are the roof skin,
# not fascia bottoms or dashed zoning lines. The west view projects the
# plan's PDF-y axis (e.g. main hip 641.2..1238.28 -> 1111..1710).
HERNDON_TIERS = (
    (1, (39,40,41,42), 7, 48822, 1042.0, 942.5),
    (0, (43,44,45,46), 8, 109, 1207.0, 1132.0),
    (0, (47,48,49), 8, 109, 1234.5, 1195.65),
    (0, (60,61,62), 8, 109, 1218.5, 1138.5),
)
# The left hip has a curved clipped eave. Its west profile is cropped by a
# second lower volume; plane 44's outer station is taken from the east
# view's same 4:12 profile, and its west crest is the independent control.
# Face 43 continues face 46; path 49 is the small trim strip along the hip.
HERNDON_UNMARKED = {43:(0,1/3),49:(-3.5/12,0)}
HERNDON_PLANE_STATIONS = {43:580.56, 45:1098.16, 49:1789.80}


def compile_stepped(doc, house, *, tiers, unmarked, roof_page, floor_page, plane_stations=None):
    from roof_compile import roof_closures

    page = doc[roof_page-1]
    rows, paths = list(text_rows(page)), page.get_drawings()
    scale = ppf(rows)
    cells = roof_cells(page, rows, scale, paths)
    cells = {p:(poly,g,p,a) for poly,g,p,a in cells}
    for path, gradient in unmarked.items():
        parts = loops(next(p for p in paths if p['seqno'] == path))
        if len(parts)!=1 or path in cells:
            raise ValueError(f'Unexpected reviewed roof path {path}')
        cells[path] = (parts[0],gradient,path,[])
    # Remove only drafting slivers between independently quantized vector
    # boundaries; never accept a substantive overlapping face.
    prior = Polygon()
    for path, (poly, grad, _, arrows) in cells.items():
        overlap = poly.intersection(prior)
        if not overlap.is_empty and not poly.boundary.buffer(.06).covers(overlap):
            raise ValueError(f'Overlapping roof plan face {path}')
        poly = poly.difference(prior)
        if poly.geom_type != 'Polygon':
            raise ValueError(f'Disconnected roof plan face {path}')
        cells[path] = poly, grad, path, arrows
        prior = prior.union(poly)
    floors = house['floors']
    selected, = [s['level'] for s in house['scale_log'] if s['page']==floor_page and s.get('ok')]
    floor = next(f for f in floors if f['level']==selected)
    if any(not f.get('registration_src') or not f.get('datum_src') for f in floors[1:]):
        raise ValueError('Stepped roof needs independently registered floor datums')
    n, fscale, origin = floor_frame(doc,house,floor)
    if n != floor_page:
        raise ValueError('Unexpected floor sheet for roof registration')
    xy, reg = register_roof(list(cells.values()),origin,fscale,scale,paths,doc[n-1].get_drawings())
    glazing = plan_skylights(list(cells.values()),rows)
    glass_by_path = {k:glazing.get(i,[]) for i,k in enumerate(cells)}
    tx,ty = xy((0,0))
    xform = (1/scale,0,0,-1/scale,tx,ty)
    facets, owners, audit, coverage = [], [], [], []
    seen = set()
    for tier,(level,ids,pn,datum_path,eave_y,peak_y) in enumerate(tiers):
        source_page = doc[pn-1]
        drawing = next(d for d in source_page.get_drawings() if d['seqno']==datum_path)
        (a,b), = segments(drawing)
        if abs(a[1]-b[1])>.01:
            raise ValueError('Expected horizontal FFE datum in elevation')
        escale = ppf([(t,r) for t,r in text_rows(source_page) if '1/4' in t])
        ffe = floors[0]['z']
        eave = ffe+(a[1]-eave_y)/escale
        peak = ffe+(a[1]-peak_y)/escale
        group = unary_union([cells[i][0] for i in ids])
        if group.is_empty:
            raise ValueError('Empty roof assembly')
        # Axis-aligned hips and sheds at a common eave. Derive each plane
        # from the drawn outer station; use a separate elevation crest check.
        planes = {}
        for path in ids:
            if path in seen:
                raise ValueError(f'Roof path {path} assigned twice')
            seen.add(path)
            poly,(gx,gy),_,arrows = cells[path]
            x0,y0,x1,y1 = poly.bounds
            station = gx*(x0 if gx>=0 else x1)+gy*(y0 if gy>=0 else y1)
            if path in (plane_stations or {}):
                station = (gx or gy)*plane_stations[path]
            source = f'pdf:p{roof_page}:roof face {path}; pdf:p{pn}:elevation, FFE path {datum_path}, eave ordinate {eave_y}'
            if arrows:
                source += f'; roof slope arrows {arrows}'
            else:
                source += '; continuation of neighboring roof plane at drawn edge'
            eq = (gx/scale,gy/scale,eave-station/scale)
            planes[path] = eq
            for material, shapes in [('roof',constrained_delaunay_triangles(poly).geoms if poly.interiors else [poly]),
                                     ('glass',glass_by_path[path])]:
                for shape in shapes:
                    coverage.append(affine_transform(shape,xform))
                    vertices = [(*xy(p),round(height(eq,p),7)) for p in list(shape.exterior.coords)[:-1]]
                    facets.append(dict(name='Permit skylight' if material=='glass' else 'Permit roof face',
                                       src=source, pitch=dist((gx,gy),(0,0)), material=material,
                                       vertices=vertices, wall_level=level))
                    owners.append(tier)
        modeled_peak = max(height(planes[i],p) for i in ids for p in cells[i][0].exterior.coords)
        if abs(modeled_peak-peak)>.25:
            raise ValueError(f'Roof assembly {ids} misses elevation peak by {abs(modeled_peak-peak)*12:.2f} in')
        audit.append(dict(faces=ids, eave_ft=eave-ffe, peak_ft=modeled_peak-ffe,
                          elevation_peak_ft=peak-ffe, deviation_in=round(abs(modeled_peak-peak)*12,2)))
    if seen != cells.keys():
        raise ValueError('Unattributed roof faces')
    # Close stepped transitions only between independently identified
    # assemblies. A height disagreement within a group is still a defect.
    transitions, steps = roof_closures(facets,owners,[])
    walls = list(transitions)
    for floor in floors:
        skins = [f for f in facets if f['wall_level']==floor['level']]
        returns,_ = roof_closures(skins,[0]*len(skins),[floor],split_wall_runs=True)
        walls.extend(returns)
    outline = unary_union(coverage)
    errors = check_shell(outline,facets,walls,step_seams=steps)
    rooms_missing = []
    for floor in floors:
        rooms = unary_union([Polygon(r['poly'],r.get('holes',[])).buffer(0) for r in floor['rooms']
                             if r.get('labels') and not all(s.startswith(('PORCH','DECK','BALCONY')) for s in r['labels'])])
        rooms_missing.append(round(rooms.difference(outline.buffer(1/12)).area,3))
    if any(a>.25 for a in rooms_missing):
        errors.append(f'Uncovered named enclosed faces: {rooms_missing} sq ft')
    return dict(facets=facets if not errors else [], walls=walls if not errors else [], members=[],areas=[],
                method='reviewed stepped permit', errors=errors,
                limitations=['Local permit shell; verify remaining wall openings with exterior sightlines'],
                audit=dict(registration=reg, assemblies=audit, uncovered_room_sqft=rooms_missing))


def choose_ridge(pitched_ft, architectural, zoning, ffe):
    """Prefer the labeled architectural profile only when its pitch corroborates it."""
    relative = architectural-ffe
    residual = abs(relative-pitched_ft)*12
    if residual > 3:
        raise ValueError('Architectural ridge is not corroborated by the pitched roof')
    return dict(architectural_src='A3.1 p7 south elevation', zoning_src='A3.3 p9 north/south tent elevations',
                datum_src='A3.1/A3.3 Level 1 603 ft', architectural_relative_ft=relative,
                zoning_relative_ft=zoning-ffe, geometry_relative_ft=pitched_ft,
                pitch_profile_residual_in=round(residual,3),
                tent_label_conflict_in=round(abs(architectural-zoning)*12,3), field_verified=False)


def detached_pairs(floor, roof_outline, reviewed_ids):
    """Only suppress reviewed, unsheltered unhosted plan-line pairs."""
    from shapely.geometry import LineString
    hosted = {o['wall'] for o in floor.get('openings', [])}
    return sorted(w['id'] for w in floor['walls'] if w['id'] in reviewed_ids
                  and w['id'] not in hosted and w['src'].endswith(':pairs')
                  and LineString([w['a'], w['b']]).distance(roof_outline) > w['t']/2+.08)


def apply_wall_exclusions(floor, roof):
    ids = set(roof.get('wall_exclusions', {}).get(floor['level'], ()))
    for wall in floor['walls']:
        if wall['id'] in ids:
            wall['preview_excluded'] = True
    return sorted(ids)


def compile_herndon(doc,house):
    out = compile_stepped(doc,house,tiers=HERNDON_TIERS,unmarked=HERNDON_UNMARKED,
                          roof_page=6,floor_page=5,plane_stations=HERNDON_PLANE_STATIONS)
    if not out['errors']:
        from roof_compile import registered_area, story_band
        diagram, = loops(next(d for d in doc[1].get_drawings() if d['seqno']==1632))
        lower, upper = house['floors']
        src = 'pdf:p2:second-floor area diagram path 1632; pdf:p7,p8:plate and floor datums'
        perimeter, audit = registered_area(dict(outline=[(x/2,y/2) for x,y in diagram.exterior.coords]), upper)
        # Start at the modeled lower wall top to close the entire visual
        # gap to the independently sourced upper finished floor.
        out['story_bands'] = [dict(story_band(lower, upper, perimeter, src),
            wall_envelope=dict(poly=list(perimeter.exterior.coords)[:-1],src=src))]
        out['audit']['upper_perimeter'] = {**audit, 'area_sqft': round(perimeter.area,2)}
        from permit_eaves import finish_eaves
        # The upper area diagram excludes balcony/deck ink. At grade the
        # intersection is a provisional soffit return limit only; it is not
        # independent wall evidence and must not be used to remove walls.
        roof_outline = unary_union([Polygon([p[:2] for p in f['vertices']]) for f in out['facets']])
        ground = roof_outline.intersection(Polygon(lower['outline']).buffer(0))
        envelopes = {1:perimeter}
        out['envelopes'] = {level:shape.__geo_interface__ for level,shape in envelopes.items()}
        # Object-ID picks on the p4 preview resolve to paired site/landscape
        # ink outside all roof shadows, not the drawn carport bearing line.
        out['wall_exclusions'] = {0: detached_pairs(lower, roof_outline,
            {'w0_252','w0_259','w0_286','w0_301','w0_302','w0_308',
             'w0_348','w0_349','w0_351','w0_353','w0_354','w0_355','w0_358','w0_359'})}
        fascia, soffits = finish_eaves(out['facets'], {0:ground, **envelopes}, 5.5/12,
            'A2.3 p6 outside roof line; A3.1/A3.2 pp7–8 drawn eave edges; nominal 5.5 in finish depth')
        from permit_envelope import facade_skin, trim_skin
        from shapely.geometry.polygon import orient
        upper_skins = [f for f in out['facets'] if f['wall_level']==1]
        out['walls'].extend(trim_skin(facade_skin(list(orient(perimeter).exterior.coords), upper,
            max(v[2] for f in upper_skins for v in f['vertices']), src), upper_skins, require_roof=True))
        out['walls'].extend(fascia)
        out['details'] = soffits
        # Keep already-supported eaves and soffits intact when closing small
        # internal cracks in the roof skin.
        from roof_seam_finish import seam_infill
        out['facets'].extend(seam_infill(out['facets']))
        # P4's carport paving fill is independent of the roof outline. The
        # adjacent slab detail gives its top 1 3/8 in below the entry FFE.
        _, scale, (x, y) = floor_frame(doc, house, lower)
        fill = next(p for p in doc[3].get_drawings() if p['seqno'] == 527)
        transform = [1/scale,0,0,-1/scale,-x/scale,y/scale]
        shapes = [affine_transform(p, transform) for p in loops(fill)]
        slab = max(shapes, key=lambda p: p.area)
        if not 395 < slab.area < 397 or slab.difference(roof_outline.buffer(.02)).area > .02:
            raise ValueError('Drawn carport slab does not match the registered carport roof')
        out['exterior_slabs'] = [dict(name='Carport slab', level=0,
            poly=list(slab.exterior.coords)[:-1], holes=[list(r.coords)[:-1] for r in slab.interiors],
            top=lower['z']-1.375/12, depth=.4,
            src='pdf:p4:carport hardscape path 527 and garage/home slab datum detail')]
        from shapely.geometry import box
        from permit_roof import plane
        top = out['exterior_slabs'][0]['top']
        posts = [p for p in shapes if .07 < p.area < .10 and box(*p.bounds).symmetric_difference(p).area < .001
                 and p.boundary.difference(slab.boundary.buffer(.001)).length < .002]
        # These loops are knockouts in the paving fill; the columns occupy
        # them, with their bases flush with the top of the adjacent slab.
        if len(posts) != 4:
            raise ValueError('P4 carport post footprints do not match the four east elevation posts')
        for post in posts:
            a, b, c, d = post.bounds
            # Require the complete post bearing area, not just its centroid.
            hosts = [f for f in out['facets'] if f['wall_level']==0
                     and Polygon([p[:2] for p in f['vertices']]).covers(post)]
            if len(hosts) != 1:
                raise ValueError('Carport post does not meet a unique roof plane')
            host, = hosts
            eq = plane(host['vertices'])
            p, q = (a,(b+d)/2), (c,(b+d)/2)
            out['members'].append(dict(name='Carport post', width=d-b, material='metal_black',
                src='pdf:p4:carport post footprints path 527 and east elevation; '+host['src'],
                vertices=[(*p,top),(*q,top),(*q,height(eq,q)-host.get('thickness',0)),
                          (*p,height(eq,p)-host.get('thickness',0))]))
        out['audit']['eave_finish'] = dict(fascia=len(fascia), soffits=len(soffits), depth_in=5.5)
        out['audit']['ridge_decision'] = choose_ridge(
            out['audit']['assemblies'][0]['peak_ft'], 628+7.625/12, 627+11/12, 603)
        out['limitations'].append('Main ridge uses A3.1 architectural callout and corroborating pitched profile; A3.3 zoning label conflicts; field verification required')
    return out
