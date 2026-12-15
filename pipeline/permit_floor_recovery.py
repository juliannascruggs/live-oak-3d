"""Supplement the wall-derived floor with independently witnessed plan faces."""
from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union


RALEIGH = '18f8db56d148d15932573b6b3b5a44a3537393ffcf3807406372ec6b1bd995ec'
HERNDON = '87f2a3731e79f2dbb1be1365c3aedae0b95c563121b6a0aa94947c4d8afc29c7'


def compile_herndon_interior(floor, page, digest):
    if digest != HERNDON or page.number != 3 or floor['_ppf'] != 18:
        return
    bedroom = [r for r in floor['rooms'] if 'BED 1' in r['labels'] and r.get('floor_offset')==1.5]
    if len(bedroom)!=1:
        return
    # Native arrow points south. Its full-width two tread bands are distinct
    # from the story stair and terminate at the separate 604'6" hall datum.
    draws = page.get_drawings()
    by_seq = {d['seqno']:d for d in draws}
    panels = [by_seq.get(i) for i in (333,332)]
    arrow, painted = (by_seq.get(i) for i in (23685,235))
    if any(d is None or d.get('fill') is None for d in [*panels,arrow,painted]):
        return
    if not 941 < panels[0]['rect'].y0 < 942 or abs(panels[0]['rect'].y1-panels[1]['rect'].y0)>.01:
        return
    def ft(x,y): return [x/18,-y/18]
    def polygon(coords): return [ft(x,y) for x,y in coords]
    rings = []
    for k,*pts in painted['items']:
        if k!='l': continue
        a,b = pts
        if not rings or rings[-1][-1]!=a: rings.append([a])
        rings[-1].append(b)
    # Two disconnected paint faces meet across the measured Bath/Hall
    # partition aperture. The bedroom and its hall are both on the high datum.
    hall = [r for r in rings if len(r)>3 and r[0]==r[-1] and
            (Polygon(r).covers(Point(1315,1000)) or Polygon(r).covers(Point(820,1000)))]
    if len(hall)!=2: return
    src='pdf:p4:interior-UP+two-treads+raised-hall-datum;pdf:p7,p8,p9:bedroom-datum'
    floor['_stair_base'] = dict(offset=1.5, src='pdf:p4:604ft6in-approach;pdf:p7,p8,p9:raised-datum')
    def add(poly, rise, **extra):
        floor['local_steps'].append(dict(poly=poly,rise=rise,src=src,**extra))
    for i,d in enumerate(panels,1):
        r=d['rect']; add(polygon([(r.x0,r.y0),(r.x1,r.y0),(r.x1,r.y1),(r.x0,r.y1)]),i*.5)
    bed = Polygon(bedroom[0]['poly'])
    for ring in hall:
        remain = Polygon(polygon(ring)).difference(bed)
        for part in getattr(remain,'geoms',[remain]):
            if isinstance(part,Polygon) and part.area>.05:
                add(list(part.exterior.coords)[:-1],1.5)
    # The bath's drawn swing leads off the raised hall without a level-change
    # symbol, and the bath floor paint joins the same threshold on p4.
    bath = [r for r in floor['rooms'] if 'BATH 1' in r['labels']]
    if len(bath)==1:
        bath[0].update(floor_offset=1.5,floor_offset_src=src)
    for o in floor['openings']:
        w=next(w for w in floor['walls'] if w['id']==o['wall'])
        hall_opening = abs(w['a'][0]*18-1130.66)<.8 and abs(w['a'][0]-w['b'][0])<.001
        bath_opening = len(bath)==1 and abs(w['a'][1]*18+1056)<1 and abs(w['a'][0]*18-1083.5)<1
        if o['kind']=='door' and (hall_opening or bath_opening):
            o['floor_offset']=1.5
            # Full jamb depth and the small wall-face clearance either side.
            d=LineString([w['a'],w['b']]); a=d.interpolate(o['at']); b=d.interpolate(o['at']+o['width']);
            path=LineString([a,b]).buffer(w['t']/2+.13,cap_style='flat')
            add(list(path.exterior.coords)[:-1],1.5,threshold=True)
    # Shortest confirmed arrival from the lower living room. Extend the low
    # support to the first nosing, not across any rising tread.
    r=panels[0]['rect']
    add(polygon([(r.x0,r.y0-9),(r.x1,r.y0-9),(r.x1,r.y0),(r.x0,r.y0)]),0)


def raleigh_ground(floor, digest):
    return digest == RALEIGH and floor['_page'] == 7 and floor['_ppf'] == 9


def raleigh_rect(x0,y0,x1,y1):
    return box(x0/9,-y1/9,x1/9,-y0/9)


def correct_paired_ink(floor, digest):
    """Use native clear-face stations, not a dilation around missing labels.

    The traced controls are pinned to the PDF because these coordinates are not
    portable between revisions. The support/label compiler is shared.
    """
    if not raleigh_ground(floor, digest):
        return False
    rect = raleigh_rect
    walls = floor['walls']
    openings = floor['openings']
    # The real wall stops at the east side of the WC. Two dimensions over
    # the SW3 approach are picked up as wall faces. Independent WC/lining
    # fill already owns the real wall. The thin line below is its witnessed
    # dimension baseline (p8 x181.20–209.16, y309.12).
    false_closet = rect(140.8,303.6,218.8,308.6)
    # Only invalidate straight paired ink at the specified contact, never a
    # structural fill or a scheduled opening. Trim the dining dimension
    # chain that lies beyond the actual east glazing, not the glazing itself.
    false_dining = rect(660.0,373.5,773.0,379.0)
    # P8: the ticked 11′–10½″ baseline at y458.64 (seq 22380) was
    # paired with the light projection at y461.64 (seq 14333), not a rail.
    false_stair = rect(176.45,458.59,283.50,461.69)
    cut = set()
    hosts = {o['wall'] for o in openings if o['kind']!='window'}
    for w in walls:
        ln = LineString([w['a'],w['b']])
        if w['id'] not in hosts and w['src'].endswith(':pairs') and (
            false_closet.buffer(.01).covers(ln) or false_dining.buffer(.01).covers(ln) or
            false_stair.buffer(.01).covers(ln)
        ):
            cut.add(w['id'])
    if cut:
        floor['dimension_walls_rejected'].extend(sorted(cut))
        walls[:] = [w for w in walls if w['id'] not in cut]
        openings[:] = [o for o in openings if o['wall'] not in cut]
    return bool(cut)


BANISTER = '95c886591dbfb3accbe61a76f7fa1ab51885f6ebd21dcfd03d5470a6b8ee1324'
MERLE = '5bcf2ee08eb7c7833a2e40e63ee2ba394ca380ce17973be85f00086ca537848d'

# Reviewed clear faces in native sheet points. Keep these separate from the
# inferred wall envelope; repeated labels must match the specific traced face.
FLOOR_TRACES = {
    (BANISTER, 5): [
        ('PORCH', (1697.6, 857.5, 1858.4, 1067.5), 'covered-porch-slab-edge'),
        ('BATH RM', (1483.8, 1088.48, 1573.8, 1206.44), 'bath-wall-faces'),
    ],
    (BANISTER, 6): [
        ('MASTER BALCONY', [(839.8,779.24),(1023.56,779.24),(1023.56,1250.36),
                            (833.84,1250.36)], 'decking-perimeter'),
        ('MASTER CLOSET', [(1289,1095),(1294,1090.2),(1397,1090.2),(1397,1250.4),
                           (1289,1250.4)], 'closet-wall-faces'),
    ],
    (HERNDON, 4): [
        ('DECK', (940, 560.3, 1218.66, 671.5), 'north-deck-board-terminations'),
        ('DECK', [(1218.66,1119.88),(1377.9,1119.88),(1377.9,1333.9),
                  (1211.1,1333.9),(1211.1,1203.3),(1218.66,1203.3)], 'south-deck-board-terminations'),
    ],
    (MERLE, 11): [
        ('BALCONY', (1110.5, 637.6, 1281.5, 681.9), 'balcony-landing-edge'),
        ('PRIMARY BATH', (903.1, 574.6, 1052, 673.6), 'bath-wall-faces'),
    ],
}


def clear_deck_board_pairs(floor, page, trace, board_seq, *, edge_seq=()):
    """Reject pairs of deck boards or a board paired to a traced slab/nosing edge."""
    from math import isclose
    seqs = {board_seq} if isinstance(board_seq, int) else set(board_seq)
    ppf = floor['_ppf']
    draws = {d['seqno']: d for d in page.get_drawings()}
    def strokes(ids):
        return [(a.y, *sorted((a.x,b.x))) for i in ids if i in draws and draws[i]['fill'] is None
                for kind,*pts in draws[i]['items'] if kind=='l' for a,b in [pts]
                if abs(a.y-b.y)<.02 and abs(a.x-b.x)>2*ppf]
    rows, edges = strokes(seqs), strokes(edge_seq)
    if len(rows)<10:
        return
    protected = {o['wall'] for o in floor['openings']}
    ox, oy = floor.get('_org', (0,0))
    def is_board_pair(w):
        if w['id'] in protected or not w['src'].endswith(':pairs'):
            return False
        (x,y),(u,v) = w['a'],w['b']
        if abs(y-v)>.002 or not trace.buffer(.2).covers(LineString([w['a'],w['b']])):
            return False
        lo,hi = sorted([(x+ox)*ppf,(u+ox)*ppf])
        def match(face, ink):
            return any(isclose(c,face,abs_tol=.15) and a<=lo+.25 and b>=hi-.25 for c,a,b in ink)
        faces = [(-y-oy-w['t']/2)*ppf,(-y-oy+w['t']/2)*ppf]
        return any(match(a, rows) and match(b, rows+edges) for a,b in (faces, faces[::-1]))
    rejected = {w['id'] for w in floor['walls'] if is_board_pair(w)}
    floor['walls'] = [w for w in floor['walls'] if w['id'] not in rejected]
    floor['dimension_walls_rejected'].extend(sorted(rejected))


def compile_banister_balcony(floor, page, digest):
    if digest != BANISTER or page.number != 5 or floor['_ppf'] != 18:
        return False
    trace = Polygon([(x/18,-y/18) for x,y in FLOOR_TRACES[(BANISTER,6)][0][1]])
    before = len(floor['walls'])
    clear_deck_board_pairs(floor, page, trace, 34)
    drawings = {d['seqno']: d for d in page.get_drawings()}
    # The three panel profiles, two rough jamb returns and direction arrow
    # identify a slider, not a floor-height window or a fictitious swing.
    from permit_walk_portals import measured_slider
    measured_slider(floor, drawings, (711,713,714), (738,90), 715,
                    x_faces=(1023.56,1034.0), stations=(993.8,1065.8,1137.8,1209.8),
                    size_word=any(w[4]=="12'x8'" and 1040<w[0]<1075 and 1025<w[1]<1050
                                  for w in page.get_text('words')), target='MASTER BALCONY', head=8)
    return len(floor['walls']) != before


def compile_herndon_decks(floor, page, digest):
    if digest != HERNDON or page.number != 3 or floor['_ppf'] != 18:
        return False
    before = len(floor['walls'])
    ox, oy = floor['_org']
    # P4's 7′–8¾″ vertical dimension backing next to the porch door
    # contributed a phantom return across the walking approach.
    mask = box(1359.49/18-ox,-1293.94/18-oy,1371.24/18-ox,-1252.34/18-oy)
    hosts = {o['wall'] for o in floor['openings']}
    rejected = {w['id'] for w in floor['walls'] if w['id'] not in hosts and
                w['src'].endswith(':pairs') and abs(w['t']*18-6.88)<.1 and
                mask.covers(LineString([w['a'],w['b']]))}
    floor['walls'] = [w for w in floor['walls'] if w['id'] not in rejected]
    floor['dimension_walls_rejected'].extend(sorted(rejected))
    records = zip(FLOOR_TRACES[(HERNDON,4)], (
        (range(6180,6192), (7020,8711,8198)),
        ((*range(6314,6319), *range(6461,6476), *range(6476,6480)),
         (7630,7628,8582,8586,23330))))
    for (_, coords, _), (boards, edges) in records:
        native = box(*coords) if isinstance(coords, tuple) else Polygon(coords)
        trace = Polygon([(x/18-ox,-y/18-oy) for x,y in native.exterior.coords])
        clear_deck_board_pairs(floor, page, trace, boards, edge_seq=edges)
    return len(floor['walls']) != before


def open_herndon_south_deck(floor, digest):
    if digest != HERNDON or floor['_page'] != 3 or floor['_ppf'] != 18:
        return
    ox, oy = floor['_org']
    hosts = {w['id']:w for w in floor['walls']}
    for door in floor['openings']:
        host = hosts[door['wall']]
        if door['kind']!='door' or not door['src'].endswith(':swing+jambs'):
            continue
        # The porch-side swing connects exterior spaces. This is not the
        # separate south-facing door off the 18-inch raised interior hall.
        x,y = host['a']
        u,v = host['b']
        if (abs(x-u)<.002 and abs((x+ox)*18-1385.3)<.10 and
                abs(-(y+oy)*18-1237.73)<.15 and abs(-(v+oy)*18-1291.81)<.15):
            door.update(open_to='SOUTH DECK', open_angle_deg=90,
                        swing='left' if door['swing']=='right' else 'right',
                        threshold_extension_ft=1.4)
            # Same vertical band pairs the deck-side jamb edge with the deck
            # boundary, spanning the actual open jambs. Leave both returns.
            from permit_walk_portals import trim_portal_edge_pair
            trim_portal_edge_pair(floor, host, door, pair_faces=(1366.42,1378.07))
            return


def compile_herndon_bath(floor, page, digest):
    if digest != HERNDON or page.number != 4 or floor['_ppf'] != 18:
        return
    from permit_walk_portals import cut_measured_jamb
    cut_measured_jamb(floor, {d['seqno']:d for d in page.get_drawings()},
                      caps=((10024,10026),(10025,)), span=(1053.26,1101.33),
                      faces=(971.68,978.44), leaf=10171, target='BATH 2')


def recover_traced_floors(floor, digest, *, origin=(0,0)):
    ppf = floor['_ppf']
    page = floor['_page']+1
    for label, coords, kind in FLOOR_TRACES.get((digest,page), ()):
        polygon = (box(coords[0], coords[1], coords[2], coords[3]) if isinstance(coords,tuple)
                   else Polygon(coords))
        trace = Polygon([(x/ppf-origin[0],-y/ppf-origin[1]) for x,y in polygon.exterior.coords])
        voids = [Polygon(s['poly']) for s in floor.get('stair_openings', ())]
        if voids:
            trace = trace.difference(unary_union(voids))
        # Remove an enclosed annotation band only when it coincides with
        # the source label and has no real opening host. Never trim perimeter.
        hosts = {o['wall'] for o in floor['openings']}
        anchors = [Point(l['at']) for l in floor['labels'] if l['text']==label and trace.covers(Point(l['at']))]
        if len(anchors)==1:
            bad = {w['id'] for w in floor['walls'] if w['id'] not in hosts and
                   w['src'].endswith(':pairs') and
                   (not w.get('exterior') or (digest, page, label) in {
                       (BANISTER, 5, 'PORCH'), (BANISTER, 6, 'MASTER CLOSET')}) and
                   trace.buffer(.015).covers(LineString([w['a'],w['b']])) and
                   LineString([w['a'],w['b']]).distance(anchors[0]) < w['t']/2}
            floor['walls'] = [w for w in floor['walls'] if w['id'] not in bad]
            floor['dimension_walls_rejected'].extend(sorted(bad))
        if kind == 'decking-perimeter' and any(o.get('open_to')==label for o in floor['openings']):
            # The structural envelope can truncate an exterior deck. Replace
            # its single-label face only if the independent trace contains it.
            for room in list(floor['rooms']):
                if room['labels'] != [label]:
                    continue
                face = Polygon(room['poly'],room.get('holes',[]))
                if face.intersection(trace).area > .98*face.area:
                    floor['rooms'].remove(room)
                    add_traced_face(floor,label,trace,f'pdf:p{page}:{kind}')
                    if not any(r['labels']==[label] for r in floor['rooms']):
                        floor['rooms'].append(room)
                    break
        else:
            before = len(floor['rooms'])
            add_traced_face(floor,label,trace,f'pdf:p{page}:{kind}')
            if digest == HERNDON and kind == 'south-deck-board-terminations' and len(floor['rooms']) > before:
                floor['rooms'][-1].update(floor_offset=-.25, floor_offset_src='pdf:p2:602ft9in-deck;603ft-entry')


def recover_named_floors(floor, digest, schedule):
    if not raleigh_ground(floor, digest):
        return
    restore_slider(floor, schedule)
    for label, bounds, kind in [
        ('OUTDOOR LIVING', (522,155.76,666.36,366.24), 'patio-slab-edges'),
        ('DINING', (664.92,276.72,776.04,423.96), 'dining-glazing-faces'),
    ]:
        add_traced_face(floor, label, raleigh_rect(*bounds), f'pdf:p8:{kind}')


def restore_slider(floor, schedule):
    rows = [s for s in schedule if s.get('style')=='slider' and s['tag']=='SL.1']
    if len(rows)!=1 or abs(rows[0]['width'] - (663.24-523.44)/9) > .08:
        return
    # Clear jamb-to-jamb span is drawn on p8. Preserve the wall portions
    # outside the aperture and keep unrelated windows on retained portions.
    a,b = 523.44/9,663.24/9
    walls, ops = floor['walls'],floor['openings']
    for w in list(walls):
        x,y = w['a']; u,v = w['b']
        if abs(y-v)>.001 or not (x<a<b<=u+.01) or not -374/9<y<-362/9:
            continue
        if not w['src'].endswith(':pairs') and not w['src'].endswith(':fill'):
            continue
        mine = [o for o in ops if o['wall']==w['id']]
        if any(o['kind']!='window' and x+o['at']<b and x+o['at']+o['width']>a for o in mine):
            continue
        walls.remove(w)
        ops[:] = [o for o in ops if o['wall']!=w['id']]
        for suffix,start,end in [('a',x,a),('b',b,u)]:
            if end-start<.025: continue
            new_id=w['id']+'.SL1'+suffix
            walls.append(dict(w,id=new_id,a=[start,y],b=[end,y]))
            ops.extend(dict(o,wall=new_id,at=x+o['at']-start) for o in mine
                       if start-.001<=x+o['at'] and x+o['at']+o['width']<=end+.001)
    src='pdf:p8:SL.1-track+jambs;'+rows[0]['src']
    y=-368.58/9
    wid='trace_slider_'+str(floor['level'])
    walls.append(dict(id=wid,a=[a,y],b=[b,y],t=.52,exterior=True,src=src))
    # Leave the operable half open for the walkthrough. This is the clear
    # passage, not an estimate of a new rough opening.
    half=(b-a)/2
    ops.extend([dict(id=wid,wall=wid,kind='opening',at=0,width=half,sill=0,
                     head=rows[0]['head'],threshold_extension_ft=1.65,door_style='slider-open',src=src),
                dict(id=wid+'_panel',wall=wid,kind='window',at=half,width=half,sill=0,
                     head=rows[0]['head'],src=src)])


def add_traced_face(floor, text, trace, source):
    """Retain only the newly supported, connected portion at a unique label."""
    labels = [l for l in floor['labels'] if l['text']==text and trace.covers(Point(l['at']))]
    if len(labels)!=1:
        return
    solids = [LineString([w['a'],w['b']]).buffer(w['t']/2,cap_style='flat') for w in floor['walls']]
    occupied = [Polygon(r['poly'],r.get('holes',[])) for r in floor['rooms']]
    rest = set_precision(trace.difference(unary_union(solids+occupied)), .001)
    at = Point(labels[0]['at'])
    faces = [p for p in getattr(rest,'geoms',[rest]) if isinstance(p,Polygon) and p.covers(at) and p.area>4]
    if len(faces)!=1:
        return
    face = faces[0]
    floor['rooms'].append(dict(id=f"r{floor['level']}_trace_{len(floor['rooms'])}",name=labels[0]['name'],
                               labels=[text],poly=list(face.exterior.coords)[:-1],
                               holes=[list(r.coords)[:-1] for r in face.interiors],
                               dims=[],area_sf=round(face.area,1),key_area_sf=None,src=source))
