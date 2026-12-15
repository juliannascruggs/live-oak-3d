"""Strip swing-leaf ink from inferred solids while retaining painted partitions."""
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union


def remove_leaf_pairs(page, floor, origin, ppf, arcs, axes):
    from parse_plan_pdf import swing_jambs
    from learn.painted_room_faces import painted_partitions

    ox,oy=origin
    def xy(p): return (ox+p.x/ppf,oy-p.y/ppf)
    hosts={o['wall'] for o in floor['openings']}
    doors=[w for w in floor['walls'] if w['id'] in hosts and w['src'].endswith(':swing+jambs')]
    swings=[(arc,hit) for arc in arcs if (hit:=swing_jambs(arc,*axes,ppf,finish_offset=True))]
    leaves=[]
    for d in page.get_drawings():
        if d['type']!='s' or len(d['items'])!=1 or d['items'][0][0]!='qu': continue
        q=d['items'][0][1]
        poly=Polygon([xy(p) for p in (q.ul,q.ur,q.lr,q.ll)])
        if not poly.is_valid: continue
        a,b,c,e=poly.bounds
        if not .06<=min(c-a,e-b)<=.18 or not 1.75<=max(c-a,e-b)<=3.6: continue
        axis=int(e-b>c-a)
        line=LineString([(a,(b+e)/2),(c,(b+e)/2)] if axis==0 else [((a+c)/2,b),((a+c)/2,e)])
        for w in doors:
            host=LineString([w['a'],w['b']])
            if abs(w['a'][axis]-w['b'][axis])>.01: continue
            d0,d1=(host.distance(Point(p)) for p in line.coords)
            if min(d0,d1)>.18 or abs(d0-d1)<1.5: continue
            # A leaf must terminate at the hinge end of a measured aperture,
            # with the quarter swing independently spanning the same leaf.
            tip=Point(line.coords[int(d1>d0)])
            if not any(hit[0]==1-axis
                       and Polygon([xy(p) for p in (arc.tl,arc.tr,arc.br,arc.bl)]).distance(tip)<.16
                       and abs((hit[2]-hit[1])/ppf-host.length)<.04
                       for arc,hit in swings): continue
            leaves.append((poly,line)); break
    if not leaves: return
    scope=unary_union([p.buffer(1.5) for p,_ in leaves])
    paints=painted_partitions(page,origin,ppf,scope)
    kept=[]
    for w in floor['walls']:
        line=LineString([w['a'],w['b']]); t=w['t']
        band=line.buffer(t/2,cap_style='flat')
        if w['id'] in hosts or not w['src'].endswith(':pairs') or not band.area:
            kept.append(w); continue
        if not any(p.intersection(band.buffer(.06)).area>.35*p.area and
                   abs((line.coords[-1][0]-line.coords[0][0])*(l.coords[-1][1]-l.coords[0][1])-
                       (line.coords[-1][1]-line.coords[0][1])*(l.coords[-1][0]-l.coords[0][0]))<.02
                   and band.intersection(p.buffer(.035)).area>.02 for p,l in leaves):
            kept.append(w); continue
        real=[r for r in paints if LineString([r['a'],r['b']]).intersection(band.buffer(.03)).length>.5
              and LineString([r['a'],r['b']]).buffer(r['t']/2,cap_style='flat').intersection(band).area>.08*band.area]
        if w['exterior'] and not real:
            kept.append(w); continue
        # Restore independently painted material, not the mixed leaf/face band.
        for r in real:
            if not any(LineString([q['a'],q['b']]).buffer(.04).covers(LineString([r['a'],r['b']])) for q in floor['walls']+kept):
                kept.append(r | {'id':w['id']+'-'+r['id'],'exterior':w['exterior'],'src':r['src']+';swing-leaf-wall-repair'})
        floor.setdefault('rejected_swing_leaf_pairs', []).append(w['id'])
    floor['walls']=kept
