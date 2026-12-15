"""Measure the cold default editor against raw FPG DXF, in scene feet.

Run: uv run --with ezdxf --with shapely --with pillow --with playwright python app/qa/plan_overlay.py
"""
import functools
import json
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import ezdxf
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from shapely.geometry import LineString, MultiPoint, box
from shapely.ops import unary_union

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
OUT = ROOT / 'build/int'
TOL = 3 / 12
# Reviewed long faces of the structural bands, not all colour-0 entities
# (which include dimensions, symbols, furniture and stair cells).
WALLS = (
    '1:2 15:16 17:18 34:35 3F:40 4A:4B 5C:5D 68:69 73:74 7B:7C '
    '75:76 78:79 4:5 11:12 4C:4D 50:51 97:98 A3:A4 BA:BB D0:CF 569:56A AE:AF 112:113',
    '653:654 663:664 686:687 693:694 691:692 6AE:6AF 6FC:6FD 707:708 759:75A '
    '650:651 655:656 658:659 677:678 679:67A 6AB:6AA 69E:69F 9E5:9E6 712:713 74C:74D '
    '77A:779 764:765 7D7:7D8 7E4:7E5 6DD:6DE',
)
# 255 pairs are measured door spans; 4 also supplies the hall slider.
# The other four 255 pairs are thin shower/fixture marks, not room doors.
DOORS = (
    '280:282 2A2:2A4 2AC:2AE 25F:261 28A:28C 272:274 294:296 465:467 471:473',
    '79E:7A0 7B6:7B8 835:837 8AA:8AC 9B8:9BA 9C7:9C9 A28:A2A A32:A34 A46:A48',
)
PATIO_SPANS = ('465:467', '471:473')
PATIO_PLAN_IDS = {'F1-W11-45', 'F1-W11-117'}
# Source glazing interrupts the full-length reference wall faces. Mask
# these spans only for the wall score; they do not count as doors.
GLAZING = (
    '251:253 26D:26F 400:402 444:446',
    '786:788 78B:78D 7A8:7AA 9D7:9D9 9E0:9E2 A15:A17 A23:A25 A3C:A3E A41:A43 A72:A74',
)
RANGES = (('53B','552'), ('B45','B6C'), ('9FA','A11'))


class Source:
    def __init__(self):
        source, = ROOT.glob('source/*013877WithDimensions.dxf')
        self.doc = ezdxf.readfile(source)
        self.y0 = self.doc.entitydb['2'].dxf.start.y
        dim = self.doc.entitydb['5B9'].dxf
        self.scale = (717 / 12) / dim.start.distance(dim.end)
        # Solve from raw faces, not from the model or its generated line data.
        sys.path.insert(0, str(APP))
        from fpg_geometry import registration
        lines = [[self.line(h,i,registered=False,scaled=False)
                  for pair in WALLS[i].split() for h in pair.split(':')] for i in (0,1)]
        self.shift = registration(lines,tolerance=2,min_overlap=60)['applied']['shiftIn']

    def line(self, handle, floor, registered=True, scaled=True):
        e = self.doc.entitydb[handle].dxf
        def point(v):
            x,z = v.x-113, self.y0-v.y
            if floor:
                x,z = x-779,z+176.62265935644336
                if registered:
                    dx,dz = self.shift
                    x,z = x+dx,z+dz
            return (x*self.scale,z*self.scale) if scaled else (x,z)
        return [point(e.start),point(e.end)]

    def doors(self, floor):
        result = {p: MultiPoint([v for h in p.split(':') for v in self.line(h,floor)]).convex_hull
                  for p in DOORS[floor].split()}
        return result

    def permit_ensuite_opening(self):
        # Separate permit evidence; do not count this as a raw DXF door.
        x,z,X,Z = MultiPoint([p for h in ('11','12') for p in self.line(h,0)]).bounds
        return box(x, Z-(Z-z)*180/348, X, Z-(Z-z)*132/348)

    def stairs(self, floor):
        result = []
        for a,b in (RANGES[:1] if floor == 0 else RANGES[1:]):
            unique = {}
            for n in range(int(a,16),int(b,16)+1):
                h = f'{n:X}'
                a1,b1 = self.line(h,floor)
                if abs(a1[1]-b1[1]) < 1e-5:
                    unique[tuple(sorted(tuple(round(c,6) for c in p) for p in (a1,b1)))] = h
            result.append([LineString(p) for p in sorted(unique)])
        return result


CAPTURE = """({bounds, width, height}) => {
 const root=qaScene.children.find(o=>o.userData.sourceUnits==='feet');
 const levels=['Ground floor','Upper floor'].map(n=>root.getObjectByName(n));
 qaScene.updateMatrixWorld(true);
 const rows=levels.map((level,i)=>{
   const meshes=[];
   const capture=o=>{
     const d=o.userData;
     if(d.blind && /^Facade [0-9]+$/.test(o.parent.name))
       meshes.push({kind:'blind',openingId:d.openingId,facadeWall:o.parent.name,deniedBy:d.deniedBy});
     if(!o.isMesh)return;
     let interior=false;
     for(let n=o.parent;n&&n!==level;n=n.parent)if(n.userData.objectId||n.name.startsWith('Interior fit-out · '))interior=true;
     const kind=d.wallSolid?'wall':d.doorLeaf?'door':o.name==='Glazing' && /^Facade [0-9]+$/.test(o.parent.parent?.name || '')?'glazing':d.stairTread?'tread':d.stairLanding?'landing':o.name==='Floor slab'?'slab':(d.src || interior)?'fixture':null;
     if(!kind)return;
     const attr=o.geometry.attributes.position, v=o.position.clone(), pts=[];
     for(let i=0;i<attr.count;i++) pts.push(v.fromBufferAttribute(attr,i).applyMatrix4(o.matrixWorld).toArray());
     meshes.push({kind, interiorObject:interior || kind==='fixture' && !/^Facade [0-9]+$/.test(o.parent.name), cabinet:!!d.cabinet, name:o.name, source:d.src, facade:o.parent.userData.facade,
                  openingId:o.parent.userData.openingId, planIds:o.parent.userData.planIds,
                  openingKind:o.parent.userData.openingKind,
                  cabinetRun:d.cabinet?.id, cabinetModule:d.cabinet?.module, cabinetRole:d.cabinet?.role,
                  openingSource:o.parent.userData.openingSource, factId:o.parent.userData.factId,
                  wallName:o.parent.name, facadeWall:kind==='glazing'?o.parent.parent.name:null,
                  level:level.position.y, pts});
   };
   level.traverseVisible(capture);
   root.getObjectByName('Design objects')?.traverseVisible(o=>{if(o.userData.designLevel===i)capture(o);});
   return meshes;
 });
 return {rows, view:qaOrthographic(bounds,width,height)};
}"""


def footprint(row):
    return MultiPoint([(x,z) for x,_,z in row['pts']]).convex_hull


def ratio(a,b):
    return a.intersection(b.buffer(TOL)).length/a.length if a.length and b.length else 0


def measure(source, rows):
    reports, layers = [], []
    stair = [r for r in rows[0] if r['kind']=='tread']
    for floor, objects in enumerate(rows):
        doors = source.doors(floor)
        glazing = [MultiPoint([v for h in p.split(':') for v in source.line(h,floor)]).convex_hull
                   for p in GLAZING[floor].split()]
        permit_gaps = [source.permit_ensuite_opening()] if floor == 0 else []
        masks = unary_union([*doors.values(), *glazing, *permit_gaps]).buffer(1e-5)
        raw = [LineString(source.line(h,floor)) for p in WALLS[floor].split() for h in p.split(':')]
        expected = unary_union(raw).difference(masks)
        base = min(y for row in objects if row['kind']=='wall' for _,y,_ in row['pts'])
        cut = base + 4
        walls = unary_union([footprint(r) for r in objects if r['kind']=='wall' and
                             min(p[1] for p in r['pts']) < cut < max(p[1] for p in r['pts'])])
        measured = walls.boundary
        # Ignore opening end caps in the reverse metric, but not missing wall runs.
        wall = {'sourceToModel':ratio(expected, measured),
                'modelToSource':ratio(measured.difference(masks),expected)}
        wall['pass'] = min(wall.values()) >= .95
        wall['missedIn'] = {h: round(miss*12,2) for p in WALLS[floor].split() for h in p.split(':')
                            if (miss := LineString(source.line(h,floor)).difference(masks).difference(measured.buffer(TOL)).length) > TOL}
        def score_door(opening, candidates):
            x,z,X,Z = opening.bounds
            horizontal = X-x>Z-z
            # Trim allowance at jambs, not along the wall normal. A blocked
            # doorway cannot pass just because a parallel wall is nearby.
            clear = box(x+TOL if horizontal else (x+X)/2-.02,
                        (z+Z)/2-.02 if horizontal else z+TOL,
                        X-TOL if horizontal else (x+X)/2+.02,
                        (z+Z)/2+.02 if horizontal else Z-TOL)
            center = LineString([((x if horizontal else (x+X)/2), (z+Z)/2 if horizontal else z),
                                 ((X if horizontal else (x+X)/2), (z+Z)/2 if horizontal else Z)])
            # Compare the leaf run in its longitudinal direction; glass may
            # be inset, but must still be within the same measured wall band.
            def error(p):
                a,b,c,d = p.bounds
                return max(abs((a if horizontal else b)-(x if horizontal else z)),
                           abs((c if horizontal else d)-(X if horizontal else Z)),
                           p.distance(center))
            offset = min((error(p) for p in candidates), default=float('inf'))
            return {'offsetIn': round(offset*12,3) if offset != float('inf') else None,
                               'blocked': walls.intersection(clear).area>1e-5,
                               'pass': offset<=TOL and walls.intersection(clear).area<=1e-5}

        leaves = [footprint(r) for r in objects if r['kind'] in ('door','glazing')]
        gap_errors = {key: score_door(opening, leaves) for key, opening in doors.items()}
        if floor == 0:
            # P37/P41 identify one patio slider; the two FPG spans meet at
            # a shared station. Apply the same jamb tolerance to its outer
            # ends, and check clearance across the seam as well.
            opening = unary_union([doors[key] for key in PATIO_SPANS])
            sliders = [footprint(r) for r in objects if r['kind'] == 'glazing'
                       and r.get('facadeWall') == 'Facade 12' and r.get('openingKind') == 'door'
                       and set(r.get('planIds') or ()) == PATIO_PLAN_IDS]
            contiguous = opening.symmetric_difference(box(*opening.bounds)).area < 1e-6
            score = score_door(opening, sliders if contiguous and len(sliders) == 1 else [])
            for key in PATIO_SPANS:
                gap_errors[key] = {**score, 'assemblySpans': PATIO_SPANS}
        edges = []
        for r in stair:
            x,z,X,Z = footprint(r).bounds
            edges.extend([LineString([(x,k),(X,k)]) for k in (z,Z)])
        source_edges = [l for f in source.stairs(floor) for l in f]
        offsets = [min(l.hausdorff_distance(e) for e in edges)*12 for l in source_edges]
        stair_score = {'maxOffsetIn':round(max(offsets),3), 'stations':len(offsets),
                       'pass':max(offsets)<=3+1e-5}
        reports.append({'wall':wall, 'stair':stair_score,
                        'doors':{'matched':sum(d['pass'] for d in gap_errors.values()),
                                 'total':len(doors),'pass':all(d['pass'] for d in gap_errors.values()),
                                 'details':gap_errors}})
        layers.append([*raw,*source_edges,*(p.boundary for p in doors.values())])
    return reports, layers


def run(page, save=False, with_rows=False):
    import base64
    from io import BytesIO
    source = Source()
    # Bounds in the same scene feet passed to the top camera and DXF projector.
    bounds = [-5,-27,66,5]
    width,height = 1420,640
    result = page.evaluate(CAPTURE,dict(bounds=bounds,width=width,height=height))
    reports, layers = measure(source,result['rows'])
    if save:
        OUT.mkdir(parents=True,exist_ok=True)
        for i, (encoded, lines) in enumerate(zip(result['view'], layers, strict=True)):
            image = Image.open(BytesIO(base64.b64decode(encoded.split(',')[1]))).convert('RGB')
            draw = ImageDraw.Draw(image)
            for line in lines:
                draw.line([((x-bounds[0])*width/(bounds[2]-bounds[0]),
                            (z-bounds[1])*height/(bounds[3]-bounds[1])) for x,z in line.coords],fill='#ee2828',width=2)
            image.save(OUT/f'overlay{i}.png')
    report = {'sourceShiftIn':source.shift, 'floors':reports}
    return (report, source, result['rows']) if with_rows else report


def overlay_checks(report):
    ground, upper = report['floors']
    return {name: {'pass': all(f[k]['pass'] for f in (ground,upper)),
                   'ground': ground[k], 'upper': upper[k]}
            for name,k in [('planWalls','wall'),('planStairs','stair'),('planDoors','doors')]}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def main():
    with ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=APP)) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('QA_CHROMIUM'), args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
            page = browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html?qa')
            page.locator('[data-ready="true"]').wait_for()
            report = run(page, save=not os.environ.get('QA_NO_WRITE'))
            print(json.dumps(report,indent=2))
            browser.close()
    return 0 if all(category['pass'] for floor in report['floors'] for category in floor.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
