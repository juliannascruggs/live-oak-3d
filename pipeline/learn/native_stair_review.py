"""Compile source-reviewed split stair previews without changing benchmark floors.

Review coordinates are native PDF points (Y down). Each entry is bound to the
exact record, sheet pair, section dimension chain and direction marks.
"""
from copy import deepcopy
from hashlib import file_digest

from shapely.geometry import Polygon, box
from shapely.ops import unary_union


def story_rise(plate, framing, treads, risers):
    rise = plate + framing
    return rise if risers == treads + 1 and risers > 1 and 6 <= rise / risers <= 7.75 else None


def stair_parts(flights, landings, risers, ppf):
    levels = [i for _, _, base, count in flights for i in range(base+1, base+count+1)]
    levels.extend(step for _, step in landings)
    if sorted(levels) != list(range(1, risers)):
        return None
    to_shape = lambda r: box(r[0]/ppf, -r[3]/ppf, r[2]/ppf, -r[1]/ppf)
    def ring(p):
        return [list(xy) for xy in p.exterior.coords[:-1]]
    parts = [(base+1, to_shape(r)) for r, _, base, _ in flights] + [(s,to_shape(r)) for r,s in landings]
    parts.sort(key=lambda a: a[0])
    if any(a[1].intersection(b[1]).length < 1 for a,b in zip(parts, parts[1:])):
        return None
    return ([dict(poly=ring(to_shape(r)), run_dir=[v[0],-v[1]], base_step=base, steps=n+1) for r,v,base,n in flights],
            [dict(poly=ring(to_shape(r)),step=s) for r,s in landings])


def tread_pairs(walls, flights, protected):
    """Identify inferred wall pairs whose two faces coincide with adjacent nosings."""
    rejected = set()
    for f in flights:
        axis = 0 if f['run_dir'][0] else 1
        cross = 1-axis
        start,end = sorted({p[axis] for p in f['poly']})
        lo,hi = sorted({p[cross] for p in f['poly']})
        pitch = (end-start)/(f['steps']-1)
        for w in walls:
            if w['id'] in protected or not w['src'].endswith(':pairs'):
                continue
            a,b = w['a'],w['b']
            center = (a[axis]+b[axis])/2
            span = sorted((a[cross],b[cross]))
            i = round((center-start)/pitch-.5)
            if (0 <= i < f['steps']-1 and abs(a[axis]-b[axis]) < .02
                    and abs(w['t']-pitch) < .04
                    and abs(center-(start+(i+.5)*pitch)) < .04
                    and abs(span[0]-lo) < .09 and abs(span[1]-hi) < .09):
                rejected.add(w['id'])
    return rejected


# Stair coordinates on the upper sheet; witnessed overlapping nosings give
# the translation into the lower sheet. Section dimensions in inches.
REVIEWS = {
    '3f238c4593d5c566c135b997d13078fced881d20cad751d7bfcdaaf9e907694e': (
        (3,5,17), 109.125, 16.75, 109.125, 16, 17, (0,0),
        [((543.48,305.64,574.8,336.24),(0,-1),0,4),
         ((576.12,270.6,614.4,301.92),(1,0),5,5),
         ((621,303.6,651.72,341.88),(0,1),11,5)],
        [((543.48,270.6,576.12,305.64),5),((614.4,270.6,651.72,303.6),11)],
        (543.48,270.6,651.72,341.88)),
    '0a259586d567ec093acf37fd8a233f4803498dd9dbb2d8b925652030d86296cd': (
        (15,17,27),121.125,16.75,109.125,17,18,(0,0),
        [((434.64,309,562.32,336.72),(-1,0),0,17)], [], (434.64,309,548.4,336.72)),
    '8b1a24e27264c1af271e4e08abf90a914f322dd5b07dc841f375b81fdbaf5da5': (
        (15,17,24),121.125,16.75,109.125,17,18,(-8.52,0),
        [((408.96,430.92,436.68,483.48),(0,1),0,7),
         ((374.76,423.42,403.08,483.48),(0,-1),9,8)],
        [((404.04,483.48,436.68,513.6),8),((374.76,483.48,404.04,513.6),9)],
        (374.76,423.42,436.68,513.6)),
    '87063662681875a198b36cb4323f224c1d9d1813236efde0ad568b8945a252e4': (
        (15,17,24),121.125,16.75,109.125,17,18,(0,0),
        [((597,430.92,624.84,483.48),(0,1),0,7),
         ((630.6,423.42,658.92,483.48),(0,-1),9,8)],
        [((597,483.48,625.92,513.6),8),((625.92,483.48,658.92,513.6),9)],
        (597,423.42,658.92,513.6)),
}


def assemble(doc, pdf, model, offsets):
    """Fail closed outside reviewed sheets; no geometric or scale fallback."""
    from permit_stairs import cut_room_void, preview_cap_faces
    from parse_plan_pdf import classify_floor_inventory
    with open(pdf,'rb') as f:
        digest = file_digest(f,'sha256').hexdigest()
    if digest not in REVIEWS:
        return None, None
    pages, plate, framing, top_plate, tread_count, risers, shift, flights, landings, cut = REVIEWS[digest]
    source = f'pdf:p{pages[0]},p{pages[1]}:reviewed-numbered-nosings+UP+DN+opening;p{pages[2]}:cross-section'
    audit = dict(src=source, plate_inches=plate, framing_inches=framing, risers=risers)
    def blocked(why):
        return None, audit | dict(status='UNRESOLVED', reason=why)
    if (len(model['floors']) != 2 or len(offsets) != 2 or
        [(s['page'],s['scale_ppf'],s['scale_src']) for s in model['scale_log'] if s['ok']] !=
        [(p,9.,'native witnessed dimensions') for p in pages[:2]]):
        return blocked('exact floor pair and verified native scales required')
    rise = story_rise(plate,framing,tread_count,risers)
    section = doc[pages[2]-1]
    if rise is None or f'{tread_count} TREADS {risers} RISERS' not in ' '.join(section.get_text().split()):
        return blocked('section rise and riser count disagree')
    from permit_annotations import DIMENSION
    from math import isclose
    values = []
    for block in section.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            text = ''.join(s['text'] for s in line['spans']).strip()
            if abs(line['dir'][1]) < .95 or not (match := DIMENSION.fullmatch(text)):
                continue
            ft, inch, num, den = (int(v or 0) for v in match.groups())
            values.append(12*ft + inch + (num/den if den else 0))
    if not all(any(isclose(value, expected, abs_tol=.001) for value in values)
               for expected in (plate, framing, top_plate)):
        return blocked('reviewed vertical chain no longer has matching section dimensions')
    parts = stair_parts(flights,landings,risers,9)
    if parts is None:
        return blocked('drawn tread and landing levels do not form a continuous run')
    lower, upper = deepcopy(model['floors'])
    dx = offsets[0][0]+shift[0]/9
    dy = offsets[0][1]-shift[1]/9
    def moved(poly):
        return [[x+dx,y+dy] for x,y in poly]
    def place(box_pt):
        x,y,u,v=box_pt
        return moved([(x/9,-y/9),(u/9,-y/9),(u/9,-v/9),(x/9,-v/9)])
    sx,sy=dx-offsets[1][0],dy-offsets[1][1]
    def shifted(poly):
        return [[x+sx,y+sy] for x,y in poly]
    upper['outline'] = shifted(upper['outline'])
    for name in ('rooms','uncounted_floor_faces'):
        for r in upper.get(name, ()):
            r['poly']=shifted(r['poly']); r['holes']=[shifted(h) for h in r.get('holes',())]
    for wall in upper['walls']:
        wall['a'],wall['b']=shifted([wall['a'],wall['b']])
    for label in upper['labels']:
        label['at']=shifted([label['at']])[0]
    for part in parts[0]+parts[1]:
        part['poly']=moved(part['poly'])
    total_run = unary_union([Polygon(p['poly']) for p in parts[0]+parts[1]])
    # The three-bank stair is stepped in plan: its bounding rectangle
    # includes solid floor beyond the short bank. Keep the witnessed run.
    hole = Polygon(place(cut))
    if len(flights) == 3:
        hole = hole.intersection(total_run)
    hole_ring = list(hole.exterior.coords)[:-1]
    audit.update(offsets=offsets, run_bounds=total_run.bounds, opening_bounds=hole.bounds)
    from native_stair_shell import recover_shell
    from parse_plan_pdf import classify_room, room_faces
    from shapely.geometry import Point
    import re
    for floor, pno, ox, oy, required in ((lower,pages[0],*offsets[0],total_run),
                                         (upper,pages[1],dx,dy,hole)):
        old = Polygon(floor['outline'])
        labels = []
        for b in doc[pno-1].get_text('dict')['blocks']:
            for line in b.get('lines',[]):
                text = ' '.join(s['text'] for s in line['spans']).strip()
                if (not (kind := classify_room(text)) or
                    re.search(r'\b(?:OPT\.?|SELF[- ]CLOSING|PULL DN|ENCLOSURE|PATIO|PORCH)\b',text,re.I)):
                    continue
                x,y,X,Y = line['bbox']
                pt = [(x+X)/18+ox,oy-(y+Y)/18]
                if old.distance(Point(pt)) <= 18:
                    labels.append(dict(text=text,name=kind,at=pt,src=f'pdf:p{pno}:text'))
        new = recover_shell(old,floor['walls'],[Point(l['at']) for l in labels],required)
        audit.setdefault('shell_repairs',[]).append(dict(page=pno,added_sf=round(new.difference(old).area,2)))
        floor['outline'] = list(new.exterior.coords)[:-1]
        floor['labels'] = [l for l in labels if new.buffer(.08).covers(Point(l['at']))]
        protected = {o['wall'] for o in floor['openings'] if o['kind'] != 'window'}
        rejected = tread_pairs(floor['walls'],parts[0],protected) if floor is lower else set()
        from native_label_ink import false_label_pairs
        label_pairs = false_label_pairs(doc[pno-1], floor['walls'], 9, (ox,oy), protected)
        audit.setdefault('rejected_label_pairs', {})[pno] = sorted(label_pairs)
        removed = rejected | label_pairs
        floor['walls'] = [w for w in floor['walls'] if w['id'] not in removed]
        floor['openings'] = [o for o in floor['openings'] if o['wall'] not in removed]
        if floor is lower:
            audit['rejected_tread_pairs'] = sorted(rejected)
        floor['rooms'] = room_faces(new,floor['walls'],floor['labels'],[],pno-1,floor['level'])
        classify_floor_inventory(floor)
    lower_outline = Polygon(lower['outline'])
    upper_outline = Polygon(upper['outline'])
    audit.update(lower_outside_sf=round(total_run.difference(lower_outline.buffer(2/12)).area, 3),
                 upper_outside_sf=round(hole.difference(upper_outline.buffer(2/12)).area, 3))
    if not lower_outline.buffer(2/12).covers(total_run):
        return blocked('flight leaves the lower modeled envelope by more than 2 inches')
    if not Polygon(upper['outline']).buffer(2/12).covers(hole):
        return blocked('slab opening leaves the upper drawn envelope by more than 2 inches')
    # Check remaining lower-flight treads under the framing. Do not count
    # dropping the fallback cap as evidence of headroom.
    from shapely.geometry import LineString
    for r,direction,base,count in flights:
        x,y,u,v=r
        axis=0 if direction[0] else 1
        sign=direction[axis]
        start,end=(r[axis],r[axis+2]) if sign>0 else (r[axis+2],r[axis])
        stations=[start+(end-start)*i/count for i in range(count+1)]
        for i,(a,b) in enumerate(zip(stations,stations[1:])):
            point=( (a+b)/2/9, -(y+v)/18) if not axis else ((x+u)/18, -(a+b)/18)
            cross=[(point[0],point[1]-.1),(point[0],point[1]+.1)] if not axis else [(point[0]-.1,point[1]),(point[0]+.1,point[1])]
            if not hole.buffer(.02).covers(LineString(moved(cross))) and plate-(base+i+1)*rise/risers < 80:
                return blocked('less than 6 ft 8 in below documented framing at a tread outside the upper void')
    from floor_support import complete_support
    upper_pool=upper['rooms']+upper.pop('uncounted_floor_faces',[])
    upper['rooms']=upper_pool
    cut_room_void(upper,hole)
    classify_floor_inventory(upper)
    upper.update(z=rise/12, ceiling=top_plate/12, datum_src=source, registration_src=source,
                 stair_openings=[dict(poly=hole_ring,src=source)])
    lower.update(ceiling=plate/12, preview_cap_faces=preview_cap_faces(lower['outline'],upper['stair_openings']),
                 stairs=[dict(id='reviewed-split-stair',up_to=1,risers=risers,rise_inches=rise,
                              riser_inches=rise/risers,flights=parts[0],landings=parts[1],poly=hole_ring,src=source)])
    if digest == '0a259586d567ec093acf37fd8a233f4803498dd9dbb2d8b925652030d86296cd':
        # p15 labels the sloped ceiling/stringer here. Full-depth gray
        # partitions at these two stations bound the under-stair storage;
        # p17 draws the continuing nosings above both. Retain both walls.
        from permit_under_stairs import clip_under_stair
        flight = parts[0][0]
        for w in lower['walls']:
            x, y = w['a']; X, Y = w['b']
            if (abs(x-X)<.001 and min(abs((x-dx)*9-q) for q in (465.24,492.60))<.03
                    and min(y,Y)<=25.05 and max(y,Y)>=28.12):
                if clip_under_stair(lower,upper,lower['stairs'][0],w,flight,source+';p15:under-stringer'):
                    audit.setdefault('retained_under_stair',[]).append(w['id'])
    if digest == '0a259586d567ec093acf37fd8a233f4803498dd9dbb2d8b925652030d86296cd':
        from pantry_portal import repair_pantry
        portal = repair_pantry(doc[pages[0]-1], lower, offsets[0])
        if portal is not None:
            audit['reviewed_pantry_portal'] = portal
    from native_garage_portal import open_garage_passage
    if portal := open_garage_passage(doc[pages[0]-1], lower, offsets[0], 9):
        audit['garage_passage'] = portal
    lower.update(complete_support(lower | dict(raster_page=pages[0])))
    upper.update(complete_support(upper | dict(raster_page=pages[1], floor_voids=upper['stair_openings'])))
    for f in (lower,upper):
        f.pop('stair_unresolved',None)
    return model | dict(floors=[lower,upper],source_sha256=digest,roofless_preview=True,
                        reviewed_stair_assembly=True,release_ready=False), audit | dict(status='BUILT',rise_inches=rise,riser_inches=rise/risers)
