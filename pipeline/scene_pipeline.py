#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pillow", "shapely", "pymupdf", "playwright==1.66.0", "curl-cffi", "numpy"]
# ///
"""Build address terrain, registered permit site and floor plans, in that order."""
import argparse
from datetime import datetime, timezone
from io import BytesIO
import json
import math
from pathlib import Path
import re
import subprocess
from time import perf_counter
from urllib.parse import urlencode

from city_plans import address, normalize, split_address, street_match, write_json

ROOT = Path(__file__).resolve().parents[1]
GIS = 'https://maps.austintexas.gov/arcgis/rest/services/Shared'
LOCATOR = f'{GIS}/Locators/MapServer/0/query'
PARCELS = f'{GIS}/AppraisalDistricts/MapServer/8/query'
DEM = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'
SR = 2277
METERS_PER_US_FOOT = 1200/3937


def scene_dir(value, root=None):
    return (root if root is not None else ROOT / 'build/scenes') / re.sub(r'[^a-z0-9]+', '-', address(value).lower()).strip('-')


def fetch(url, **params):
    url = f'{url}?{urlencode(params)}'
    return subprocess.run(['curl', '-fsS', '--max-time', '35', url], check=True, capture_output=True).stdout, url


def query(url, **params):
    body, citation = fetch(url, f='json', **params)
    data = json.loads(body)
    if data.get('error') or data.get('exceededTransferLimit') or 'features' not in data:
        raise ValueError(f'Incomplete GIS response from {url}: {data.get("error", "feature limit or missing data")}')
    return data['features'], citation


def locate(wanted):
    from shapely.geometry import Point, Polygon

    number, _ = wanted.split(' ', 1)
    if not number.isdecimal():
        raise ValueError('Address number has no exact match in this City address adapter')
    features, src = query(LOCATOR, where=f'ADDRESS={number}', outSR=SR,
                          outFields='PLACE_ID,FULL_STREET_NAME,ADDRESS_WITH_FRACTION,SEGMENT_ID')
    exact = [f for f in features if normalize(f['attributes'].get('FULL_STREET_NAME') or '') == wanted]
    if not exact:
        # Address layer lacks unit IDs; the base street is only usable for terrain.
        base, _ = split_address(wanted)
        exact = [f for f in features if street_match(base, f['attributes'].get('FULL_STREET_NAME') or '')]
    coords = {(f['geometry']['x'], f['geometry']['y']) for f in exact if f.get('geometry')}
    if len(coords) != 1:
        raise ValueError(f'Expected one exact City address point; found {len(coords)}')
    x, y = next(iter(coords))
    lots, lot_src = query(PARCELS, geometry=f'{x},{y}', geometryType='esriGeometryPoint', inSR=SR, outSR=SR,
                          spatialRel='esriSpatialRelIntersects', outFields='PARCEL_NUMBER,APPRAISAL_DISTRICT')
    if len(lots) != 1 or len(lots[0].get('geometry', {}).get('rings', [])) != 1:
        raise ValueError('Parcel is missing, multipart or ambiguous at City address point')
    ring = lots[0]['geometry']['rings'][0]
    polygon = Polygon(ring)
    if not polygon.is_valid or not polygon.contains(Point(x, y)):
        raise ValueError('Invalid parcel or City point not strictly inside it')
    return (x, y), ring[:-1], lots[0]['attributes'], src, lot_src, exact[0]['attributes']


def frontage(attrs, origin):
    segment = attrs.get('SEGMENT_ID')
    if not isinstance(segment, int) or segment <= 0:
        return None
    rows, src = query(f'{GIS}/Locators/MapServer/1/query', where=f'SEGMENT_ID={segment}', outSR=SR,
                      outFields='FULL_STREET_NAME')
    if len(rows) != 1:
        return None
    return {'name':rows[0]['attributes']['FULL_STREET_NAME'], 'src':src,
            'paths':[[[x-origin[0],y-origin[1]] for x,y in path] for path in rows[0]['geometry']['paths']]}


def driveway_evidence(topo):
    """City planimetric paving near the parcel; not evidence of the new build."""
    ox,oy=topo['origin_xy']
    xs,ys=zip(*topo['lot'])
    bounds=(ox+min(xs)-20,oy+min(ys)-20,ox+max(xs)+20,oy+max(ys)+20)
    rows,src=query(f'{GIS}/PlanimetricsSurvey_1/MapServer/1/query',
                   where="FEATURE='Paved Driveway'", geometry=','.join(map(str,bounds)),
                   geometryType='esriGeometryEnvelope', inSR=SR, outSR=SR,
                   spatialRel='esriSpatialRelIntersects', outFields='FEATURE,OBJECTID')
    return dict(rows=rows,src=src)


def terrain_grid(rows, bbox, origin):
    w, h = len(rows[0]), len(rows)
    if min(w, h) < 2 or any(len(r) != w for r in rows):
        raise ValueError('Invalid DEM grid')
    xmin, ymin, xmax, ymax = bbox
    dx, dy = (xmax - xmin)/w, (ymax - ymin)/h
    midpoint = rows[h//2][w//2]
    if any(not math.isfinite(z) or not -500 < z < 3000 for r in rows for z in r):
        raise ValueError('DEM contains NoData or out-of-range elevation')
    vertices = [[round(xmin+(j+.5)*dx-origin[0], 5), round(ymax-(i+.5)*dy-origin[1], 5),
                 round((z-midpoint)/METERS_PER_US_FOOT, 5)] for i, r in enumerate(rows) for j, z in enumerate(r)]
    faces = []
    for i in range(h-1):
        for j in range(w-1):
            a = i*w+j
            faces.extend(([a, a+w, a+1], [a+1, a+w, a+w+1]))
    return dict(vertices=vertices, triangles=faces, grid_size=[w, h], cell_ft=[dx, dy],
                origin_elevation_ft=midpoint/METERS_PER_US_FOOT)


def terrain_size(bbox):
    """Keep the entire crop and native sampling where the mesh budget allows."""
    width, height = bbox[2]-bbox[0], bbox[3]-bbox[1]
    step = max(1/METERS_PER_US_FOOT, math.sqrt(width*height/160000), max(width,height)/8000)
    # The two-pixel minimum on an unusually narrow axis also spends budget.
    w, h = (max(2,min(8000,math.floor(d/step))) for d in (width,height))
    return min(w,160000//h), h


def lidar(ring, origin):
    from PIL import Image
    from shapely.geometry import Polygon, box

    bounds = Polygon(ring).bounds
    # The raster bounds extend 32 feet past the parcel. Report the mesh
    # margin separately because large crops use coarser, center-based samples.
    bbox = tuple(v-32 if i<2 else v+32 for i, v in enumerate(bounds))
    extent = dict(zip(('xmin','ymin','xmax','ymax'), bbox), spatialReference={'wkid':SR})
    tiles, catalog = query(DEM+'/query', inSR=SR, outSR=SR, geometry=json.dumps(extent),
                           geometryType='esriGeometryEnvelope', spatialRel='esriSpatialRelIntersects',
                           where='Category=1 AND LowPS<=1.01', returnGeometry='true',
                           outFields='OBJECTID,Name,title,StartDate,EndDate,VerticalDatum,LowPS,URL')
    choices = []
    for tile in tiles:
        info = tile['attributes']
        rings = tile.get('geometry', {}).get('rings', [])
        if (len(rings) == 1 and Polygon(rings[0]).covers(box(*bbox)) and
            '1988' in (info.get('VerticalDatum') or '') and '/Elevation/1m/Projects/' in (info.get('URL') or '')):
            choices.append(info)
    if not choices:
        raise ValueError('No verified single 1 m 3DEP bare-earth tile covers parcel and margin')
    info = max(choices, key=lambda t: (str(t.get('EndDate') or ''), -t['OBJECTID']))
    w, h = terrain_size(bbox)
    data, src = fetch(DEM+'/exportImage', f='image', bbox=','.join(map(str,bbox)), bboxSR=SR,
                      imageSR=SR, size=f'{w},{h}', format='tiff', pixelType='F32', adjustAspectRatio='false',
                      mosaicRule=json.dumps(dict(mosaicMethod='esriMosaicLockRaster', lockRasterIds=[info['OBJECTID']])))
    from PIL.TiffImagePlugin import TiffImageFile

    with Image.open(BytesIO(data)) as img:
        if not isinstance(img, TiffImageFile) or img.mode != 'F' or img.size != (w,h):
            raise ValueError('Expected floating-point 3DEP GeoTIFF at requested size')
        scale = img.tag_v2.get(33550, ())
        tie = img.tag_v2.get(33922, ())
        keys = img.tag_v2.get(34735, ())
        if len(scale) < 2 or len(tie) < 6 or (3072,0,1,SR) not in list(zip(*(iter(keys),)*4)):
            raise ValueError('3DEP raster missing State Plane georeference')
        actual = (tie[3],tie[4]-scale[1]*h,tie[3]+scale[0]*w,tie[4])
        if any(abs(a-b) > .05 for a,b in zip(actual,bbox)) or tie[:3] != (0.,0.,0.):
            raise ValueError('3DEP raster transform differs from the requested extent')
        pixels = list(img.get_flattened_data())
    mesh = terrain_grid([pixels[i*w:(i+1)*w] for i in range(h)], actual, origin)
    dx,dy = mesh['cell_ft']
    margin = min(bounds[0]-actual[0]-dx/2, bounds[1]-actual[1]-dy/2,
                 actual[2]-bounds[2]-dx/2, actual[3]-bounds[3]-dy/2)
    if margin <= 0:
        raise ValueError('Terrain mesh does not cover the full mapped parcel')
    return {**mesh, 'src':src, 'catalog_src':catalog, 'dataset':info, 'native_resolution_m':1,
            'vertical_datum':'NAVD88', 'raster_input_units':'meters', 'margin_ft':math.floor(margin)}


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def save_stage(value, name, work, root=None):
    out = scene_dir(value,root)
    out.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    try:
        result = work(out)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        result = {'status':'blocked', 'reason':str(exc)}
    result.update(address=address(value), generated_at=stamp(), seconds=round(perf_counter()-started,3))
    write_json(out/f'{name}.json', result)
    return result


def run_topo(address_value, *, root=None):
    def build(_):
        from shapely.geometry import Polygon
        xy, ring, attributes, address_src, lot_src, location = locate(address(address_value))
        mesh = lidar(ring, xy)
        try:
            road = frontage(location, xy)
        except (ValueError, subprocess.SubprocessError):
            road = None
        return dict(status='ready', crs=f'EPSG:{SR}', axes='east,north,up', units='US survey feet',
                    origin_xy=list(xy), lot=[[x-xy[0],y-xy[1]] for x,y in ring], parcel=attributes,
                    lot_area_sqft=round(Polygon(ring).area,2), address_src=address_src, lot_src=lot_src, frontage=road, terrain=mesh)
    return save_stage(address_value, 'topo', build, root)


def prerequisite(out, name, value, states=('ready',)):
    file = out/f'{name}.json'
    data = json.loads(file.read_text()) if file.exists() else {}
    if data.get('status') not in states or data.get('address') != address(value):
        reason = data.get('reason') if data.get('address') == address(value) else None
        raise ValueError(f'{name} must be ready for this address' + (f': {reason}' if reason else ''))
    return data


def run_site_plan(address_value, *, cached=False, root=None):
    def build(out):
        from scene_permits import load_permit, register_site
        topo = prerequisite(out,'topo',address_value)
        permit = load_permit(address_value,out,cached=cached)
        try:
            site = register_site(topo,permit,out)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            site = dict(status='blocked',reason=str(exc))
        if site['status']=='ready':
            return {**site,'placement_route':'permit_site_sheet'}
        from outline_site import register_outline_site
        try:
            fallback = register_outline_site(topo,permit,out)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            return {**site,'outline_fallback':dict(status='blocked',reason=str(exc))}
        return {**fallback,'permit_site':site}
    return save_stage(address_value,'site-plan',build,root)


def run_placement(address_value, *, root=None):
    def build(out):
        from scene_permits import place_floors
        topo = prerequisite(out,'topo',address_value)
        site = prerequisite(out,'site-plan',address_value,('ready','partial'))
        if site['topo_generated_at'] != topo['generated_at']:
            raise ValueError('Terrain changed since site registration; rerun site plan')
        return place_floors(topo,site,out)
    placement = save_stage(address_value,'placement',build,root)
    if placement.get('house'):
        from scene_bundle import editor_bundle
        out = scene_dir(address_value,root)
        bundle = editor_bundle(prerequisite(out,'topo',address_value),prerequisite(out,'site-plan',address_value),placement)
        if bundle:
            (out/'editor').mkdir(exist_ok=True)
            for key,data in bundle.items():
                write_json(out/'editor'/f'{key}.json',data)
    return placement


def run_photo_finishes(address_value, paths, *, root=None, timeout=240):
    """Read an address-scoped local photo set. Failure never blocks a permit model."""
    from tempfile import TemporaryDirectory

    out=scene_dir(address_value,root)
    house=out/'house.json'
    if not house.is_file(): house=out/'editor/house.json'
    target=house.with_name('finishes.json')
    if not house.is_file():
        return dict(status='blocked',reason='No editor house available')
    if not paths:
        return dict(status='no-photos',applied=0)
    model_py=Path.home()/'.hermes/hermes-agent/venv/bin/python3'
    try:
        with TemporaryDirectory(dir=out,prefix='.finish-') as temp:
            attempt=Path(temp)/'read'
            subprocess.run([str(model_py),str(ROOT/'pipeline/photo_finishes.py'),'--house',str(house),
                            '--out',str(attempt),*map(str,paths)],capture_output=True,timeout=timeout)
            report=json.loads((attempt/'receipt.json').read_text())
            finish=json.loads((attempt/'finishes.json').read_text())
            # An incomplete review never replaces a successful result.
            if report['status']=='ready':
                write_json(target,finish)
            return report
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        return dict(status='blocked',reason=type(exc).__name__)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('address')
    cli.add_argument('--stage', choices=['all','topo','site-plan','placement'], default='all')
    cli.add_argument('--cached-city', action='store_true', help='Use existing City evidence; does not check freshness')
    cli.add_argument('--output-root', type=Path, help='Isolate the address run and its editor bundle')
    cli.add_argument('--photos',type=Path,nargs='+',help='Authorized local photos of this exact address; enables finish extraction')
    args = cli.parse_args()
    try:
        address(args.address)
    except ValueError as exc:
        cli.error(str(exc))
    root = args.output_root
    stages = {'topo':lambda a:run_topo(a,root=root),
              'site-plan':lambda a:run_site_plan(a,cached=args.cached_city,root=root),
              'placement':lambda a:run_placement(a,root=root)}
    results = {}
    for name in (stages if args.stage=='all' else [args.stage]):
        result = stages[name](args.address)
        results[name] = {k:v for k,v in result.items() if k not in ('terrain','lot')}
    if args.photos:
        if 'placement' not in results or not results['placement'].get('house'):
            results['photo-finishes']=dict(status='blocked',reason='Run with a successful placement stage')
        else:
            results['photo-finishes']=run_photo_finishes(args.address,args.photos,root=root)
    print(json.dumps(results,indent=2))
    return 0 if all(r['status']=='ready' for r in results.values()) else 2


if __name__ == '__main__':
    raise SystemExit(main())
