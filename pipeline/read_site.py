#!/usr/bin/env python3
"""Generate site.json from a GIS parcel and north-up Esri imagery (Hermes Python)."""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ZOOM = 20
WORLD = 256 * 2**ZOOM
RADIUS_FT = 6378137 / 0.3048
ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile'
TCAD = ('https://gis.traviscountytx.gov/server1/rest/services/'
        'Boundaries_and_Jurisdictions/TCAD_public/MapServer/0/query')


def mercator(lon, lat):
    return ((lon + 180) / 360 * WORLD,
            (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) * WORLD / 2)


def inside(p, ring):
    x, y = p
    return sum((a[1] > y) != (b[1] > y) and
               x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
               for a, b in zip(ring, ring[1:]+ring[:1])) % 2 == 1


def cached_fetch(url, path, decode):
    if path.exists():
        return decode(path.read_bytes())
    with urlopen(url, timeout=25) as response:
        data = response.read()
    value = decode(data)
    path.write_bytes(data)
    return value


def parcel(lat, lon, parcel_id, cache):
    params = dict(geometry=f'{lon},{lat}', geometryType='esriGeometryPoint', inSR=4326,
                  spatialRel='esriSpatialRelIntersects', outFields='PROP_ID,situs_address,legal_desc',
                  returnGeometry='true', outSR=4326, f='json')
    if parcel_id is not None:
        params['where'] = f'PROP_ID={parcel_id}'
    url = TCAD + '?' + urlencode(params)

    def decode(data):
        features = json.loads(data).get('features', [])
        if len(features) != 1 or len(features[0]['geometry']['rings']) != 1:
            raise ValueError('Expected exactly one matching TCAD parcel with one polygon ring')
        return features[0]

    return cached_fetch(url, cache / ('tcad-'+hashlib.sha1(url.encode()).hexdigest()+'.json'), decode)


def aerial(ring, cache):
    """Stitch only tiles intersecting a crop with room for immediate neighbors."""
    x0 = math.floor(min(x for x,y in ring))-180
    y0 = math.floor(min(y for x,y in ring))-180
    x1 = math.ceil(max(x for x,y in ring))+180
    y1 = math.ceil(max(y for x,y in ring))+180
    coords = [(x,y) for x in range(x0//256,(x1-1)//256+1)
              for y in range(y0//256,(y1-1)//256+1)]

    def load(p):
        x,y = p
        def decode(data):
            img = Image.open(BytesIO(data)).convert('RGB')
            if img.size != (256,256):
                raise ValueError(f'Invalid Esri tile {p}')
            return img
        return p, cached_fetch(f'{ESRI}/{ZOOM}/{y}/{x}', cache/f'esri-{ZOOM}-{y}-{x}.jpg', decode)

    image = Image.new('RGB', (x1-x0,y1-y0))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (x,y),tile in pool.map(load, coords):
            image.paste(tile,(x*256-x0,y*256-y0))
    return image,(x0,y0)


def annotate(image, ring):
    """Copy sent to the model: scaled so the long side is 1000 px, parcel in pink, labelled 100 px grid."""
    k = 1000/max(image.size)
    big = image.resize((round(image.width*k),round(image.height*k)),Image.LANCZOS)
    draw = ImageDraw.Draw(big)
    for v in range(0,1000,50):
        major = v % 100 == 0
        c = (255,255,0) if major else (255,255,255)
        draw.line([(v,0),(v,big.height)],fill=c,width=1)
        draw.line([(0,v),(big.width,v)],fill=c,width=1)
    for v in range(0,1000,100):
        for w in range(0,1000,100):
            draw.text((v+3,w+3),f'{v},{w}',fill='yellow',stroke_width=2,stroke_fill='black')
    draw.line([(x*k,y*k) for x,y in ring+ring[:1]],fill='#ff2450',width=3)
    return big,k


def vision(image, cache):
    prompt = f'''Read this north-up orthographic aerial. The image is {image.width} by {image.height} pixels, with a yellow grid every 100 px (white lines every 50 px); each label gives the x,y of that grid corner.
Coordinates are [x from left, y from top] in this image's pixels, always inside the image (0..{image.width}, 0..{image.height}); read them off the grid labels.
The bright pink line is an overlay of the GIS parcel: detect site features only, not parcel lines.
Return ONLY a JSON object, with this shape:
{{"driveway": [[x,y],...], "walks": [[[x,y],...]], "streets": [[[x,y],...]],
 "neighbors": [{{"poly": [[x,y],...], "stories": 1}}],
 "trees": [{{"at":[x,y],"r_px":number}}], "poles": [[x,y],...], "wires": [[i,j],...],
 "fences": [{{"line": [[x,y],...], "kind":"wood|metal|masonry|unknown"}}],
 "ground":"gravel_orange|gravel|grass|mixed|unknown"}}
Trace visible street pavement polygons separately; use an empty list if obscured. Trace driveway from street access to subject parking only; distinguish street and sidewalk. Keep walks only when discernible. Neighbors are roofs of buildings outside the parcel (never pavement, cars, or the street). Approximate story count only when visually supported; otherwise null. Trees are only leafy canopies over grass or soil, never cars, pavement, or shadows; give the crown's visible center and radius. Poles are only seen as a small dark dot with a long thin shadow, on the verge, never in the traffic lanes. Use trunk location if visible, otherwise the canopy center. Wires are zero-based indexes of the two observed poles they join; do not infer wires or poles from a street alignment. Trace only visible fences and do not fill the GIS outline with guesses. Use empty arrays or unknown when details are obscured or ambiguous.'''
    buf = BytesIO()
    image.save(buf, format='PNG')
    data = buf.getvalue()
    key = hashlib.sha1(data + prompt.encode()).hexdigest()
    path = cache / f'aerial-read-{key}.json'
    image_path = cache / f'aerial-{key}.png'
    if path.exists():
        return json.loads(path.read_text()), True
    image_path.write_bytes(data)
    sys.path.insert(0, str(Path.home()/'.hermes/hermes-agent'))
    from tools.vision_tools import vision_analyze_tool
    last = None
    for _ in range(2):
        try:
            response = asyncio.run(vision_analyze_tool(str(image_path),prompt))
            text = json.loads(response)['analysis']
            result = json.JSONDecoder().raw_decode(text[text.index('{'):])[0]
            arrays = ('driveway','walks','neighbors','trees','poles','wires','fences')
            if not all(isinstance(result.get(k),list) for k in arrays):
                raise ValueError('Incomplete aerial vision response')
            path.write_text(json.dumps(result,indent=2))
            return result, False
        except (ValueError, KeyError, TypeError) as exc:
            last = exc
    raise RuntimeError('Aerial vision did not return valid JSON') from last


def scale_back(raw, f):
    def sc(o):
        if isinstance(o,list):
            if len(o)==2 and all(type(v) in (int,float) for v in o):
                return [o[0]*f,o[1]*f]
            return [sc(v) for v in o]
        if isinstance(o,dict):
            return {k:(v*f if k=='r_px' and type(v) in (int,float) else (v if k in ('wires','stories','kind') else sc(v))) for k,v in o.items()}
        return o
    r = dict(raw)
    r['wires'] = raw.get('wires')
    return sc(r)|{'wires':raw.get('wires')}


def convert(raw, ring, origin, size, scale, source):
    def xy(p):
        return [round((p[0]-origin[0])*scale,2),round((origin[1]-p[1])*scale,2)]

    def point(p):
        return (isinstance(p,list) and len(p)==2 and all(type(v) in (int,float) for v in p)
                and 0<=p[0]<size[0] and 0<=p[1]<size[1])

    def shape(p,n=3):
        return (isinstance(p,list) and len(p)>=n and all(point(v) for v in p)
                and len({tuple(v) for v in p})>=n)

    def polygon(p):
        return [xy(v) for v in p]

    def center(p):
        return [sum(v[i] for v in p)/len(p) for i in (0,1)]

    ground = raw.get('ground')
    if ground not in ('gravel_orange','gravel','grass','mixed'):
        ground = 'unknown'
    driveway = raw['driveway']
    poles = {i: xy(p) for i,p in enumerate(raw['poles']) if point(p)}
    index = {old: new for new,old in enumerate(poles)}
    wires = set()
    for pair in raw['wires']:
        if (isinstance(pair,list) and len(pair)==2 and all(type(i) is int and i in index for i in pair)
                and pair[0]!=pair[1]):
            wires.add(tuple(sorted(index[i] for i in pair)))
    chained = False
    if not wires and len(poles) >= 2:
        # overhead service runs along the street: chain observed poles in order along their long axis
        pts = list(poles.values())
        ax = max(((p[0]-q[0])**2+(p[1]-q[1])**2, p, q) for p in pts for q in pts)
        dx, dy = ax[2][0]-ax[1][0], ax[2][1]-ax[1][1]
        order = sorted(range(len(pts)), key=lambda i: pts[i][0]*dx+pts[i][1]*dy)
        wires = {tuple(sorted((order[i], order[i+1]))) for i in range(len(order)-1)
                 if math.dist(pts[order[i]], pts[order[i+1]]) < 150}
        chained = bool(wires)
    return {
        '_wires_inferred': chained,
        'lot': polygon(ring),
        'driveway': polygon(driveway) if shape(driveway) else [],
        'walks': [polygon(p) for p in raw['walks'] if shape(p)],
        'streets': [{'poly': polygon(p), 'src': source+'#street pavement'} for p in raw.get('streets', []) if shape(p)],
        'neighbors': [{'poly': polygon(d['poly']), 'height': 10*d['stories'] if d.get('stories') in (1,2,3) else 10,
                       'src': source+'#roof; height is a story-based estimate or 10 ft default'}
                      for d in raw['neighbors'] if isinstance(d,dict) and shape(d.get('poly'))
                      and not inside(center(d['poly']),ring)],
        'trees': [{'at': xy(d['at']), 'r': round(d['r_px']*scale,2), 'h': round(2*d['r_px']*scale,2),
                   'lot': 'own' if inside(d['at'],ring) else 'neighbor',
                   'src': source+'#canopy; height estimated from canopy diameter'}
                  for d in raw['trees'] if isinstance(d,dict) and point(d.get('at'))
                  and type(d.get('r_px')) in (int,float) and 0<d['r_px']<min(size)/2],
        'poles': list(poles.values()), 'wires': [list(pair) for pair in sorted(wires)],
        'fences': [{'line': polygon(d['line']), 'kind': d.get('kind') if d.get('kind') in ('wood','metal','masonry') else 'unknown',
                    'src': source+'#fence'} for d in raw['fences'] if isinstance(d,dict) and shape(d.get('line'),2)],
        'ground': ground,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--lat', type=float, default=30.246122)
    ap.add_argument('--lon', type=float, default=-97.761952)
    ap.add_argument('--parcel-id', type=int)
    ap.add_argument('--out', type=Path, default=HERE/'out/liveoak')
    ap.add_argument('--cache', type=Path, default=HERE/'cache')
    ap.add_argument('--origin', type=float, nargs=2, metavar=('LAT','LON'),
                    help='Optional geographic location of the plan origin; defaults to the input coordinates')
    a = ap.parse_args()
    start = time.perf_counter()
    a.cache.mkdir(parents=True,exist_ok=True)
    a.out.mkdir(parents=True,exist_ok=True)
    feature = parcel(a.lat,a.lon,a.parcel_id,a.cache)
    vertices = feature['geometry']['rings'][0]
    if vertices[0]==vertices[-1]:
        vertices = vertices[:-1]
    ring = [mercator(*p) for p in vertices]
    image, crop = aerial(ring,a.cache)
    local_ring = [(x-crop[0],y-crop[1]) for x,y in ring]
    shown,k = annotate(image,local_ring)
    raw, hit = vision(shown,a.cache)
    raw = scale_back(raw,1/k)
    image.save(a.out/'site_aerial.png')
    shown.save(a.out/'site_aerial_annotated.png')
    lat,lon = a.origin or (a.lat,a.lon)
    x,y = mercator(lon,lat)
    scale = 2*math.pi*RADIUS_FT*math.cos(math.radians(lat))/WORLD
    source = f'Esri World Imagery z{ZOOM} (site_aerial.png; crop {crop})'
    site = convert(raw,local_ring,(x-crop[0],y-crop[1]),image.size,scale,source)
    inferred = site.pop('_wires_inferred')
    attributes = feature['attributes']
    site['meta'] = {'parcel': attributes, 'origin_lat_lon': [lat,lon], 'feet_per_pixel': scale,
                    'plan_origin_supplied': a.origin is not None,
                    'sources': {'lot': f'{TCAD} (PROP_ID={attributes["PROP_ID"]})',
                                **{k:source for k in ('driveway','walks','poles','ground')},
                                'wires': source+(' (chained between adjacent observed poles, not seen directly)' if inferred else '')},
                    'vision_cache_hit': hit, 'seconds': round(time.perf_counter()-start,3)}
    (a.out/'site_read_raw.json').write_text(json.dumps(raw,indent=2)+'\n')
    path = a.out/'site.json'
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(site,indent=2,allow_nan=False)+'\n')
    temp.replace(path)
    print(f'{path}: {site["meta"]["seconds"]:.3f}s (vision cache hit: {hit})')


if __name__ == '__main__':
    main()
