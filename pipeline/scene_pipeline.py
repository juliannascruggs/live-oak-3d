#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["pillow", "shapely", "pymupdf", "playwright==1.66.0", "curl-cffi"]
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

from city_plans import address, write_json

ROOT = Path(__file__).resolve().parents[1]
GIS = 'https://maps.austintexas.gov/arcgis/rest/services/Shared'
LOCATOR = f'{GIS}/Locators/MapServer/0/query'
PARCELS = f'{GIS}/AppraisalDistricts/MapServer/8/query'
DEM = 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'
SR = 2277
METERS_PER_US_FOOT = 1200/3937


def scene_dir(value):
    return ROOT / 'build/scenes' / re.sub(r'[^a-z0-9]+', '-', address(value).lower()).strip('-')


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
                          outFields='PLACE_ID,FULL_STREET_NAME,ADDRESS_WITH_FRACTION')
    exact = [f for f in features if f['attributes'].get('FULL_STREET_NAME', '').strip() == wanted]
    if not exact and re.search(r' (?:APT|BLDG|STE|LOT) ', wanted):
        # City points do not include unit IDs. Only use the parent for terrain, not permit placement.
        parent = re.split(r' (?:APT|BLDG|STE|LOT) ', wanted, maxsplit=1)[0]
        exact = [f for f in features if f['attributes'].get('FULL_STREET_NAME', '').strip() == parent]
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
    return (x, y), ring[:-1], lots[0]['attributes'], src, lot_src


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


def lidar(ring, origin):
    from PIL import Image
    from shapely.geometry import Polygon, box

    bounds = Polygon(ring).bounds
    # At least 30 feet past the parcel even after converting pixels to center vertices.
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
    step = 1/METERS_PER_US_FOOT
    w, h = (max(2, math.floor((b-a)/step)) for a, b in ((bbox[0],bbox[2]), (bbox[1],bbox[3])))
    if w*h > 160000:
        raise ValueError('Parcel exceeds terrain mesh sample budget')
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
        pixels = list(img.getdata())
    return {**terrain_grid([pixels[i*w:(i+1)*w] for i in range(h)], actual, origin),
            'src':src, 'catalog_src':catalog, 'dataset':info, 'native_resolution_m':1,
            'vertical_datum':'NAVD88', 'raster_input_units':'meters', 'margin_ft':30}


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def save_stage(value, name, work):
    out = scene_dir(value)
    out.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    try:
        result = work(out)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        result = {'status':'blocked', 'reason':str(exc)}
    result.update(address=address(value), generated_at=stamp(), seconds=round(perf_counter()-started,3))
    write_json(out/f'{name}.json', result)
    return result


def run_topo(address_value):
    def build(_):
        from shapely.geometry import Polygon
        xy, ring, attributes, address_src, lot_src = locate(address(address_value))
        mesh = lidar(ring, xy)
        return dict(status='ready', crs=f'EPSG:{SR}', axes='east,north,up', units='US survey feet',
                    origin_xy=list(xy), lot=[[x-xy[0],y-xy[1]] for x,y in ring], parcel=attributes,
                    lot_area_sqft=round(Polygon(ring).area,2), address_src=address_src, lot_src=lot_src, terrain=mesh)
    return save_stage(address_value, 'topo', build)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('address')
    cli.add_argument('--stage', choices=['topo'], default='topo')
    args = cli.parse_args()
    result = run_topo(args.address)
    print(json.dumps({k:v for k,v in result.items() if k not in ('terrain','lot')},indent=2))
    return 0 if result['status']=='ready' else 2


if __name__ == '__main__':
    raise SystemExit(main())
