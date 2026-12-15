"""Assemble separately registered building stacks into the shared editor frame."""
from copy import deepcopy
from math import atan2, degrees

from scene_registration import terrain_perimeter


def combine_buildings(houses, checks, topo, site):
    floors, foundations, inventory = [], [], []
    sources = {row['name']: row for row in site['structures']}
    origin = topo['terrain']['origin_elevation_ft']
    for name, house in houses.items():
        check = checks[name]
        row = sources[check['site_label']]
        grade = check['terrain_grade']
        if grade.get('below_grade') or not (grade.get('estimated') or grade.get('datum_verified')):
            raise ValueError(f'{name}: floor is not supported by terrain evidence')
        o, x, y = check['horizontal']['floor_frame_to_local']
        u, v = [x[i]-o[i] for i in (0, 1)], [y[i]-o[i] for i in (0, 1)]

        def xy(p):
            return [o[i]+p[0]*u[i]+p[1]*v[i] for i in (0, 1)]

        base = grade['floor_elevation_ft']-origin
        footprint = row['footprint']
        citation = site.get('benchmark_navd88') if grade['datum_verified'] else row['src']+': permit clearance on LiDAR'
        foundations.append(dict(building=name, perimeter=[[x,y,z-origin] for x,y,z in terrain_perimeter(topo['terrain'],footprint)],
                                top_ft=base, src=citation+' + '+topo['terrain']['src']))
        stack = deepcopy(house['floors'])
        offset = len(floors)
        shift = base-stack[0]['z']
        for f in stack:
            f.update(building=name, story=f['level'], level=offset+f['level'], z=f['z']+shift)
            for key in ('outline','exterior_outline'):
                if key in f:
                    f[key] = [xy(p) for p in f[key]]
            for w in f['walls']:
                w['a'], w['b'] = xy(w['a']), xy(w['b'])
            for key in ('rooms','fixtures','stairs','local_steps','stair_openings','preview_cap_faces','uncounted_floor_faces'):
                for item in f.get(key, []):
                    for part in (item, *item.get('flights', []), *item.get('landings', [])):
                        if 'poly' in part:
                            part['poly'] = [xy(p) for p in part['poly']]
                        if support := part.get('exterior_support'):
                            support['poly'] = [xy(p) for p in support['poly']]
                        if 'holes' in part:
                            part['holes'] = [[xy(p) for p in ring] for ring in part['holes']]
                        if 'run_dir' in part and part['run_dir']:
                            end = xy(part['run_dir'])
                            part['run_dir'] = [end[i]-o[i] for i in (0, 1)]
                        if 'rot' in part:
                            part['rot'] += degrees(atan2(u[1], u[0]))
                    if 'up_to' in item:
                        item['up_to'] += offset
            for key in ('labels','labeled_spaces','room_size_checks'):
                for item in f.get(key, []):
                    if 'at' in item:
                        item['at'] = xy(item['at'])
        stack[0]['datum_src'] = citation
        inventory.append(dict(name=name, site_label=row['name'], floors=[f['level'] for f in stack]))
        floors.extend(stack)
    return dict(status='preview', reason='Multi-building permit preview; roof assemblies and full walk not verified',
                foundations=foundations, foundation_status='Separate terrain-contact envelope per building; not structural footings',
                house=dict(source=site['attachment'], floors=floors, buildings=inventory,
                           permit_source=dict(sha256=site['permit_sha256'],permit_number=site['permit_number'])))
