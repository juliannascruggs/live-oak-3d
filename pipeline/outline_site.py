"""Independent horizontal placement from dated Austin building polygons."""
from datetime import date
import json
import re

import pymupdf
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import unary_union

from scene_registration import dimension_scale_control, fit_footprint

# The City describes its source only as early 2023. Use the earliest possible
# capture date, not the publication or most recent service edit date.
CITY_CAPTURE_EARLIEST = date(2023, 1, 1)


def capture_after_permit(permit, capture):
    try:
        milestones = [date.fromisoformat(permit['applied_date'][:10])]
        issued = (permit.get('building_permit') or {}).get('issue_date')
        if issued:
            milestones.append(date.fromisoformat(issued[:10]))
        return capture > max(milestones)
    except (KeyError, TypeError, ValueError):
        return False


def minimum_floor_clearance(pages):
    pattern = re.compile(r'\bFINISHED FLOOR (?:ELEVATION )?SHALL BE (?:A )?MINIMUM OF (\d+(?:\.\d+)?)\s*["″]\s+ABOVE FINISHED GRADE\b', re.I)
    hits = [(float(v)/12,n) for n,text in pages for v in pattern.findall(' '.join(text.split()))]
    values = {v for v,_ in hits}
    if len(values)==1 and 0 < hits[0][0] <= 3:
        return hits[0][0], sorted({n for _,n in hits})
    return None


def match_outline(outline, front, features, lot, frontage):
    road = unary_union([LineString(line) for line in (frontage or {}).get('paths', []) if len(line)>=2])
    if road.is_empty or front is None:
        raise ValueError('No independent street-facing floor-plan control')
    lot = Polygon(lot)
    source = Polygon(outline)
    matches = []
    geometry_matches = 0
    for feature_id, target in features:
        if (target.geom_type != 'Polygon' or not target.is_valid or target.interiors
                or target.area < 30 or not lot.covers(target)):
            continue
        try:
            transform, error = fit_footprint(outline, target, precise=True)
        except ValueError as exc:
            if 'ambiguous' in str(exc):
                raise ValueError(f'City footprint {feature_id} admits ambiguous rotations') from exc
            continue
        mapped = Polygon([transform(p) for p in outline])
        if not lot.covers(mapped):
            continue
        geometry_matches += 1
        # Front label is not used at all to derive the rigid transform.
        center = mapped.centroid
        street = road.interpolate(road.project(center))
        marker = Point(transform(front))
        axis = (street.x-center.x, street.y-center.y)
        offset = (marker.x-center.x, marker.y-center.y)
        if (sum(a*b for a,b in zip(axis,offset)) <= 0
                or road.distance(center)-road.distance(marker) < 3):
            continue
        matches.append((transform, dict(feature_id=feature_id, boundary_max_ft=round(error,4),
                                         overlap_iou=round(mapped.intersection(target).area/mapped.union(target).area,5),
                                         relative_area_error=round(abs(source.area/target.area-1),5),
                                         front_control={'plan_xy':front, 'mapped_xy':list(marker.coords)[0],
                                                        'street_name':frontage.get('name'), 'source':frontage.get('src')})))
    if not matches and geometry_matches:
        raise ValueError('Mapped footprint disagrees with the independent street control')
    if len(matches) != 1:
        raise ValueError(f'Expected one unique city footprint match, found {len(matches)}')
    return matches[0]


def register_outline_site(topo, permit, out):
    from scene_pipeline import GIS, SR, fetch
    from scene_permits import candidates

    report, folder = permit
    selected = report['selected']
    if not capture_after_permit(selected, CITY_CAPTURE_EARLIEST):
        raise ValueError('City building outlines are from early 2023; capture does not postdate the selected permit')
    found = candidates(report, folder)
    if len(found) != 1 or found[0][0]['sha256'] != report.get('sha256'):
        raise ValueError('Outline fallback requires one confirmed, non-revised permit set')
    if (report.get('parser') or {}).get('status') != 'provisional':
        raise ValueError('No current verified vector floor-plan parse for outline fallback')
    row, file = found[0]
    # This fallback cannot independently assign separate floor plans to
    # separate buildings; do not resolve even one unit of a shared permit.
    if str(selected.get('number_of_units')) != '1':
        raise ValueError('Outline fallback requires an explicit single-unit permit')
    house = json.loads((folder/'house.json').read_text())
    if house.get('permit_source',{}).get('sha256') != row['sha256'] or len(house.get('floors',[])) == 0:
        raise ValueError('Floor geometry does not match the confirmed permit attachment')
    ground = house['floors'][0]
    scale = [r for r in house['scale_log'] if r.get('level',0)==0 and r.get('ok')]
    if not scale:
        raise ValueError('No usable ground-floor scale')
    with pymupdf.open(file) as doc:
        for r in scale:
            if not dimension_scale_control(doc[r['page']-1],r['scale_ppf']):
                raise ValueError('Outline fallback needs written floor dimensions on both axes')
        clearance = minimum_floor_clearance((p.number+1,p.get_text()) for p in doc)
    grade = {} if clearance is None else dict(minimum_clearance_ft=clearance[0],
                clearance_src=f'{row["name"]}: finished floor above grade, pages {clearance[1]}')
    labels = [l for l in ground.get('labels',[]) if re.fullmatch(r'FRONT (?:ENTRY|ENTRANCE|PORCH)', l['text'].strip(), re.I)]
    if len(labels)!=1 or not topo.get('frontage'):
        raise ValueError('No unique labeled floor-plan front and mapped street')
    ox,oy = topo['origin_xy']
    from shapely.affinity import translate
    xmin,ymin,xmax,ymax = translate(Polygon(topo['lot']),ox,oy).bounds
    layer = f'{GIS}/PlanimetricsSurvey_1/MapServer/0'
    body, src = fetch(layer+'/query', f='geojson', where='1=1', geometry=f'{xmin},{ymin},{xmax},{ymax}',
                      geometryType='esriGeometryEnvelope', inSR=SR, outSR=SR,
                      spatialRel='esriSpatialRelIntersects', outFields='OBJECTID')
    data = json.loads(body)
    if data.get('error') or data.get('exceededTransferLimit') or data.get('properties',{}).get('exceededTransferLimit') or 'features' not in data:
        raise ValueError('Incomplete City building footprint response')
    # See ArcGIS geoJSON outputSpatialReference behavior: verify the reply
    # declares the requested projected CRS before interpreting numeric feet.
    crs = data.get('crs',{}).get('properties',{}).get('name','')
    if not re.fullmatch(r'(?:EPSG:|urn:ogc:def:crs:EPSG::)2277',crs, re.I):
        raise ValueError('City footprint response lacks the requested State Plane CRS')
    features = [(f['properties']['OBJECTID'],translate(shape(f['geometry']),-ox,-oy))
                for f in data['features'] if f.get('geometry')]
    # Use the parsed exterior envelope intact, including any connected porch
    # or garage already in the envelope. No scale changes or roof tracing.
    transform, audit = match_outline(ground['outline'],labels[0]['at'],features,topo['lot'],topo['frontage'])
    audit.update(source=src, layer=layer, capture_earliest=CITY_CAPTURE_EARLIEST.isoformat(),
                 permit_applied=selected['applied_date'], front_label=labels[0]['text'])
    return dict(status='ready', placement_route='city_building_outline', footprint_fit=audit,
                caveat='Horizontal building registration only. Site sheet, finished floor and foundation are not verified by GIS.',
                structures=[dict(name='City mapped building', footprint=[transform(p) for p in ground['outline']],
                                 src=src, ground_ffe_ft=None, **grade)],
                permit_number=selected['permit_number'], permit_sha256=row['sha256'], city_dir=str(folder),
                topo_generated_at=topo['generated_at'])
