"""Reconcile a written stair specification with a split straight plan flight."""
from copy import deepcopy
from statistics import median

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union


def straight_layout(ground, upper, sides, up, down, pitch, treads):
    """Input axes are (run, cross); plan stations remain independently witnessed."""
    eps = .25
    found = set()
    for start, lo, hi, w in ground:
        if not w or not 3.1*pitch <= hi-lo <= 5.5*pitch:
            continue
        for sign in (1,-1):
            end = start+sign*pitch*treads
            if not any(lo<v<hi and .5*pitch <= (u-start)*sign <= 3*pitch for u,v in up):
                continue
            if not any(lo<v<hi and .5*pitch <= (end-u)*sign <= 3*pitch for u,v in down):
                continue
            stations=[]
            count = [0,0]
            for k in range(treads+1):
                u=start+sign*k*pitch
                hits=[[p for p,a,b,w in rows if w and abs(p-u)<=eps and abs(a-lo)<=eps and abs(b-hi)<=eps]
                      for rows in (ground,upper)]
                if not any(hits) or (k==treads and not hits[1]):
                    break
                stations.append(median(hits[1] or hits[0]))
                for i in range(2): count[i]+=bool(hits[i])
            if len(stations)!=treads+1 or min(count)<4:
                continue
            cuts = {round(u,2) for u,a,b,w in upper if w and abs(a-lo)<=eps and abs(b-hi)<=eps
                    and 1.5*pitch < (u-start)*sign < 2.5*pitch and min(abs(u-v) for v in stations)>eps}
            for cut in cuts:
                left,right=sorted((cut,stations[-1]))
                for side in (lo,hi):
                    cursor=left
                    for a,b in sorted((a,b) for v,a,b,w in sides if w and abs(v-side)<=eps):
                        if a<=cursor+eps: cursor=max(cursor,b)
                    if cursor<right-eps: break
                else:
                    found.add(tuple(round(v,2) for v in (stations[0],stations[-1],lo,hi,cut)))
    return next(iter(found)) if len(found)==1 else None


def compile_straight(doc, model, offsets, notes):
    from parse_plan_pdf import classify_floor_inventory, room_faces, segments
    from permit_stairs import cut_room_void, preview_cap_faces, terminal_markers
    from floor_support import complete_support
    from native_stair_shell import recover_shell
    from native_stair_review import tread_pairs

    pages=notes['floor_pages']
    if len(model['floors'])!=2 or len(offsets)!=2 or [s['scale_ppf'] for s in model['scale_log'] if s['ok']] != [9.,9.]:
        return None
    pitch = notes['tread_inches']*9/12
    n=notes['treads']
    low, high=[doc[p-1] for p in pages]
    a,b,*_=segments(low,9); c,d,*_=segments(high,9)
    choices=[]
    for axis,ground,upper,sides in ((0,b,d,c),(1,a,c,d)):
        uv=lambda q: q if axis==0 else q[::-1]
        up=[uv(q) for q in terminal_markers(low,r'UP')]
        dn=[uv(q) for q in terminal_markers(high,r'DN|DOWN')]
        layout=straight_layout(ground,upper,sides,up,dn,pitch,n)
        if layout is not None: choices.append((axis,layout))
    from noted_turn import reaches_datum, turn_layout
    turn=turn_layout((a,b),(c,d),terminal_markers(low,r'UP'),terminal_markers(high,r'DN|DOWN'),pitch,n)
    if turn is None and len(choices)!=1: return None
    lower,upper=deepcopy(model['floors'])
    # Stations and both side walls corroborate the common native sheet frame.
    x,y=offsets[0]
    def move(poly): return [[u+x-offsets[1][0],v+y-offsets[1][1]] for u,v in poly]
    upper['outline']=move(upper['outline'])
    for w in upper['walls']: w['a'],w['b']=move([w['a'],w['b']])
    for l in upper['labels']: l['at']=move([l['at']])[0]
    def rect(a,b):
        def p(u,v): return (u/9+x,-v/9+y) if axis==0 else (v/9+x,-u/9+y)
        return box(*[v for pt in (p(min(a,b),lo),p(max(a,b),hi)) for v in pt])
    def ring(shape): return list(shape.exterior.coords)[:-1]
    rise=notes['rise_inches']; risers=notes['risers']
    plate=lower['ceiling']*12
    if not 6 <= rise/risers <= 7.75: return None
    landings=[]
    kind='straight'
    if turn:
        from shapely.affinity import affine_transform
        def place(shape): return affine_transform(shape,[1/9,0,0,-1/9,x,y])
        kind=turn['kind']
        hole=place(turn['opening'])
        parts=[]
        for i,(bounds,(rx,ry),count) in enumerate(turn['flights']):
            parts.append(dict(poly=ring(place(box(*bounds))),run_dir=[rx,-ry],steps=count+1,
                              base_step=0 if not i else turn['landings'][-1][1]))
        landings=[dict(poly=ring(place(box(*bounds))),step=step) for bounds,step in turn['landings']]
        flight=unary_union([Polygon(p['poly']) for p in parts+landings])
    else:
        axis,(start,end,lo,hi,cut)=choices[0]
        flight,hole=rect(start,end),rect(cut,end)
        s=1 if end>start else -1
        covered_treads=int(abs(cut-start)/(abs(end-start)/n))+1
        if plate-covered_treads*rise/risers <80: return None
        parts=[dict(poly=ring(flight),run_dir=[s,0] if axis==0 else [0,-s],steps=risers,base_step=0)]
    if not reaches_datum(parts, landings, risers, rise/risers, rise): return None
    source=f'pdf:p{pages[0]},p{pages[1]}:shared-stations+UP+DN+{kind}+enclosure;p{notes["section_page"]}:corroborated-rise'
    for f,p,need in ((lower,pages[0],flight),(upper,pages[1],hole)):
        outline = Polygon(f['outline'])
        if not outline.buffer(2/12).covers(need):
            outline = recover_shell(outline,f['walls'],[Point(l['at']) for l in f['labels']],need)
        if not outline.buffer(2/12).covers(need): return None
        # Recover exact lowercase CAD room titles; keep unmatched anchors so
        # a merged or missing room never silently becomes a passing route.
        from noted_room_text import base_room_labels
        from native_label_ink import false_label_pairs
        page=doc[p-1]
        f['labels'] = base_room_labels(page,f['labels'],(x,y),9,outline)
        protected={o['wall'] for o in f['openings']}
        annotations=false_label_pairs(page,f['walls'],9,(x,y),protected)
        if turn:
            from shapely.geometry import LineString
            from noted_turn import interior_ink_pairs
            from painted_room_faces import painted_partitions
            backing = [LineString([w['a'],w['b']]).buffer(w['t']/2,cap_style='flat')
                       for w in painted_partitions(page,(x,y),9,need.buffer(.2))]
            marks = [(u/9+x,-v/9+y) for u,v in terminal_markers(page,r'UP' if f is lower else r'DN|DOWN')]
            rejected=interior_ink_pairs(f['walls'],parts,protected,backing,marks,
                                        [(p['poly'],p['step']) for p in landings], outline) | annotations
        else:
            rejected=tread_pairs(f['walls'],parts,protected) | annotations
        f['walls']=[w for w in f['walls'] if w['id'] not in rejected]
        f['openings']=[o for o in f['openings'] if o['wall'] not in rejected]
        from noted_leaf_ink import remove_leaf_pairs
        from noted_room_support import offplan_room_leaders
        axes = (a,b) if f is lower else (c,d)
        remove_leaf_pairs(page,f,(x,y),9,segments(page,9)[3],axes)
        leaders = offplan_room_leaders(page,f,(x,y),9,outline)
        from painted_room_faces import backed_partitions
        f['walls'].extend(backed_partitions(page,(x,y),9,outline,f['walls']))
        from noted_room_portals import recover_clipped_portals
        recover_clipped_portals(page,f,(x,y),9,(a,b) if f is lower else (c,d))
        if f is lower:
            from noted_room_portals import preview_underflight_doors
            preview_underflight_doors(f,parts[0],rise/12/risers)
        else:
            from noted_room_text import native_room_labels
            # Keep titles beyond the normal label buffer only if the wall shell
            # independently recovers their floor. Never union title geometry.
            candidates = [l for l in native_room_labels(page,(x,y),9)
                          if l['name']=='bedroom' and 3 < outline.distance(Point(l['at'])) < 5]
            missing = [Point(l['at']) for l in f['labels'] if l['name']=='bedroom' and not outline.covers(Point(l['at']))]
            missing.extend(Point(l['at']) for l in candidates)
            required = hole
            if turn:
                # The cut alone can sit against a false envelope notch and
                # leave no arrival floor. Use the exit as a holdout to choose
                # a wall-derived shell, never as geometry to union into it.
                from shapely.affinity import translate
                rx,ry=parts[-1]['run_dir']
                bank=Polygon(parts[-1]['poly'])
                approach=translate(bank, rx*.75, ry*.75)
                required=hole.union(approach)
            if missing or not outline.buffer(2/12).covers(required):
                outline = recover_shell(outline,f['walls'],missing,required)
            f['labels'].extend(l for l in candidates if outline.covers(Point(l['at']))
                               and not any(k['text'].casefold()==l['text'].casefold()
                                           and Point(k['at']).distance(Point(l['at']))<.12
                                           for k in f['labels']))
        outdoor = []
        if f is lower:
            from noted_entry_patio import restore_entry_patio
            outline, outdoor = restore_entry_patio(doc,f,outline)
            if not outdoor:
                from noted_room_text import annotate_option_references
                annotate_option_references(page,f,(x,y),9)
        f['outline']=ring(outline)
        f['rooms']=room_faces(outline,f['walls'],[l for l in f['labels'] if l['name']!='porch'],[],p-1,f['level']) + outdoor
        f.pop('uncounted_floor_faces',None)
        if f is upper: cut_room_void(f,hole)
        from noted_room_support import bind_closet_leaders, bind_offplan_leaders
        bind_closet_leaders(page,f,(x,y),9)
        bind_offplan_leaders(f, leaders)
        classify_floor_inventory(f)
        f.pop('stair_unresolved',None)
    upper.update(z=rise/12, datum_src=source, registration_src=source, stair_openings=[dict(poly=ring(hole),src=source)])
    stair=dict(id=f'noted-{kind}',up_to=upper['level'],risers=risers,rise_inches=rise,
               riser_inches=rise/risers,flights=parts,landings=landings,poly=ring(hole),src=source)
    lower.update(preview_cap_faces=preview_cap_faces(lower['outline'],upper['stair_openings']),stairs=[stair])
    lower.update(complete_support(lower | dict(raster_page=pages[0])))
    upper.update(complete_support(upper | dict(raster_page=pages[1],floor_voids=upper['stair_openings'])))
    from noted_clearance import landing_check, landing_wall_faces, stair_headroom
    face_checks = []
    if landings:
        for i, part in enumerate(parts):
            landing = landings[min(i, len(landings)-1)]
            face_checks.append(dict(flight=i+1, by_sheet={str(p): landing_wall_faces(
                part, landing, f['walls'], i==0, f['openings'])
                for p,f in zip(pages,(lower,upper))}))
    clearance = dict(source_pages=[*pages, notes['section_page']],
                     landings=landing_check(turn,(c,d),pages,9) if turn else [],
                     modeled_wall_faces=face_checks,
                     headroom=stair_headroom(stair,hole,Polygon(upper['outline'])))
    return model | dict(floors=[lower,upper],roofless_preview=True,release_ready=False,
                        stair_clearance=clearance)
