"""Independent footprint, story-height and site-datum checks for each building."""
from collections import defaultdict
from itertools import combinations
from shapely.geometry import Polygon

from auto_permit_roof import printed_scales, segments, text_rows
from floor_viewports import plate_stack
from scene_registration import assign_footprints, fit_floor_walls, terrain_floor


def measured_plate_stack(doc, pages):
    """Read repeated elevation dimension chains with actual slash terminators.

    The three successive spans must form a lower wall, floor assembly, and
    upper wall. Compare two attributed sheets; extra distinct stacks abstain.
    """
    if written := plate_stack(doc, pages):
        return written
    stacks = defaultdict(set)
    for n in pages:
        page = doc[n-1]
        scales = printed_scales([(t, r) for t, r in text_rows(page) if 'ON 11 X 17' not in t])
        if len(scales) != 1:
            continue
        ppf, = scales
        vertical, ticks, witnesses = [], [], []
        for draw in page.get_drawings():
            if 's' not in draw['type'] or draw.get('dashes') not in ('[] 0', None, ''):
                continue
            for a, b in segments(draw):
                dx, dy = abs(a[0]-b[0]), abs(a[1]-b[1])
                if dx < .01*ppf and .5*ppf < dy < 14*ppf:
                    vertical.append((a[0], *sorted((a[1], b[1]))))
                if .13*ppf <= dx <= .48*ppf and .95 <= dy/dx <= 1.05:
                    ticks.append(((a[0]+b[0])/2, (a[1]+b[1])/2))
                if dy < .01*ppf and dx >= .8*ppf:
                    witnesses.append((min(a[0],b[0]), max(a[0],b[0]), a[1]))
        by_x = defaultdict(set)
        for x,y in ticks:
            if any(lo-.02*ppf <= x <= hi+.02*ppf and abs(v-y)<.02*ppf for lo,hi,v in witnesses):
                by_x[round(x/.25)].add(round(y,2))
        for key, marks in by_x.items():
            if not 4 <= len(marks) <= 15:
                continue
            for high, mid, plate, low in combinations(sorted(marks),4):
                spans = [(plate, low), (mid, plate), (high, mid)]
                dims = tuple(round((b-a)/ppf*12) for a,b in spans)
                if not (96<=dims[0]<=156 and 9<=dims[1]<=24 and 84<=dims[2]<=144):
                    continue
                if any(abs((b-a)/ppf*12-d)>.16 for (a,b),d in zip(spans,dims)):
                    continue
                if all(any(abs(x-key*.25)<.35 and abs(lo-a)<.16*ppf and abs(hi-b)<.16*ppf
                           for x,lo,hi in vertical) for a,b in spans):
                    stacks[dims].add(n)
    if len(stacks)==1:
        (dims, confirmed), = stacks.items()
        if len(confirmed)>=2:
            return (*(v/12 for v in dims), 'pdf:'+','.join(f'p{n}' for n in sorted(confirmed))+
                    ': repeated slash-terminated elevation dimension chain')
    return None


def audit_buildings(houses, structures, topo, site):
    """Associate footprints independently of sheet order; do not promote partial grading."""
    targets = {row['name']: Polygon(row['footprint']) for row in structures}
    rows = {row['name']: row for row in structures}
    checks = {}
    assignments = {}
    assignment_error = None
    try:
        assignments = assign_footprints({n: [Polygon(h['floors'][0]['outline'])] for n,h in houses.items()}, targets)
    except ValueError as exc:
        assignment_error = str(exc)
    for name, house in houses.items():
        ground = house['floors'][0]
        strict = assignments.get(name)
        label = strict['site'] if strict else name
        row = rows[label]
        target = targets[label]
        check = checks[name] = dict(site_label=label, permit_floor_elevation_ft=row.get('ground_ffe_ft'),
                                    site_footprint_sqft=round(target.area,2),
                                    floor_outline_sqft=round(Polygon(ground['outline']).area,2),
                                    floor_pages=house['scale_log'],
                                    stories=[dict(level=f['level'], relative_floor_ft=f['z'] if not f['level'] or f.get('datum_src') else None,
                                        floor_datum_src=f.get('datum_src'), ceiling_ft=f['ceiling'] if f.get('ceiling_src') else None,
                                        ceiling_src=f.get('ceiling_src'), registration_src=f.get('registration_src'),
                                        unassigned_labels=f.get('unassigned_label_count')) for f in house['floors']])
        if strict:
            check['horizontal'] = {k:v for k,v in strict.items() if k!='transform'}
            check['horizontal']['status']='rigid outline matched'
            check['horizontal']['floor_frame_to_local']=[strict['transform'](p) for p in ((0,0),(1,0),(0,1))]
        else:
            try:
                transform, audit = fit_floor_walls(ground['walls'], target)
                outline = Polygon([transform(p) for p in ground['outline']])
                check['horizontal'] = dict(status='labeled wall-fit diagnostic only', **audit,
                    extra_sqft=round(outline.difference(target).area,2), missing_sqft=round(target.difference(outline).area,2))
            except ValueError as exc:
                check['horizontal'] = dict(status='blocked', reason=str(exc))
        ffe = row.get('ground_ffe_ft')
        floor, grade = terrain_floor(topo['terrain'], row['footprint'], ffe, site.get('benchmark_navd88'),
                                     row.get('average_clearance_ft'), row.get('minimum_clearance_ft'))
        check['terrain_grade'] = grade
        if floor is None:
            check['terrain_grade']['reason'] = 'No verified vertical datum or documented relative clearance'
        elif grade['below_grade']:
            check['terrain_grade']['reason'] = 'Finished floor below LiDAR perimeter'
    return checks, assignment_error


def place_buildings(topo, site, out, source):
    """Run the production plan reader for each indexed structure separately."""
    import json
    import pymupdf
    from numbered_floor_sheets import indexed_buildings
    from parse_plan_pdf import main as parse

    result = dict(status='blocked', address=topo['address'], permit_number=site['permit_number'],
                  site_generated_at=site['generated_at'], checks={})
    with pymupdf.open(source) as doc:
        indexed = indexed_buildings(doc, [row['name'] for row in site['structures']])
        result['checks']['indexed_building_sheets'] = indexed
        houses = {}
        failures = {}
        for index, (name, pages) in enumerate(indexed.items(), 1):
            try:
                directory = out/'buildings'/f'plan-{index}'
                stack = measured_plate_stack(doc, pages['elevations'])
                parse(source, directory, pages=pages['floor'], datum_pages=pages['elevations'], story_stack=stack)
                house = json.loads((directory/'house.json').read_text())
                if not house['floors'] or any(not r['ok'] for r in house['scale_log']):
                    raise ValueError('Not all independently attributed floors parsed')
                if any(r['scale_src'].startswith('ASSUMED') for r in house['scale_log']):
                    raise ValueError('Floor plan has no supported scale')
                house['permit_source'] = dict(sha256=site['permit_sha256'], candidate_pages=pages['floor'],
                                              permit_number=site['permit_number'])
                houses[name] = house
            except (ValueError, OSError) as exc:
                failures[name] = str(exc)
    checks, assignment_error = audit_buildings(houses, site['structures'], topo, site)
    result['checks'].update(buildings=checks, footprint_assignment_error=assignment_error, plan_errors=failures)
    reasons = [assignment_error] if assignment_error else []
    if failures:
        reasons.append('One or more building plans could not be reconstructed')
    if any(row['terrain_grade'].get('reason') for row in checks.values()):
        reasons.append('One or more buildings have unresolved terrain placement')
    if any(not story['registration_src'] or not story['floor_datum_src']
           for row in checks.values() for story in row['stories'] if story['level']):
        reasons.append('One or more upper stories lack horizontal or vertical evidence')
    if reasons:
        return {**result, 'reason': '; '.join(reasons)}
    from shared_building_bundle import combine_buildings
    return {**result, **combine_buildings(houses, checks, topo, site)}
