"""Compile reviewed permit roof evidence in local floor coordinates."""
from copy import deepcopy
from statistics import mean

import pymupdf
from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from city_plans import sha
from permit_roof import area_diagram, check_shell, height, plane, roof_fragments
from scene_registration import fit_floor_walls
from roof_record_sets import (BANISTER, BANISTER_LOWER, BANISTER_PATHS, BANISTER_UPPER,
                              HANK, HANK_CANOPIES, HANK_DORMERS, HANK_FACETS, LAYOUTS)


def sheet_origin(doc, cfg, floor):
    page = doc[cfg['floor_page']-1]
    picks = []
    for name in cfg['labels']:
        labels = [l for l in floor['labels'] if l['text']==name]
        if len(labels)!=1:
            raise ValueError(f'Roof sheet registration: missing or ambiguous floor label {name}')
        x,y=labels[0]['at']; dx,dy=cfg['sheet_delta']
        picks.append([(0.5*(r.x0+r.x1)-18*x+dx,0.5*(r.y0+r.y1)+18*y+dy)
                      for r in page.search_for(name)])
    matches=[(a,b) for a in picks[0] for b in picks[1] if Point(a).distance(Point(b))<.8]
    if len(matches)!=1:
        raise ValueError('Roof sheet registration: floor labels do not agree')
    return tuple(map(mean,zip(*matches[0])))


def project_facets(doc, key, xy):
    cfg=LAYOUTS[key]
    src=f"pdf:p{cfg['page']}:roof plan; pdf:p{','.join(map(str,cfg['elevations']))}:elevations"
    out, tiers = [], []
    def add(name, points, gradient, station, z0, tier):
        gx,gy=gradient
        coords=[]
        for x,y in points:
            u,v=xy(x,y)
            coords.append((round(u,6),round(v,6),round(z0+(gx*x+gy*y-station)/18,6)))
        out.append(dict(name=name, src=src, pitch=(gx**2+gy**2)**.5, vertices=coords))
        tiers.append(tier)
    if key == BANISTER:
        paths=[LineString([tuple(a),tuple(b)]) for d in doc[6].get_drawings() if d['seqno'] in BANISTER_PATHS
               for op,*pts in d['items'] if op=='l' for a,b in [pts] if abs(a-b)>1]
        cells=list(polygonize(unary_union([set_precision(p,.12) for p in paths])))
        # p11 682.2 first-floor datum / 268.2 upper eave; p10
        # 710.8 first-floor datum / 497.8 at the lower roof edge.
        for tier,rows,z in [(1,BANISTER_UPPER,23.0),(0,BANISTER_LOWER,11.8333)]:
            for x,y,gx,gy,s in rows:
                matches = [p for p in cells if p.contains(Point(x,y))]
                if len(matches) != 1:
                    raise ValueError(f'No unique roof face at sheet point {(x,y)}')
                poly = matches[0]
                # The north garage hip is not drawn at 45° in plan. Keep
                # the vector valley station and solve the shallow north face
                # from the drawn ridge endpoint rather than opening a seam.
                pitch = .125 if tier or (x,y)!=(1781,381) else .125*(2002.04-1781)/(482.12-279.80)
                add(f'{"Upper" if tier else "Lower"} hip',poly.exterior.coords[:-1],(gx*pitch,gy*pitch),
                    (gx or gy)*s*pitch,z,tier)
        if len(out)!=len(cells):
            raise ValueError('Roof plan has an unmapped face')
    else:
        for name,points,(gx,gy),station,z in HANK_FACETS:
            mass=name.split()[0]
            add(name,points,(gx,gy),(gx or gy)*station,z,{'west':2,'central':3,'east':4,'master':5}[mass])
    return out,tiers


def hank_additions(xy, facets, upper_ffe):
    """Shed dormers replace part of their host; canopies are independent lower skins."""
    parent = next(f for f in facets if f['name']=='east gable north')
    equation = plane(parent['vertices'])
    source = 'pdf:p8:A6 roof layout; pdf:p6:A4 right elevation'
    skins, cheeks = [], []
    def quad(x0,y0,x1,y1):
        return [xy(x,y) for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]
    def skin(name, points, fn, pitch, src):
        return dict(name=name, src=src, pitch=pitch,
                    vertices=[(round(x,6),round(y,6),round(fn((x,y)),6)) for x,y in points])
    front, outer, back = 780.92, 783.92, 902.32
    eave = (691.76-332.94)/18
    # The elevation's eave and the drawn pitch break control the shed plane.
    # The traced parent is provisional; join it at the actual plane intersection
    # near the drawn break so no overlapping roof strips remain visible.
    def dormer(p):
        return eave + (xy(0,outer)[1]-p[1])/3
    z0 = dormer(xy(0,front))-height(equation,xy(1453,front))
    z1 = dormer(xy(0,back))-height(equation,xy(1453,back))
    join = front + (back-front)*z0/(z0-z1)
    if not outer < join <= back:
        raise ValueError('Dormer roof does not intersect the host within its A6 footprint')
    intervals = [1425.50, *(v for pair in HANK_DORMERS for v in pair), 1791.50]
    for i,(x0,x1) in enumerate(zip(intervals,intervals[1:])):
        start = join if i%2 else front
        skins.append(skin(parent['name'],quad(x0,start,x1,1008.17),
                          lambda p:height(equation,p),1,parent['src']))
        if not i%2:
            continue
        n = (i+1)//2
        skins.append(skin(f'Shed dormer {n}',quad(x0,outer,x1,join),dormer,1/3,source))
        for x in (x0,x1):
            a,b = xy(x,outer),xy(x,join)
            lo,hi=height(equation,a),dormer(a)
            # Triangle with one collapsed endpoint at the pitch break.
            cheeks.append(dict(name=f'Dormer cheek {n}',src=source,
                               vertices=[(*a,lo),(*b,dormer(b)),(*b,dormer(b)),(*a,hi)]))
        a,b=xy(x0,outer),xy(x1,outer)
        # Measured 7.51 pt fascia on the right elevation, not a solid infill
        # across the window locations. Window detailing is separate.
        cheeks.append(dict(name=f'Dormer fascia {n}',src=source,
                           vertices=[(*a,eave-7.51/18),(*b,eave-7.51/18),(*b,eave),(*a,eave)]))
    # A6 path 54: the 3:12 cricket replaces the low corner of the master
    # slope. Share the traced diagonal valley at the exact parent elevations.
    master = next(f for f in facets if f['name']=='master gable west')
    master_eq = plane(master['vertices'])
    a, b, c = (xy(*p) for p in ((858.50,404.58),(858.50,732.92),(942.50,732.92)))
    from math import dist, sqrt
    dz = height(master_eq,c)-height(master_eq,a)
    run = dist(a,c)
    tangent = ((c[0]-a[0])/run,(c[1]-a[1])/run)
    normal = (-tangent[1],tangent[0])
    gradient = dz/run
    if abs(gradient)>=.25:
        raise ValueError('A6 cricket cannot meet the parent valley at 3:12')
    cross = sqrt(.25**2-gradient**2)
    def cricket(p):
        delta=(p[0]-a[0],p[1]-a[1])
        return height(master_eq,a) + gradient*sum(x*y for x,y in zip(delta,tangent)) + cross*sum(x*y for x,y in zip(delta,normal))
    # Split both valley edges where the diagonal meets the x=933.50
    # notch in the parent, so the renderer and seam check use shared vertices.
    d = xy(933.50,404.58+(732.92-404.58)*(933.50-858.50)/84)
    ring = [xy(*p) for p in [(858.50,381.92),(1033.25,381.92),(1033.25,720.55),
                            (1006.62,693.92),(933.50,693.92)]]
    trimmed_master = skin(master['name'],[*ring,d,a],lambda p:height(master_eq,p),1,master['src'])
    faceted = [trimmed_master if f is master else f for f in facets if f is not parent] + skins
    faceted.append(skin('Balcony cricket',[a,b,c,d],cricket,.25,'pdf:p8:A6 path 54 and 3:12 cricket callout'))
    # A6 path 54 jog over the three-window bay; A4 left elevation path
    # 450 gives the outer eave and the 10.08 pt vertical fascia.
    projection = [(1219.25,1091.42),(1399.25,1091.42),(1399.25,1097.42),
                  (1408.25,1097.42),(1408.25,1169.42),(1205.00,1169.42),
                  (1205.00,1151.42),(1210.25,1151.42),(1210.25,1163.42),
                  (1219.25,1163.42)]
    eave = upper_ffe+(1186.90-958.38)/18
    side = skin('Side eave projection',[xy(*p) for p in projection],
                lambda p:eave+p[1]-xy(0,1169.42)[1],1,
                'pdf:p8:A6 path 54, 12:12 slope; pdf:p6:A4 left elevation eave and fascia')
    side['thickness'] = 10.08/18
    faceted.append(side)
    # The A4 elevation draws a vertical return at the raised projection.
    # Close its uphill edge against the two neighboring roof tiers, but do
    # not close the outer eave or fill its wall's three window openings.
    shore = Polygon([v[:2] for v in side['vertices']])
    side_eq = plane(side['vertices'])
    returns = {}
    for neighbor in [f for f in facets if f['name'] in ('central gable south','east gable south')]:
        adjacent = Polygon([v[:2] for v in neighbor['vertices']])
        eq = plane(neighbor['vertices'])
        shared = shore.boundary.intersection(adjacent.boundary)
        for edge in getattr(shared,'geoms',[shared]):
            if edge.geom_type!='LineString' or edge.length<.01:
                continue
            p,q=edge.coords[0],edge.coords[-1]
            # Connect to the underside instead of duplicating the fascia.
            h,k=(height(side_eq,v)-side['thickness'] for v in (p,q))
            j,l=(height(eq,v) for v in (p,q))
            if min(h-j,k-l)>.01:
                key = tuple(sorted((p,q)))
                # Start above the existing tier wall where two lower slopes
                # share this station, rather than repeating its upper skin.
                if key not in returns or j+l > sum(v[2] for v in returns[key]['vertices'][:2]):
                    returns[key] = dict(name='Side eave return',src=side['src'],vertices=[(*p,j),(*q,l),(*q,k),(*p,h)])
    cheeks.extend(returns.values())
    for name, bounds, (gx,gy), station, z in HANK_CANOPIES:
        anchor = xy(station,0)[0]
        canopy = skin(name,quad(*bounds),lambda p:z+gx*(p[0]-anchor),abs(gx),
                      'pdf:p8:A6 roof layout and 8:12 pitch; pdf:p5:A3 eave, fascia and FFE')
        # A3 outer fascia: rear y=1206.35–1214.91, front y=469.13–477.69.
        # Preserve the top skin and build down to the drawn underside; that
        # underside at the high edge overlaps the existing ground-floor wall.
        faceted.append({**canopy, 'thickness':8.56/18})
    return faceted, cheeks


def roof_closures(facets, tiers, floors):
    """Close documented faces against the same planes used for the roof skin."""
    shapes=[Polygon([(x,y) for x,y,_ in f['vertices']]) for f in facets]
    eqs=[plane(f['vertices']) for f in facets]
    walls,steps=[],[]
    for i,(shape,eq) in enumerate(zip(shapes,eqs)):
        for j in range(i):
            common=shape.boundary.intersection(shapes[j].boundary)
            for edge in getattr(common,'geoms',[common]):
                if edge.geom_type!='LineString' or edge.length<.01: continue
                a,b=edge.coords[0],edge.coords[-1]
                z=[height(eq,p) for p in (a,b)]; w=[height(eqs[j],p) for p in (a,b)]
                if max(abs(u-v) for u,v in zip(z,w))<1/12: continue
                if tiers[i]==tiers[j]: continue
                steps.append((a,b))
                d0,d1=z[0]-w[0],z[1]-w[1]
                pieces=[(a,b,z,w)]
                if d0*d1<0:
                    t=d0/(d0-d1); m=tuple(x+(y-x)*t for x,y in zip(a,b)); h=height(eq,m)
                    pieces=[(a,m,[z[0],h],[w[0],h]),(m,b,[h,z[1]],[h,w[1]])]
                for p,q,hi,lo in pieces:
                    if sum(hi)<sum(lo): hi,lo=lo,hi
                    walls.append(dict(vertices=[(*p,lo[0]),(*q,lo[1]),(*q,hi[1]),(*p,hi[0])],
                                      src=facets[i]['src'],name='Roof tier wall'))
    # Roof/attic closure uses the floor wall location, not the eave fascia.
    for i,fl in enumerate(floors):
        z0=fl['z']+fl['ceiling']
        for wall in fl['walls']:
            if not wall.get('exterior'): continue
            a,b=wall['a'],wall['b']; segment=LineString((a,b))
            if segment.length<.05: continue
            for j,shape in enumerate(shapes):
                if (tiers[j] if tiers[j]<2 else 1)!=i: continue
                edge=segment.intersection(shape)
                if edge.geom_type!='LineString' or edge.length<.1: continue
                a,b=edge.coords[0],edge.coords[-1]
                za,zb=(height(eqs[j],p) for p in (a,b))
                if max(za,zb)<=z0+.005:continue
                if za<z0 or zb<z0:
                    t=(z0-za)/(zb-za); cross=tuple(x+(y-x)*t for x,y in zip(a,b))
                    if za<z0:a,za=cross,z0
                    else:b,zb=cross,z0
                walls.append(dict(vertices=[(*a,z0),(*b,z0),(*b,zb),(*a,za)],
                                  src=f"{wall['src']}; {facets[j]['src']}",name='Upper wall to roof'))
    return walls,steps


def wall_poke_checks(facets, tiers, floors, tolerance=1/12):
    """Check existing wall tops against the roof, not just generated closures."""
    skins = [(Polygon([(x,y) for x,y,_ in f['vertices']]), plane(f['vertices']), min(t,1))
             for f,t in zip(facets,tiers)]
    errors = []
    for level,floor in enumerate(floors):
        top = floor['z'] + floor['ceiling']
        for wall in floor['walls']:
            if not wall.get('exterior'):
                continue
            line = LineString((wall['a'],wall['b']))
            excess = 0
            for poly,eq,tier in skins:
                if tier != level:
                    continue
                edge = line.intersection(poly)
                for part in getattr(edge,'geoms',[edge]):
                    if part.geom_type == 'LineString' and part.length > tolerance:
                        excess = max(excess, top - min(height(eq,p) for p in part.coords))
            if excess > tolerance:
                errors.append(f"{wall['id']}: wall top above roof by {excess*12:.1f} in")
    return errors


def compile_permit_roof(file, house):
    key=sha(file)
    cfg=LAYOUTS.get(key)
    if not cfg: return None
    with pymupdf.open(file) as doc:
        floor = next((fl for fl in house['floors'] if fl.get('outline_src','').startswith(f"pdf:p{cfg['floor_page']}:")), None)
        if floor is None:
            raise ValueError('Roof registration: expected floor sheet unavailable')
        x0,y0=sheet_origin(doc,cfg,floor); xy=lambda x,y: ((x-x0)/18,(y0-y)/18)
        facets,tiers=project_facets(doc,key,xy)
        walls,steps=roof_closures(facets,tiers,house['floors'])
        outline=unary_union([Polygon([(x,y) for x,y,_ in f['vertices']]) for f in facets])
        if outline.geom_type!='Polygon':raise ValueError('Disconnected roof plan')
        errors=check_shell(list(outline.exterior.coords),facets,walls,step_seams=steps)
        limitations=[]
        wall_conflicts = wall_poke_checks(facets, tiers, house['floors'])
        if key==HANK:
            facets, dormer_walls = hank_additions(xy, facets, house['floors'][1]['z'])
            walls.extend(dormer_walls)
            canopy_names = {row[0] for row in HANK_CANOPIES}
            errors.extend(roof_fragments(facets, step_seams=steps,
                                        supported=[i for i,f in enumerate(facets) if f['name'] in canopy_names]))
            limitations.append('Hank: dormer pitch-break station and other lower roof profiles not fully reconciled to A6')
            # Keep the parent roof available for review, not as an accepted
            # shell. Some contacts depend on the missing subsidiary roofs.
            limitations.extend(wall_conflicts)
        else:
            errors.extend(wall_conflicts)
            # Independent maximum roofline from the p11 upper view, measured
            # from the first-floor datum, not from the plan-plane parameters.
            ridge=(682.2-231.9)/18
            peak=max(z for f in facets for _,_,z in f['vertices'])
            if abs(ridge-peak)>.25:
                errors.append(f'Ridge height differs from p11 by {abs(ridge-peak)*12:.2f} in')
        areas=area_diagram(doc[2],4.5) if key==BANISTER else []
    return dict(facets=facets,walls=walls,errors=errors,limitations=limitations,areas=areas)


def registered_area(row, floor):
    """Recover a labeled footprint in the registered floor frame, without stretching it."""
    diagram = Polygon([(x/4.5, -y/4.5) for x,y in row['outline']])
    fit, audit = fit_floor_walls(floor['walls'], diagram)
    o = fit((0,0)); u = fit((1,0)); v = fit((0,1))
    points = [tuple(sum((p[i]-o[i])*(axis[i]-o[i]) for i in range(2))
                    for axis in (u,v)) for p in diagram.exterior.coords]
    return Polygon(points), audit


def story_band(lower, upper, outline, source):
    """Structural envelope between sourced plate and upper FFE, minus the stair void."""
    bottom, top = lower['z'] + lower['ceiling'], upper['z']
    if not upper.get('datum_src') or not upper.get('registration_src') or top <= bottom:
        raise ValueError('Story band requires ordered, registered permit datums')
    if lower.get('stairs') and not upper.get('stair_openings'):
        raise ValueError('Story band requires a registered stair cut')
    cut = unary_union([Polygon(row['poly']) for row in upper.get('stair_openings', [])])
    sections = outline.difference(cut)
    return dict(level=upper['level'], bottom=bottom, top=top, src=f"{source}; {upper['datum_src']}",
                sections=[dict(poly=list(p.exterior.coords)[:-1],
                               holes=[list(r.coords)[:-1] for r in p.interiors])
                          for p in getattr(sections,'geoms',[sections]) if p.geom_type=='Polygon' and p.area>0])


def reconcile_ground(areas, floor, to_site, site_shape):
    """Locate permit category outlines with floor-wall controls, not area alone."""
    enclosed = [r for r in areas if r['kind'] in ('conditioned','garage')]
    if {r['kind'] for r in enclosed}!={'conditioned','garage'} or not all(r['outline'] for r in enclosed):
        return None
    local = lambda ring: [(x/4.5,-y/4.5) for x,y in ring]
    diagram=unary_union([Polygon(local(r['outline'])) for r in enclosed])
    if diagram.geom_type != 'Polygon' or diagram.interiors:
        return None
    diagram_fit,audit=fit_floor_walls(floor['walls'],diagram)
    # The diagram registers to the floor by a rigid affine fit. Invert its
    # orthonormal basis rather than scaling the slab to match a total.
    o=diagram_fit((0,0)); u=diagram_fit((1,0)); v=diagram_fit((0,1))
    inverse=lambda p: tuple(sum((p[i]-o[i])*(b[i]-o[i]) for i in range(2)) for b in (u,v))
    def mapped(ring): return Polygon([to_site(inverse(p)) for p in ring])
    model=mapped(diagram.exterior.coords)
    raw=Polygon([to_site(p) for p in floor['outline']]).buffer(0)
    classifications, exterior = [], []
    for row in areas:
        shape = mapped(local(row['outline'])) if row['outline'] else None
        if shape is not None and row['kind'] in ('covered_porch','uncovered_patio'):
            exterior.append(shape)
        classifications.append(dict(kind=row['kind'], src=row['src'], written_sqft=row['written_sqft'],
            measured_sqft=row['measured_sqft'],
            parser_overlap_sqft=round(shape.intersection(raw).area,2) if shape is not None else None,
            site_overlap_sqft=round(shape.intersection(site_shape).area,2) if shape is not None else None))
    outdoor = unary_union(exterior)
    parser_extra, site_extra = raw.difference(model), site_shape.difference(model)
    return model,dict(categories=classifications, wall_fit=audit,
                      enclosed_vector_sqft=round(model.area,2),
                      parser_extra_sqft=round(parser_extra.area,2),
                      parser_extra_unclassified_sqft=round(parser_extra.difference(outdoor).area,2),
                      parser_missing_sqft=round(model.difference(raw).area,2),
                      site_extra_sqft=round(site_extra.area,2),
                      site_extra_unclassified_sqft=round(site_extra.difference(outdoor).area,2),
                      site_missing_sqft=round(model.difference(site_shape).area,2))


def place_roof(evidence, transform, dz):
    evidence=deepcopy(evidence)
    for row in evidence['facets']+evidence['walls']:
        row['vertices']=[[*transform((x,y)),round(z+dz,6)] for x,y,z in row['vertices']]
    return evidence
