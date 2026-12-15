"""Regenerate plan-data.js: uv run --with ezdxf python app/derive_plan.py."""
import json
from pathlib import Path
import ezdxf
from fpg_geometry import registration, jamb_openings, tread_lines, exterior_spans

app = Path(__file__).resolve().parent
m = ezdxf.readfile(next((app.parent / 'source').glob('*.dxf'))).modelspace()
checks = [('5B9',717), ('5CB',273), ('5EF',186), ('BDA',749), ('BE3',229), ('C7C',198), ('C34',460), ('C3D',92)]
scale = 717 / m.doc.entitydb['5B9'].dxf.start.distance(m.doc.entitydb['5B9'].dxf.end) / 12
y0 = m.doc.entitydb['2'].dxf.start.y

# The old sheet placement is only the origin of the bounded search.
base = (779, 176.62265935644336)
shift = (0, 0)

def local(x,y,floor):
    if floor: x,y = x-base[0],y-base[1]
    return (x-113,y0-y)

def pt(x,y,floor):
    x,z = local(x,y,floor)
    if floor: x,z = x+shift[0],z+shift[1]
    return [round(x*scale,8),round(z*scale,8)]

def raw(handle):
    entity = m.doc.entitydb[handle].dxf
    return [(p.x,p.y) for p in (entity.start,entity.end)]

def line(handle,floor):
    l=m.doc.entitydb[handle].dxf
    return [pt(v.x,v.y,floor) for v in (l.start,l.end)]

# Ordered exterior faces establish both polygon corners and shell depth.
# Some source faces stop at a junction; intersect the adjoining face axes.
facade_faces = [
    '5D:5C 68:69 7B:7C 73:74 2:1 18:17 16:15 4B:4A 35:34 104:103 443:443 40:3F',
    '708:707 742:741 664:663 75A:759 687:686 692:691 694:693 6AF:6AE 654:653 6FD:6FC',
]
# Resolve the courtyard corner by the connected return lines, not guessed points.
def axis_of(h):
    a,b = raw(h)
    axis = int(abs(a[0]-b[0]) > .01)
    assert abs(a[axis]-b[axis]) < .01, h
    return axis,a[axis]


def face_outline(spec):
    out = []
    for previous, current in zip(spec[-1:]+spec[:-1], spec):
        a,v = axis_of(previous)
        b,w = axis_of(current)
        assert a != b, (previous,current)
        p = [0,0]
        p[a],p[b] = v,w
        out.append(p)
    return out
# Styling/vertical hints only, keyed by the measured symbol. The detector
# below owns all horizontal dimensions and discovers unlisted symbols too.
# wall, facade, symbol line, type, sill, head, photo note
schedule = [
 [(4,'Bouldin','28C','entry',0,96,'001_img4 / 002_img6'),
  (4,'Bouldin','26F','stacked',18,100,'001_img4 / 002_img6'),
  (5,'Carport end','253','frosted',15,93,'002_img6'),
  (6,'Interior lot side','274','slider',0,96,'020_img22 / 022_img23, primary'),
  (6,'Interior lot side','296','slider',0,96,'listing courtyard/hall glazing; operation inferred'),
  (8,'Courtyard long wall','402','backsplash',38,53,'011_img15'),
  (11,'Live Oak end','446','window',12,96,'004_img1 / 038_img39'),
  (11,'Live Oak end','473','slider',0,96,'004_img1 / 038_img39'),
  (11,'Live Oak end','467','slider',0,96,'004_img1 / 038_img39')],
 [(2,'Bouldin','7AA','window',20,102,'001_img4 / 002_img6'),
  (2,'Bouldin','A25','window',20,102,'001_img4 / 002_img6'),
  (2,'Bouldin','9D9','window',20,102,'001_img4 / 002_img6'),
  (3,'Carport end','A74','window',35,93,'2013 permit p13 north: glass y492/403, FFL y545'),
  (4,'Interior lot side','A43','window',22,101,'p12/p13 elevation proportions'),
  (4,'Interior lot side','A3E','frosted',25,101,'034_img35, room correspondence inferred'),
  (6,'Interior lot side','A17','ribbon',67,102,'024_img26 / 025_img27'),
  (8,'Interior lot side','9E2','window',22,101,'p12/p13 elevation proportions'),
  (8,'Interior lot side','78D','window',22,101,'p12/p13 elevation proportions'),
  (9,'Live Oak end','788','window',42,111,'2013 permit p12 south: glass y481/377, FFL y545')]]

# floor, wall, startIn, widthIn, kind, sill, head, evidence
permit_openings = [
 (0,4,0,24,'window',2,116,'2013 permit p10: narrow window in the street wall directly adjoining the fireplace bump-out on the door side '
  '(17\'-5 1/2" from its door-side edge to the entry assembly); width 24 in = 2/3 of the measured 36 in door per photos P02/P04/P16/site_img6; '
  'head at soffit per same photos'),
 (0,0,3,32,'window',12,96,'2013 permit p10: window in the 3\'-6" Bouldin run between the Live Oak corner and the fireplace; '
  'photos site_img3, MLS 016_img16 (exterior) and 008_img17/019_img20/hidden-017_img18 (interior: narrow glass at the fireplace-side corner)'),
]

height_schedule = json.loads((app.parent / "pipeline/opening_heights.json").read_text())

def apply_heights(row, floor):
    measured = height_schedule["openings"].get(row["id"])
    if measured:
        row.update(sillIn=measured["sillIn"], headIn=measured["headIn"])
        row["heightSource"] = measured
    else:
        fallback = height_schedule["fallback"]
        # Preserve specialty opening proportions; ordinary openings use the floor datum.
        if row["kind"] not in ("ribbon", "backsplash"):
            row["headIn"] = fallback["heads"][floor]
        row["heightSource"] = dict(method="datum", evidence=fallback["evidence"] + " Legacy sill/type cue: " + row["vertical"])
    return row

def openings(floor, outline, depths):
    hints = {(wall,mark):(facade,kind,sill,head,note)
             for wall,facade,mark,kind,sill,head,note in schedule[floor]}
    lines = [(e.dxf.handle,e.dxf.color,*(pt(*p,floor) for p in raw(e.dxf.handle)))
             for e in m.query('LINE')]
    result = {}
    for wall,a in enumerate(outline):
        spans = exterior_spans(a, outline[(wall+1)%len(outline)], depths[wall], lines)
        for span in spans:
            mark, inside = span['mark'], span['inside']
            start = span['startIn']
            kind = 'door' if span['color']==255 else 'window'
            facade,kind,sill,head,note = hints.get((wall,mark),
                (f'Facade {wall+1}',kind,0 if kind=='door' else 24,84,'Unverified default heights'))
            row = dict(id=f'F{floor+1}-W{wall:02d}-{start:g}', facade=facade, startIn=start,
                       widthIn=span['widthIn'], sillIn=sill, headIn=head, kind=kind,
                       source=f'FPG LINE {mark}', planMarks=[mark,inside], vertical=note)
            result.setdefault(wall,[]).append(row)
    # Openings drawn on the original permit floor plan but absent from the FPG
    # line work (R44). Each row cites the sheet and is cross-checked by photos.
    for f,wall,start,width,kind,sill,head,note in permit_openings:
        if f!=floor: continue
        rows=result.setdefault(wall,[])
        assert not any(r['startIn']<start+width and start<r['startIn']+r['widthIn'] for r in rows)
        rows.append(dict(id=f'F{floor+1}-W{wall:02d}-{start:g}',facade=f'Facade {wall+1}',startIn=start,widthIn=width,
                         sillIn=sill,headIn=head,kind=kind,source='Permit plan',planMarks=[],vertical=note))
        rows.sort(key=lambda r:r['startIn'])
    return {wall: [apply_heights(row, floor) for row in rows] for wall, rows in result.items()}
# Trace the measured wall faces, not the continuous dimension/furniture lines.
wall_pairs = [
    [('4','5'),('11','12'),('4C','4D'),('50','51'),('97','98'),('A3','A4'),
     ('BA','BB'),('D0','CF'),('569','56A'),('AE','AF'),('112','113')],
    [('650','651'),('655','656'),('658','659'),('677','678'),('679','67A'),
     ('6AB','6AA'),('69E','69F'),('9E5','9E6'),('712','713'),('74C','74D'),
     ('77A','779'),('764','765'),('7D7','7D8'),('7E4','7E5'),('6DD','6DE')],
]
perimeter = [('1 2 15 16 17 18 34 35 3F 40 4A 4B 7B 7C'),
             ('653 654 663 664 686 687 693 694 691 692 6AE 6AF 6FC 6FD 707 708 759 75A')]
faces = [list(dict.fromkeys(perimeter[i].split()+[h for pair in wall_pairs[i] for h in pair])) for i in (0,1)]
registration_lines = [[([local(*a,i),local(*b,i)]) for a,b in map(raw,handles)] for i,handles in enumerate(faces)]
# Use continuous overlaps at least 5 ft long; shorter incidental contacts
# dominate the score otherwise. Allow a 2-inch face discrepancy between stories.
reg = registration(registration_lines, tolerance=2, min_overlap=60)
# Audit documentary evidence separately from the provisional overlap fit.
# An incomplete document fit never supplies the missing coordinate by inference.
import sys
sys.path.insert(0, str(app.parent / 'pipeline'))
from dimension_registration import resolve_offsets
observations = json.loads((app.parent / 'pipeline/registration_sources.json').read_text())
reg['dimensionAudit'] = resolve_offsets(observations)
shift = reg['applied']['shiftIn']
data = {'feetPerUnit':scale,'floors':[], 'checks':[],
        'registration':{**reg,'wallHandles':faces,'wallLines':registration_lines}}
for handle,inch in checks:
    e=m.doc.entitydb[handle].dxf
    data['checks'].append([handle,inch,round(e.start.distance(e.end)*scale*12,8)])
for i,spec in enumerate(facade_faces):
    pairs = [pair.split(':') for pair in spec.split()]
    outer = [h for h,k in pairs]
    outline = [pt(*v,i) for v in face_outline(outer)]
    # The short single-line corner jog has no independent wall thickness;
    # its adjacent wall bands meet at their common inside face.
    facade_depths = [abs(axis_of(h)[1]-axis_of(k)[1])*scale for h,k in pairs]
    walls = []
    # Entry bump-out: the two measured returns leave an open 42-in passage.
    for h,k in wall_pairs[i] + ([] if i else [('75','76'),('78','79')]):
        a,b = raw(h)
        c,d = raw(k)
        axis = int(abs(a[0]-b[0])>.01)
        thick = abs(a[axis]-c[axis])
        assert .5 <= thick <= 14, (h,k,thick)
        center = (a[axis]+c[axis])/2
        ends = [list(a),list(b)]
        for v in ends: v[axis] = center
        walls.append(dict(handle=h,ends=ends,thickness=thick))
    # Source-classified interior door openings (exclude perimeter glazing and
    # cabinet fronts). Match them to measured face pairs, not guessed fractions.
    door_marks = ('280 282 2A2 2A4 2AC 2AE 25F 261',
                  '79E 7A0 7B6 7B8 835 837 8AA 8AC 9B8 9BA 9C7 9C9 A28 A2A A32 A34 A46 A48')
    marks = door_marks[i].split()
    assert all(m.doc.entitydb[h].dxf.color==255 for h in marks)
    doors = jamb_openings(walls, [(h,*raw(h)) for h in marks])
    assert sorted(h for row in doors for h in row['source'])==sorted(marks), doors
    if i == 0:
        # Permit p10: the pocket opening is drawn between y1286 and y1334
        # after CCW rotation. Register the picked stations within the same
        # partition (inside end faces y1118 / y1466) to FPG faces 11/12.
        partition = next(w for w in walls if w['handle'] == '11')
        length = abs(partition['ends'][1][1] - partition['ends'][0][1])
        a, b = sorted((1466 - y) / (1466 - 1118) * length for y in (1286, 1334))
        doors.append(dict(wall='11', source=['11','12'], sourceLabel='permit:p10 pocket opening on fpg:11/12',
                          startIn=a, widthIn=b-a, sillIn=0, headIn=84, angle=0))
    for w in walls:
        w['ends'] = [pt(*v,i) for v in w['ends']]
        w['thickness'] *= scale
        w['openings'] = [o for o in doors if o['wall']==w['handle']]
    data['floors'].append(dict(outline=outline,facadeDepths=facade_depths,interior=walls,doors=doors,openings=openings(i,outline,facade_depths)))

# Tread cells are outlined twice where two adjacent cells share an edge.
# The ground drawing shows the exposed bottom of the same full right-hand
# flight drawn upstairs. Up/Dn arrows identify which end enters each floor.
def stair_rows(first,last,floor):
    lines = [(f'{n:X}',*raw(f'{n:X}')) for n in range(int(first,16),int(last,16)+1)]
    rows,(lo,hi) = tread_lines(lines,1)
    return [dict(ends=[pt(lo,y,floor),pt(hi,y,floor)],source=h) for y,h in rows]

low = stair_rows('B45','B6C',1)
up = stair_rows('9FA','A11',1)[::-1]
ground_rows = stair_rows('53B','552',0)
# Both sheets draw the same first six cells at slightly different pitch.
# Reconcile shared nosings after registration (equal-weight minimax fit);
# use the upper sheet only for the portion not visible downstairs.
# Pair by consecutive station from the Up origin, never by nearest line.
assert len(ground_rows) < len(low)
for row, ground_row in zip(low, ground_rows):
    assert max(abs(a-b) for p,q in zip(row['ends'],ground_row['ends']) for a,b in zip(p,q)) < .5
    row['ends'] = [[(a+b)/2 for a,b in zip(p,q)] for p,q in zip(row['ends'],ground_row['ends'])]
    row['source'] += '/'+ground_row['source']
assert m.doc.entitydb['556'].dxf.text.strip().lower() == 'up'
assert m.doc.entitydb['B70'].dxf.text.strip().lower() == 'dn'
x0 = up[0]['ends'][0][0]
x1 = low[-1]['ends'][1][0]
# Each flight keeps its independently measured terminal nosing. The landing
# reaches both: clipping the lower flight to the far wall erases its last
# station, and starting the landing at the farther nosing cuts a gap.
z0 = max(low[-1]['ends'][0][1],up[0]['ends'][0][1])
# The mid-flight platform belongs to the story enclosing it, not to the
# upstairs cantilever. Find the ground inside face across both flight widths.
face_candidates = []
for pair in facade_faces[0].split():
    outer, inner = pair.split(':')
    (a, z), (b, Z) = line(inner, 0)
    if z == Z and z < z0 and min(a,b) <= x0 and max(a,b) >= x1:
        face_candidates.append((z, inner))
assert face_candidates, 'no measured ground inside wall face behind the stair'
z1, landing_face = max(face_candidates)
# Do not trim the upstairs opening to the downstairs wall: it follows its
# own, independently measured cantilever and upper nosings.
# Upper opening is bounded by the two flight ends and inside faces. The
# central partition is itself solid, so leave it out of the opening.
xn = line('69F',1)[0][0]
zu = up[-1]['ends'][0][1]
zl = line('9E5',1)[0][1]
outline_z = line('693',1)[0][1]
data['stair'] = dict(lower=low,upper=up, ground=ground_rows,
    landing=[x0,min(z0,z1),x1,max(z0,z1)], landingSource=[landing_face,'B48','A10'],
    hole=[[x0,outline_z],[x1,outline_z],[x1,zl],[xn,zl],[xn,zu],[x0,zu]],
    directionSources=['556','555','B70','B6F','A14'])
# 569/56A is the drafted end wall of the under-stair enclosure. The
# registered lower flight crosses it: stop at the underside of that step
# instead of extruding the plan partition into the stair passage.
for wall in data['floors'][0]['interior']:
    if wall['handle'] == '569':
        zs = [p[1] for h in ('569','56A') for p in line(h,0)]
        bands = [sorted((a['ends'][0][1],b['ends'][0][1])) for a,b in zip(low,low[1:])]
        supporting = [i for i,(a,b) in enumerate(bands) if max(a,min(zs)) < min(b,max(zs))]
        assert supporting, 'under-stair end wall no longer intersects the flight'
        wall['heightFraction'] = min(supporting)/(len(low)+len(up))
# Fixture symbol bounds are in registered scene feet. Do not reapply the
# floor translation in the renderer. These are annotated symbol groups,
# not coordinates guessed from rendered rooms or from a listing photo.
fixture_symbols = {
    'groundShower': (0, '116 117'),
    'primaryTub': (1, '945 966 992 94D'),
    'primaryShower': (1, '8B9 8BA 8CA'),
    'primaryToilet': (1, '800 819 81A 824'),
    'primaryVanity': (1, '7E8 7E9'),
    'primaryBuiltin': (1, 'B85 B86'),
    'eastTub': (1, 'A6E A70'),
    'eastToilet': (1, 'B21 B24 B23'),
    'eastVanity': (1, 'A77 A78'),
}
data['fixtures'] = {}
for key, (floor, spec) in fixture_symbols.items():
    handles = spec.split()
    xs, zs = zip(*(v for h in handles for v in line(h, floor)))
    data['fixtures'][key] = dict(bounds=[min(xs), min(zs), max(xs), max(zs)], source=handles)

# Permit p11 locates W/D east of the A28/A2A door; the measured plan's
# 9D1–9D4 square is explicitly marked A/C (9D5). Infer only the appliance
# envelope, against the opposite wall of the independently matched cell.
laundry_evidence = next(r for r in json.loads((app.parent/'pipeline/room_evidence.json').read_text())
                        if r['kind'] == 'laundry' and r['floor'] == 1)
left, right = (line(h, 1)[0][0] for h in ('6DE', '74C'))
back, front = (line(h, 1)[0][1] for h in ('658', '663'))
a, b = pt(*laundry_evidence['anchorDxf'], 1)
assert left < a < right and back < b < front
jambs = ['A28', 'A2A']
assert abs(max(p[0] for h in jambs for p in line(h, 1))-left) < 1e-6
size, clearance = 2.0, 1/12
x, z = right-clearance, (back+front)/2
assert x-size > left and back < z-size/2 < z+size/2 < front
data['fixtures']['laundry'] = dict(bounds=[x-size,z-size/2,x,z+size/2],
    source=jambs+['6DE','74C'], evidence=laundry_evidence['source']+' Appliance dimensions and exact station are provisional.')

data['frontSpan'] = [pt(113,y0,0),pt(830,y0,0)]
(app/'plan-data.js').write_text('/* Generated by derive_plan.py. Model coordinates in feet. */\nexport default '+json.dumps(data,indent=2)+';\n')
print('Scale checks (handle, annotation inches, geometry inches):', data['checks'])
