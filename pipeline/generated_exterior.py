"""Compile photo appearance and independently registered site evidence for generated houses."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re


def rigid(controls, holdouts, tolerance):
    """Fit a scale-preserving rotation and translation, never a reflected fit."""
    def center(points):
        return [sum(p[i] for p in points) / len(points) for i in (0, 1)]
    def area(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    if len(controls) < 3 or not holdouts or abs(area(*(a for a,_ in controls[:3]))) < 1:
        raise ValueError('Need noncollinear controls and independent holdout')
    x,y = center([a for a,_ in controls]); u,v = center([b for _,b in controls])
    dot = sum((a-x)*(c-u)+(b-y)*(d-v) for (a,b),(c,d) in controls)
    cross = sum((a-x)*(d-v)-(b-y)*(c-u) for (a,b),(c,d) in controls)
    scale = math.hypot(dot,cross)
    if not scale:
        raise ValueError('Degenerate site alignment')
    co, si = dot/scale, cross/scale
    def apply(p):
        a,b = p[0]-x,p[1]-y
        return [round(u+co*a-si*b, 6), round(v+si*a+co*b, 6)]
    error = max(math.dist(apply(a), b) for a,b in controls+holdouts)
    if error > tolerance:
        raise ValueError(f'Site registration residual {error:.2f} ft exceeds {tolerance:g} ft')
    return apply, error


def compile_finishes(reads):
    """Vote for a provisional base coat and frame material, never photo spans.

    A majority is not per-wall coverage. Mixed faces still require measured
    wall-run bindings; a floor-wide preview cannot verify their finishes.
    """
    walls, windows = defaultdict(lambda: defaultdict(dict)), defaultdict(dict)
    material_set = {'stucco_white','cmu_gray','wood_black','wood_light'}
    for row in reads:
        if row.get('kind') != 'exterior' or not row.get('_hash'):
            continue
        photo, digest = row['_name'],row['_hash']
        for view in row.get('views') or []:
            if not (view.get('confidence') or 0) >= .65:
                continue
            for level,floor in (view.get('floors') or {}).items():
                for z in floor.get('zones', []):
                    m=z.get('material'); note=z.get('note','').lower()
                    if m in material_set and not re.search(r'\b(rear wall visible through|interior wall)\b',note):
                        walls[level][m].setdefault(digest,photo)
                    if re.search(r'black[- ]fram(?:ed|e|es)|dark[- ]fram(?:ed|e|es)',note):
                        windows[level].setdefault(digest,photo)
    def result(kind, photos):
        photos=sorted(photos.values())
        return dict(material=kind, photos=photos, src='photo:'+','.join(photos))
    out = {}
    for level, materials in walls.items():
        ranked = sorted(materials.items(),key=lambda item:-len(item[1]))
        # Dominant finish is a provisional base coat, not coverage of mixed faces.
        if len(ranked[0][1])>=2 and len(ranked[0][1])>sum(len(p) for _,p in ranked[1:]):
            out[level] = result(*ranked[0])
    return {'walls':out, 'windowFrames':{key:result('metal_black',photos) for key,photos in windows.items() if len(photos)>=2}}


def compile_site(raw, config):
    """Only parcel/context can survive an unknown imagery epoch by default."""
    cfg = config['registration']
    # A saved registration cannot be reused if the intake changed parcel or origin.
    for point, _ in cfg['controls'] + cfg['holdouts']:
        if not any(math.dist(point, vertex) <= .05 for vertex in raw['lot']):
            raise ValueError('Parcel registration control missing from current GIS intake')
    geo_to_plan,error = rigid(cfg['controls'],cfg['holdouts'],cfg['tolerance_ft'])
    src = raw['meta']['sources']['lot']
    lot = [geo_to_plan(p) for p in raw['lot']]
    result = {'lot':lot,'lot_src':src,'grade':config['grade']['ft'], 'grade_src':config['grade']['src'],
              'ground':config['ground']['material'], 'ground_src':config['ground']['src'],
              'registration':{'residual_ft':round(error,3),'src':cfg['src'],'aerial_epoch':cfg['aerial_epoch']},
              'paving':config.get('paving',[]), 'pools':config.get('pools',[])}
    if cfg['aerial_epoch']=='confirmed' and cfg.get('aerial_controls') and cfg.get('aerial_holdouts'):
        # An independently verified imagery epoch is distinct from parcel control.
        aerial_to_plan,_=rigid(cfg['aerial_controls'],cfg['aerial_holdouts'],cfg['tolerance_ft'])
        if raw.get('driveway'):
            result['driveway']=[aerial_to_plan(p) for p in raw['driveway']]
            result['driveway_src']=raw['meta']['sources']['driveway']
        result['trees']=[{**t,'at':aerial_to_plan(t['at'])} for t in raw.get('trees',[])]
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('out','photos','photo_reads','site_read','config'):
        cli.add_argument(key,type=Path)
    a=cli.parse_args()
    read=lambda p:json.loads(p.read_text())
    house=read(a.out/'city/house.json'); config=read(a.config)
    if house.get('permit_source',{}).get('sha256')!=config['permit_sha256']:
        raise ValueError('Reviewed exterior evidence belongs to a different permit PDF')
    photos={}
    for p in a.photos.rglob('*.jpg'):
        key='mls_'+p.name
        if key in photos:
            raise ValueError(f'Duplicate photo ID {key}')
        photos[key]=hashlib.sha256(p.read_bytes()).hexdigest()
    observations=read(a.photo_reads)
    for row in observations:
        if row['_name'] in photos:
            row['_hash']=photos[row['_name']]
    finishes=compile_finishes(observations)
    for level, zones in config.get('wallZones',{}).items():
        for zone in zones:
            if len({photos[p] for p in zone['photos']}) < 2:
                raise ValueError('Wall finish needs two distinct captures')
        finishes.setdefault('wallZones',{})[level]=zones
    house['name']=config['name']
    house['orientation']={'xBearingDeg':config['bearing_deg'],'frontVector':config['front_vector']}
    for name,value in [('house',house),('site',compile_site(read(a.site_read),config)),('facades',{'generated':finishes,'sides':{}})]:
        (a.out/f'{name}.json').write_text(json.dumps(value,indent=2)+'\n')


if __name__=='__main__':
    main()
