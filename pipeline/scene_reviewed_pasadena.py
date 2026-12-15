"""Private permit preview from explicitly reviewed vector controls; not an as-built release."""
import argparse
import json
import math
from pathlib import Path

import pymupdf
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from city_plans import sha, write_json
from parse_plan_pdf import garage_schedule, parse_sheet, room_faces, classify_room
from scene_pipeline import ROOT, stamp
from scene_registration import register_parcel, frontage_options, grade_contact, terrain_perimeter
from scene_bundle import editor_bundle

DIGEST = '456de5784df0cdce4dedc21507d255657b500b8652aa269090de39219bddd313'
# Ring/order reviewed against the outside wall strokes on A2.0, not the roof/eave
# strokes on A1.0. Porch/carport and attic are not claimed as complete here.
GROUND = [(918.96,135.72),(918.96,764.16),(867.24,764.16),(867.24,980.16),
          (921.96,980.16),(921.96,1098.72),(645.96,1098.72),(645.96,1517.88),
          (514.68,1517.88),(514.68,1429.44),(450.84,1429.44),(450.84,1517.88),
          (223.68,1517.88),(223.68,1340.16),(134.28,1340.16),(134.28,1187.16),
          (223.68,1187.16),(223.68,862.44),(280.68,862.44),(280.68,512.16),
          (620.4,512.16),(620.4,135.72)]
UPPER = [(1242.72,512.16),(1628.64,512.16),(1628.64,736.44),(1473.96,736.44),
         (1473.96,761.16),(1695.24,761.16),(1695.24,862.44),(1762.8,862.44),
         (1762.8,1098.72),(1546.68,1098.72),(1546.68,1413.72),(1314.24,1413.72),
         (1314.24,1340.16),(1119.24,1340.16),(1119.24,1050.72),(1176.24,1050.72),
         (1176.24,829.44),(1402.68,829.44),(1402.68,736.44),(1242.72,736.44)]
CORNERS = [(1282.56,1420.92),(1678.56,1420.92),(1678.56,452.304),(1282.56,452.304)]


class Viewport:
    """Limit both ink and text to one plan, preserving native PDF coordinates."""
    def __init__(self, page, rect):
        self.page, self.rect = page, pymupdf.Rect(rect)

    def __getattr__(self, name):
        return getattr(self.page, name)

    def get_text(self, *args, **kwargs):
        return self.page.get_text(*args, clip=self.rect, **kwargs)

    def get_drawings(self, *args, **kwargs):
        return [d for d in self.page.get_drawings(*args, **kwargs) if self.rect.contains(d['rect'])]


def assemble_floor(page, rect, boundary, level, schedule):
    a = Viewport(page, rect)
    floor = parse_sheet(a, 2, 18, level, schedule, unit='VIEWPORT')
    def feet(p): return (p[0]/18, -p[1]/18)
    outline = Polygon([feet(p) for p in boundary])
    # Do not reconstruct a wall from a slab or send the parser's disconnected
    # outline as the house. Retain its measured wall segments, strictly cropped.
    walls = [dict(w, exterior=outline.boundary.distance(LineString([w['a'],w['b']]).interpolate(.5,normalized=True)) < .8)
             for w in floor['walls'] if outline.buffer(.53).covers(LineString([w['a'],w['b']]))]
    lengths = {w['id']:math.dist(w['a'],w['b']) for w in walls}
    openings = [o for o in floor['openings'] if o['wall'] in lengths and o['at']>=0
                and o['width']>0 and o['at']+o['width']<=lengths[o['wall']]+.001 and o.get('head')]
    labels = []
    for x,y,u,v,text,*_ in a.get_text('blocks'):
        label = ' '.join(text.split())
        at = feet(((x+u)/2,(y+v)/2))
        if len(label)<25 and classify_room(label) and outline.contains(Point(at)):
            labels.append(dict(text=label, at=at, name=classify_room(label), src='pdf:p3:room label'))
    rooms = room_faces(outline, walls, labels, [], 2, level)
    remainder = outline.difference(unary_union([Polygon(r['poly'],r.get('holes')) for r in rooms]))
    support = [dict(poly=list(p.exterior.coords)[:-1], holes=[list(r.coords)[:-1] for r in p.interiors],
                    id=f'floor-support-{level}-{i}', src='pdf:p3:reviewed exterior wall perimeter')
               for i,p in enumerate(getattr(remainder,'geoms',[remainder])) if p.geom_type=='Polygon' and p.area>.3]
    return dict(level=level, z=(0,11.5)[level], ceiling=(10,9)[level],
                datum_src='pdf:pp6–7:10 ft lower plate + 18 in assembly',
                outline=list(outline.exterior.coords)[:-1], outline_src='pdf:p3:reviewed exterior wall perimeter',
                walls=walls, openings=openings, rooms=rooms, labels=labels,
                uncounted_floor_faces=support, stairs=[], fixtures=[])


def build(intake, topo, map_controls):
    report = json.loads((intake/'city/report.json').read_text())
    path = intake/'city/permit_plans.pdf'
    if (sha(path) != DIGEST or report.get('sha256') != DIGEST or topo.get('address') != '1703 PASADENA DR'
            or report.get('normalized') != topo['address'] or not report['portal']['inventory_complete']
            or report['selected']['permit_number'] != '2025-033286 PR'):
        raise ValueError('Pasadena source/permit changed; review required')
    lot = Polygon(topo['lot'])
    gis = list(lot.simplify(.65).exterior.coords)[:-1]
    ox,oy = topo['origin_xy']
    drives = [Polygon([(x-ox,y-oy) for x,y in row['geometry']['rings'][0]])
              for row in map_controls['paving']['rows'] if row['attributes'].get('FEATURE')=='Paved Driveway'
              and row['attributes']['OBJECTID']==1079033]
    if len(gis)!=4 or len(drives)!=1 or topo['frontage']['name']!='PASADENA DR':
        raise ValueError('Pasadena parcel/frontage evidence changed')
    street = unary_union([LineString(p) for p in topo['frontage']['paths']])
    fits=[]
    for order in (gis,gis[::-1]):
        for n in range(len(order)):
            try:
                f,error = register_parcel(CORNERS,order[n:]+order[:n],7.2)
                fits.append((error,f,7.2,CORNERS,4))
            except ValueError:
                continue
    remain = frontage_options(fits,lot,street,(1439,1519),(1593.72,1420.92),drives[0])
    if len(remain)!=1:
        raise ValueError('Pasadena permit orientation not uniquely supported')
    err,site_transform,*_ = remain[0]
    frontage_audit = dict(permit_corners=CORNERS, candidates=len(fits), accepted=len(remain),
                          rejected=[dict(street_ft=street.distance(Point(f((1439,1519)))),
                                         driveway_ft=drives[0].distance(Point(f((1593.72,1420.92)))))
                                    for _,f,*_ in fits if f is not site_transform],
                          parcel_ft=err, street_ft=street.distance(Point(site_transform((1439,1519)))),
                          driveway_ft=drives[0].distance(Point(site_transform((1593.72,1420.92)))),
                          driveway_src=map_controls['paving']['src'], street_src=topo['frontage']['src'])
    with pymupdf.open(path) as doc:
        schedule=garage_schedule(doc)
        floors=[assemble_floor(doc[2],rect,ring,i,schedule) for i,(rect,ring) in enumerate([
            ((100,125,945,1625),GROUND),((995,475,1800,1450),UPPER)])]
    # Same native A2.0 sheet: x translation from shared stair side runs,
    # y from identical stair landing stations. Location on lot is a preview
    # at the dimensioned A1.0 front and side setbacks, not a hall/yards survey.
    def transform(p, level):
        x,y=p[0]*18-(895.56 if level else 0), -p[1]*18
        return site_transform((.4*(x-921.96)+1631.76,.4*(y-1517.88)+1201.92))
    for i,f in enumerate(floors):
        def map_point(p): return transform(p,i)
        f['outline'] = [map_point(p) for p in f['outline']]
        for w in f['walls']:
            w['a'],w['b'] = map_point(w['a']),map_point(w['b'])
        for o in f['rooms']+f['uncounted_floor_faces']:
            o['poly']=[map_point(p) for p in o['poly']]
            if 'holes' in o:
                o['holes']=[[map_point(p) for p in ring] for ring in o['holes']]
        for label in f['labels']:
            label['at']=map_point(label['at'])
    outline=floors[0]['outline']
    if not lot.covers(Polygon(outline)):
        raise ValueError('Provisional ground outline outside the parcel')
    # Relative clearance only; permit elevations don't identify a NAVD88 tie.
    # Don't set a flat terrain or claim survey-grade placement.
    terrain=topo['terrain']; perimeter=terrain_perimeter(terrain,outline); origin=terrain['origin_elevation_ft']
    floor_z=max(p[2] for p in perimeter)+.5
    for f in floors:
        f['z'] += floor_z-origin
    grade_audit=grade_contact(terrain,outline,floor_z)
    foundation=dict(perimeter=[[x,y,z-origin] for x,y,z in perimeter], top_ft=floor_z-origin,
                    src='LiDAR terrain; provisional foundation envelope')
    site=dict(status='ready', address=topo['address'], permit_number=report['selected']['permit_number'],
              topo_generated_at=topo['generated_at'], generated_at=stamp())
    house=dict(name=topo['address'].title(), units='ft', floors=floors, roofless_preview=True,
               orientation={'xBearingDeg':90}, permit_source={'sha256':DIGEST})
    caveat=('Reviewed two-floor permit preview. Roof, stairs, attic, carport and porch assemblies omitted. '
            'Openings, floor registration, grade and as-built condition are provisional.')
    placement=dict(status='preview', address=topo['address'], site_generated_at=site['generated_at'], house=house,
                   reason=caveat, foundation=foundation, foundation_status='Provisional envelope; not surveyed',
                   checks={'terrain_grade':{},'clearance_preview':grade_audit})
    bundle=editor_bundle(topo,site,placement)
    audit={'frontage':frontage_audit,'limitations':caveat,
           'permit':site['permit_number'],'source_sha256':DIGEST,'grade':grade_audit,
           'levels':[dict(walls=len(f['walls']),openings=len(f['openings']),rooms=len(f['rooms']),
                        outline_sqft=Polygon(f['outline']).area) for f in floors]}
    return bundle,audit


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('intake','topo','map_controls','output'):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    bundle,audit=build(a.intake,json.loads(a.topo.read_text()),json.loads(a.map_controls.read_text()))
    a.output.mkdir(parents=True,exist_ok=True)
    for key,val in {**bundle,'address-audit':audit}.items():
        write_json(a.output/f'{key}.json',val)
    print(json.dumps(audit['levels']))


if __name__=='__main__':
    main()
