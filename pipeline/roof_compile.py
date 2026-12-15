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


def hank_additions(doc, xy, facets, upper_ffe):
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
    face = 792.92  # A6 path 71, registered to A2 jambs
    members = []
    def panel(name,a,b,lo,hi,material=None):
        if hi<=lo:
            return
        cheeks.append(dict(name=name,src=source,vertices=[(*a,lo),(*b,lo),(*b,hi),(*a,hi)],
                           **({'material':material} if material else {})))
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
    right_paths={p['seqno']:p for p in doc[5].get_drawings()}
    plan_paths={p['seqno']:p for p in doc[3].get_drawings()}
    if abs(dormer(xy(0,join))-(691.76-right_paths[2787]['rect'].y0)/18)>.03:
        raise ValueError('Dormer pitch break does not match A4')
    intervals = [1425.50, *(v for pair in HANK_DORMERS for v in pair), 1791.50]
    for i,(x0,x1) in enumerate(zip(intervals,intervals[1:])):
        start = join if i%2 else front
        skins.append(skin(parent['name'],quad(x0,start,x1,1008.17),
                          lambda p:height(equation,p),1,parent['src']))
        if not i%2:
            continue
        n = (i+1)//2
        skins.append(skin(f'Shed dormer {n}',quad(x0,outer,x1,join),dormer,1/3,source))
        lower=(691.76-420.74)/18
        fascia_depth=7.51/18
        for x in (x0,x1):
            # A6 separates the overhang from the wall plane. The cheek
            # meets the face down to its sill band and closes at the pitch break.
            a,b=xy(x,face),xy(x,join)
            z=dormer(b)
            cheeks.append(dict(name=f'Dormer cheek {n}',src=source,
                               vertices=[(*a,lower),(*b,z),(*b,z),(*a,dormer(a))]))
            p=xy(x,outer)
            cheeks.append(dict(name=f'Dormer fascia return {n}',src=source,material='roof',
                               vertices=[(*p,eave-fascia_depth),(*a,dormer(a)-fascia_depth),
                                         (*a,dormer(a)),(*p,eave)]))
        a,b,c,d=quad(x0,outer,x1,face)
        panel(f'Dormer fascia {n}',a,b,eave-fascia_depth,eave,'roof')
        cheeks.append(dict(name=f'Dormer soffit {n}',src=source,material='roof',
                           vertices=[(*p,dormer(p)-fascia_depth) for p in (a,b,c,d)]))
        # The full-height wall parser cannot represent windows that span the
        # parent eave. Model the actual raised face at the A6 wall plane,
        # using the A2 jamb span and independently matched A4 frame heights.
        frame_rect=right_paths[(2803,2784,2786)[n-1]]['rect']
        plan_rect=plan_paths[(239,250,165)[n-1]]['rect']
        left=x0+frame_rect.x0-(478.72+108*(n-1))
        right=left+plan_rect.width
        if abs(plan_rect.width-frame_rect.width)>.12:
            raise ValueError('Dormer plan jambs and A4 frame disagree')
        sill,head=(691.76-409.39)/18,(691.76-346.01)/18
        peak=dormer(xy(0,face))
        points=[xy(x,face) for x in (x0,left,right,x1)]
        a,l,r,b=points
        panel(f'Dormer face {n}',a,l,lower,peak)
        panel(f'Dormer face {n}',r,b,lower,peak)
        panel(f'Dormer sill {n}',l,r,lower,sill)
        panel(f'Dormer lintel {n}',l,r,head,peak)
        panel(f'Dormer window {n}',l,r,sill,head,'glass')
        frame=3/18
        for edge in (l,r):
            other=(edge[0]+(frame if edge==l else -frame),edge[1])
            panel(f'Dormer jamb {n}',edge,other,sill,head,'metal_black')
        for lo,hi in ((sill,sill+frame),(head-frame,head),((sill+head)/2-.036,(sill+head)/2+.036)):
            panel(f'Dormer rail {n}',(l[0]+frame,l[1]),(r[0]-frame,r[1]),lo,hi,'metal_black')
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
    cricket_src='pdf:p8:A6 path 54 and 3:12 cricket callout; pdf:p6:A4 master roof profile'
    faceted.append(skin('Balcony cricket',[a,b,c,d],cricket,.25,cricket_src))
    # A6 draws the cricket ending across the lower central roof. The
    # horizontal footprints overlap here, so a shared-boundary detector
    # cannot emit the vertical transition between these two roof tiers.
    central=next(f for f in facets if f['name']=='central gable north')
    central_eq=plane(central['vertices'])
    lower=[height(central_eq,v) for v in (b,c)]
    upper=[cricket(v) for v in (b,c)]
    if min(h-l for h,l in zip(upper,lower))>0:
        cheeks.append(dict(name='Cricket end return',src=cricket_src,
                           vertices=[(*b,lower[0]),(*c,lower[1]),(*c,upper[1]),(*b,upper[0])]))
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
    # The three-window bay is recessed to the A2 outline, not the eave
    # edge. Close above the A4 window heads without covering the glazing.
    side_paths={p['seqno']:p['rect'] for p in doc[5].get_drawings()}
    head=upper_ffe+(1186.90-min(side_paths[n].y0 for n in (465,467,469)))/18
    a,b=xy(1210.25,1151.42),xy(1408.25,1151.42)
    top=height(side_eq,a)-side['thickness']
    cheeks.append(dict(name='Side bay header',src='pdf:p4:A2 path 87; pdf:p6:A4 paths 450,465,467,469; pdf:p8:A6 path 71',
                       vertices=[(*a,head),(*b,head),(*b,top),(*a,top)]))
    # A6 path 54 and A4 path 2794: short shed over the master-side
    # projection. Section arrows indicate an 8:12 fall toward sheet north.
    strip_src='pdf:p8:A6 path 54 and 8:12 arrow; pdf:p6:A4 path 2794 and FFE'
    # The part under the main roof is interior to the roof union; terminate
    # the visible skin at the host rake, not inside the occupied attic.
    strip_y=390.92  # A1 outer wall face (path 566) beneath the rake above
    z_eave=(691.76-547.01)/18
    faceted.append({**skin('Master lower shed',quad(968,363.98,1098.55,strip_y),
        lambda p:z_eave+(xy(0,363.98)[1]-p[1])*2/3,2/3,strip_src),'thickness':8.56/18})
    # A3 panel marks run down the slope. Take their repeated 24-point pitch
    # and their phase from the profile's first panel mark, not a texture scale.
    a3 = {p['seqno']: p for p in doc[4].get_drawings()}
    def metal_finish(canopy, bounds, profile, marks, rear):
        edge = a3[profile]['rect'].x1 if rear else a3[profile]['rect'].x0
        runs = sorted({round(a.x,2) for kind,*pts in a3[marks]['items'] if kind=='l'
                       for a,b in [pts] if abs(a.x-b.x)<.05 and abs(a.y-b.y)>15})
        # Each drawn seam is represented by paired strokes 1.2 pt apart.
        centers = [(a+b)/2 for a,b in zip(runs,runs[1:]) if 1.1<b-a<1.3]
        stations = sorted(bounds[1]+(edge-s if rear else s-edge) for s in centers)
        if len(stations)<3 or not all(bounds[1]<s<bounds[3] for s in stations):
            raise ValueError('A3 metal panel marks do not register to the awning')
        return {**canopy, 'thickness':8.56/18,'material':'awning_metal',
                'panel_seams': [(s-bounds[1])/(bounds[3]-bounds[1]) for s in stations],
                'src': f"{canopy['src']}; pdf:p5:A3 fascia profile {profile} and metal seams {marks}"}
    for name, bounds, (gx,gy), station, z in HANK_CANOPIES:
        anchor = xy(station,0)[0]
        canopy = skin(name,quad(*bounds),lambda p:z+gx*(p[0]-anchor),abs(gx),
                      'pdf:p8:A6 roof layout and 8:12 pitch; pdf:p5:A3 eave, fascia and FFE')
        # A3 outer fascia: rear y=1206.35–1214.91, front y=469.13–477.69.
        # Preserve the top skin and build down to the drawn underside; that
        # underside at the high edge overlaps the existing ground-floor wall.
        profile, marks = {'Rear lower canopy 1':(2479,2480), 'Rear lower canopy 2':(2473,2474),
                          'Front lower canopy':(3860,3846)}[name]
        faceted.append(metal_finish(canopy,bounds,profile,marks,gx>0))
        # A6 paths 57/59 and 65/67 draw the two transverse supports for
        # these window awnings. Use the A4 side profile, not ground posts.
        rear = gx>0
        band = ((807.88,813.13),(999.17,1004.42)) if rear else ((909.92,915.17),(1101.17,1106.42))
        if rear:
            band=(band[0] if name.endswith('1') else band[1],)*2
            # A3 shows a short support at both ends of each window canopy;
            # A6 transverse witness marks only show the porch-facing pair.
            band=(band[0],(bounds[3]-12.34,bounds[3]-7.09)) if name.endswith('1') else ((bounds[1]+7.09,bounds[1]+12.34),band[0])
        wall = bounds[2] if rear else bounds[0]
        run = -1 if rear else 1
        for p,q in band:
            x1=wall+run*1.36*18
            center=(p+q)/2
            a,b=xy(wall,center),xy(x1,center)
            canopy_plane=plane(canopy['vertices'])
            top=height(canopy_plane,b)-8.56/18
            profile=[(*a,top-2.7),(*b,top-.41),(*b,top),(*a,top-2.17)]
            members.append(dict(name=name+' knee brace',src='pdf:p8:A6 paths 57–68; pdf:p6:A4 paths 263/481 and 1602/2859; pdf:p5:A3 end stations',
                                vertices=profile,width=(q-p)/18,material='wood_black'))
    # A3 draws an additional pair over the upper window groups. The front
    # shares its lower awning's A6 outline; the rear uses the 222-point run
    # also shown on A6 path 54. A3 controls the top and underside elevations.
    for name,bounds,gx,anchor,z in (
        ('Rear upper awning',(388.25,795.17,433.25,1017.17),2/3,388.25,(1364.42-1004.98)/18),
        ('Front upper awning',(1782.50,900.92,1827.50,1115.42),-2/3,1827.50,(627.19-267.76)/18),
    ):
        x=xy(anchor,0)[0]
        profile, marks = (2467,2459) if gx>0 else (3860,3856)
        canopy = metal_finish(skin(name,quad(*bounds),lambda p:z+gx*(p[0]-x),abs(gx),
          'pdf:p5:A3 upper metal awning; pdf:p8:A6 path 54'),bounds,profile,marks,gx>0)
        faceted.append(canopy)
        # A3 fixes brace stations; A4 supplies the corresponding side profile.
        paths={d['seqno']:d['rect'] for d in doc[4].get_drawings()}
        rear=gx>0
        elevation=2467 if rear else 3860
        edge=paths[elevation].x1 if rear else paths[elevation].x0
        wall=bounds[2] if rear else bounds[0]
        for pick in ((475,478) if rear else (3373,3377)):
            brace=paths[pick]
            station=(brace.x0+brace.x1)/2
            y=bounds[1]+(edge-station if rear else station-edge)
            a,b=xy(wall,y),xy(wall+(-1 if rear else 1)*1.36*18,y)
            top=height(plane(canopy['vertices']),b)-canopy['thickness']
            members.append(dict(name=name+' knee brace',material='wood_black',
                src=f'pdf:p5:A3 paths {pick}/{elevation}; pdf:p6:A4 matching lower brace profile',
                width=brace.width/18,vertices=[(*a,top-2.7),(*b,top-.41),(*b,top),(*a,top-2.17)]))
    return faceted, cheeks, members


def hank_balcony_members(doc, xy, upper_ffe):
    """A1 post stations and A4 deck/beam profile, not engineered framing."""
    plan={r['seqno']:r['rect'] for r in doc[2].get_drawings()}
    elev={r['seqno']:r['rect'] for r in doc[5].get_drawings()}
    members=[]
    def member(name, a, b, low, high, width, material, src):
        a,b=xy(*a),xy(*b)
        members.append(dict(name='Balcony '+name,src=src,material=material,width=width,
                            vertices=[(*a,low),(*b,low),(*b,high),(*a,high)]))
    slab_bottom=upper_ffe-.4  # same datum as the modeled room/deck slab
    beam_bottom=upper_ffe-(elev[2288].y1-elev[1226].y0)/18
    for pick,sign in ((581,-1),(583,1)):
        post=plan[pick]
        center=(post.y0+post.y1)/2
        # Behind the outer post face, carry the wrapped beam into the wall
        # and under the deck edge drawn on A2.
        member('wrapped beam',(post.x0,center+sign*4.5),(853.25,center+sign*4.5),
               beam_bottom,slab_bottom,1,'stucco_white','pdf:p3:A1 post and beam stations; pdf:p6:A4 paths 1226/2288')
        member('post',(post.x0,center),(post.x1,center),0,beam_bottom,post.height/18,
               'wood_light',f'pdf:p3:A1 path {pick}; pdf:p5:A3 and pdf:p6:A4 6X6 PT post')
        members[-1]['grade_contact']=True
    # A2 path 89 spans between these two edges, with a 36 in guard at
    # the open side and a 48 in capped stucco parapet at the master wing.
    a,b=402.92,732.92
    src='pdf:p4:A2 open balcony and guard callouts; pdf:p6:A4 paths 1226/1273'
    for h in (.12,.46,.80,1.14,1.48,1.82,2.16,2.50,2.84):
        member('guard rail',(638.75,a),(638.75,b),upper_ffe+h,upper_ffe+h+.10,.11,'metal_black',src)
    for i in range(4):
        y=a+1.5+(b-a-3)*i/3
        member('guard upright',(638.75,y-1.5),(638.75,y+1.5),upper_ffe,upper_ffe+3,.17,'metal_black',src)
    member('parapet',(853.25+2.625,a),(853.25+2.625,b),upper_ffe,upper_ffe+4,5.25/18,
           'stucco_white','pdf:p4:A2 path 1386 and 4 ft wall callout')
    return members


# Keep generated attic edges off the roof depth plane (0.24 in).
ATTIC_CLEARANCE = .02


def wall_roof_returns(segment, skins, bottom, src, *, clearance=ATTIC_CLEARANCE):
    """Close a documented wall station against each crossing roof plane."""
    for shape,eq,roof_src in skins:
        hit=segment.intersection(shape)
        for edge in getattr(hit,'geoms',[hit]):
            if edge.geom_type!='LineString' or edge.length<.02:
                continue
            a,b=edge.coords[0],edge.coords[-1]
            za,zb=(height(eq,p)-clearance for p in (a,b))
            if max(za,zb)<=bottom+.005:
                continue
            if min(za,zb)<bottom:
                t=(bottom-za)/(zb-za)
                cross=tuple(x+(y-x)*t for x,y in zip(a,b))
                if za<bottom:
                    a,za=cross,bottom
                else:
                    b,zb=cross,bottom
            yield dict(vertices=[(*a,bottom),(*b,bottom),(*b,zb),(*a,za)],
                       src=f'{src}; {roof_src}',name='Upper wall to roof')


def roof_closures(facets, tiers, floors, reviewed_runs=(), *, clearance=0, split_wall_runs=False):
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
                if split_wall_runs:
                    walls.extend(wall_roof_returns(segment,[(shape,eqs[j],facets[j]['src'])],
                                                   z0,wall['src'],clearance=clearance))
                    continue
                edge=segment.intersection(shape)
                if edge.geom_type!='LineString' or edge.length<.1: continue
                a,b=edge.coords[0],edge.coords[-1]
                za,zb=(height(eqs[j],p)-clearance for p in (a,b))
                if max(za,zb)<=z0+.005:continue
                if za<z0 or zb<z0:
                    t=(z0-za)/(zb-za); cross=tuple(x+(y-x)*t for x,y in zip(a,b))
                    if za<z0:a,za=cross,z0
                    else:b,zb=cross,z0
                walls.append(dict(vertices=[(*a,z0),(*b,z0),(*b,zb),(*a,za)],
                                  src=f"{wall['src']}; {facets[j]['src']}",name='Upper wall to roof'))
    for segment,src in reviewed_runs:
        walls.extend(wall_roof_returns(segment,[(shape,eq,f['src']) for shape,eq,f in zip(shapes,eqs,facets)],
                                       floors[-1]['z']+floors[-1]['ceiling'],src))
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


from framed_roof import check_subset as check_framed_subset, install as install_framed_roof


def compile_permit_roof(file, house):
    key=sha(file)
    from stepped_permit_roof import HERNDON, compile_herndon
    if key == HERNDON:
        with pymupdf.open(file) as doc:
            return compile_herndon(doc,house)
    cfg=LAYOUTS.get(key)
    if not cfg:
        from auto_permit_roof import compile_auto_roof
        with pymupdf.open(file) as doc:
            return compile_auto_roof(doc, house)
    with pymupdf.open(file) as doc:
        floor = next((fl for fl in house['floors'] if fl.get('outline_src','').startswith(f"pdf:p{cfg['floor_page']}:")), None)
        if floor is None:
            raise ValueError('Roof registration: expected floor sheet unavailable')
        x0,y0=sheet_origin(doc,cfg,floor); xy=lambda x,y: ((x-x0)/18,(y0-y)/18)
        facets,tiers=project_facets(doc,key,xy)
        reviewed_runs=[]
        if key==HANK:
            # The A2 envelope and wall faces 148/533 establish both end
            # walls. They are parsed as interior alongside the triple windows.
            for u,v,w,path in [(435.87,732.92,1079.42,148),(1779.87,792.92,1151.42,533)]:
                reviewed_runs.append((LineString([xy(u,v),xy(u,w)]),f'pdf:p4:A2 outline 87 and end-wall faces {path}; pdf:p5:A3 gable profiles'))
        walls,steps=roof_closures(facets,tiers,house['floors'],reviewed_runs,
                             clearance=ATTIC_CLEARANCE if key==HANK else 0)
        outline=unary_union([Polygon([(x,y) for x,y,_ in f['vertices']]) for f in facets])
        if outline.geom_type!='Polygon':raise ValueError('Disconnected roof plan')
        errors=check_shell(list(outline.exterior.coords),facets,walls,step_seams=steps)
        limitations=[]
        wall_conflicts = wall_poke_checks(facets, tiers, house['floors'])
        members=[]
        if key==HANK:
            facets, dormer_walls, members = hank_additions(doc, xy, facets, house['floors'][1]['z'])
            walls.extend(dormer_walls)
            members.extend(hank_balcony_members(doc, xy, house['floors'][1]['z']))
            canopy_names = {row[0] for row in HANK_CANOPIES} | {'Master lower shed','Rear upper awning','Front upper awning'}
            errors.extend(roof_fragments(facets, step_seams=steps,
                                        supported=[i for i,f in enumerate(facets) if f['name'] in canopy_names]))
            # A1 path 97 defines the tall master-wing wall independently of
            # A2's conditioned floor outline. Follow its documented runs;
            # the lower shed replaces the infill under its own span.
            master_skins=[(Polygon([p[:2] for p in f['vertices']]),plane(f['vertices']),f['src'])
                          for f in facets if f['name'].startswith(('master','Balcony cricket'))]
            master_src='pdf:p3:A1 exterior run 97; pdf:p6:A4 master gable and walls'
            # At the cricket, A6 draws the roof endpoint 5.25 pt inside
            # the structural face. Continue the wall to the underside and
            # return the horizontal soffit across that narrow registration.
            from shapely.affinity import translate
            dx=5.25/18
            west=[]
            for poly,eq,src in master_skins:
                west.append((translate(poly,xoff=-dx), (eq[0],eq[1],eq[2]+eq[0]*dx),src))
            start=house['floors'][0]['z']+house['floors'][0]['ceiling']
            # A1 path 97 turns at y=390.918, not at the inset
            # framing line at y=402.92: the first foot was exposed.
            run=LineString([xy(853.25,390.918),xy(853.25,732.92)])
            for row in wall_roof_returns(run,west,start,master_src):
                walls.append(row)
                a,b=row['vertices'][3],row['vertices'][2]
                walls.append(dict(name='Master eave soffit',src=master_src,
                    material='roof',vertices=[a,b,(b[0]+dx,b[1],b[2]),(a[0]+dx,a[1],a[2])]))
                # This is a zero-thickness roof facet. Close the tiny
                # anti-coincidence clearance at the roofward soffit edge
                # with a vertical face; the soffit itself stays below it.
                p,q=(a[0]+dx,a[1],a[2]),(b[0]+dx,b[1],b[2])
                walls.append(dict(name='Master soffit roof contact',src=master_src,
                    material='roof',vertices=[p,q,(q[0],q[1],q[2]+ATTIC_CLEARANCE),
                                              (p[0],p[1],p[2]+ATTIC_CLEARANCE)]))
            # Across the projecting shed, bring the upper gable face down to
            # the shed head, not down through the projection's eave/window.
            shed=next(f for f in facets if f['name']=='Master lower shed')
            shed_head=height(plane(shed['vertices']),xy(968,390.92))
            # A1 turns at the outside face, but A6 starts the sloped roof
            # at the inset framing line. Close the end of the soffit return
            # against the same registered master plane (not a guessed cap).
            p,q=xy(853.25,390.918),xy(858.50,390.918)
            master_eq=plane(next(f for f in facets if f['name']=='master gable west')['vertices'])
            z=height(master_eq,q)-ATTIC_CLEARANCE
            walls.append(dict(name='Master eave end return',src=master_src,
                              vertices=[(*p,start),(*q,start),(*q,z),(*p,z)]))
            for a,b,base in [((858.5,390.92),(968,390.92),start),
                             ((968,390.92),(1098.55,390.92),shed_head),
                             ((1098.55,390.92),(1213.25,390.92),start),
                             ((1213.25,390.92),(1213.25,548.42),start),
                             ((1213.25,548.42),(1293.5,548.42),start)]:
                walls.extend(wall_roof_returns(LineString([xy(*a),xy(*b)]),master_skins,base,master_src))
            # A6 exposes the southern gable eave and the front/rear rakes.
            # Use the A4 side-eave fascia depth already carried by the bay.
            # Do not add faces along ridges, shared tier edges or dormer cuts.
            eave = next(f for f in facets if f['name']=='east gable south')
            # Close the A1 garage wall beneath the low eave. It is outside
            # the conditioned A2 outline, so the upper wall parser cannot
            # provide this face. Without it the interior partition caps
            # show through as pale lines in elevated exterior views.
            a1 = next(d for d in doc[2].get_drawings() if d['seqno']==97)
            garage_run, = [(a,b) for kind,*pts in a1['items'] if kind=='l'
                           for a,b in [pts] if abs(a.y-1223.42)<.02 and abs(b.y-1223.42)<.02
                           and abs(a.x-b.x)>350]
            garage_src='pdf:p3:A1 outer face 97; pdf:p6:A4 garage wall below eave; pdf:p8:A6 lower east eave'
            face=LineString([xy(*p) for p in garage_run])
            skin_poly=Polygon([p[:2] for p in eave['vertices']])
            walls.extend({**row,'name':'Garage wall to eave'} for row in wall_roof_returns(
                face,[(skin_poly,plane(eave['vertices']),eave['src'])],start,garage_src,clearance=0))
            # The lower roof wraps the corner. Close the return to the same
            # roof and continue the recessed A1 wall up to the second-floor
            # datum below the A4 three-window bay (leave its glazing open).
            p,q=xy(1408.25,1151.42),xy(1408.25,1223.42)
            walls.extend({**row,'name':'Garage return to eave'} for row in wall_roof_returns(
                LineString([p,q]),[(skin_poly,plane(eave['vertices']),eave['src'])],start,garage_src,clearance=0))
            p,q=xy(853.25,1151.42),xy(1408.25,1151.42)
            upper=house['floors'][1]['z']
            walls.append(dict(name='Recessed wall at floor rim',src='pdf:p3:A1 outer face 97; pdf:p6:A4 interstory datums',
                              vertices=[(*p,start),(*q,start),(*q,upper),(*p,upper)]))
            # Close the lower wall to the central eave where A4 shows stucco
            # on that wall face. At the bay the upper face is recessed; close
            # below the window sills, keeping the three apertures clear.
            recess_src='pdf:p3:A1 outer face 97; pdf:p4:A2 bay outline 87; pdf:p6:A4 eave 450 and bay sills 465/467/469'
            central=next(f for f in facets if f['name']=='central gable south')
            middle=xy(1219.25,1151.42)
            walls.extend({**row,'name':'Central wall below eave'} for row in wall_roof_returns(
                LineString([xy(853.25,1151.42),middle]),
                [(Polygon([v[:2] for v in central['vertices']]),plane(central['vertices']),central['src'])],
                upper,recess_src,clearance=0))
            sills=[d['rect'].y1 for d in doc[5].get_drawings() if d['seqno'] in (465,467,469)]
            bay_bottom=upper+(1186.896-max(sills))/18
            walls.append(dict(name='Wall below bay sills',src=recess_src,
                              vertices=[(*middle,upper),(*q,upper),(*q,bay_bottom),(*middle,bay_bottom)]))
            # The paired front entry caps on A1 bound the exterior face,
            # including the plate-to-roof section over the double door.
            entry_run, = [(a,b) for kind,*pts in a1['items'] if kind=='l'
                          for a,b in [pts] if abs(a.x-1293.5)<.01 and abs(a.x-b.x)<.01
                          and abs(a.y-b.y)>150]
            entry_skins=[(Polygon([v[:2] for v in f['vertices']]),
                          (eq[0],eq[1],eq[2]-f.get('thickness',0)),f['src'])
                         for f in facets if f['name']=='central gable north'
                         for eq in [plane(f['vertices'])]]
            walls.extend({**row,'name':'Front entry wall to roof'} for row in wall_roof_returns(
                LineString([xy(*p) for p in entry_run]),entry_skins,start,
                'pdf:p3:A1 outside face 97 and door caps 238/239; pdf:p8:A6 central roof',clearance=0))
            fascia_src='pdf:p8:A6 outer gable edges; pdf:p6:A4 fascia profile 450'
            for a,b in zip(eave['vertices'],eave['vertices'][1:]+eave['vertices'][:1]):
                # Only the long outer eave (A6 y=1235.42) in this repair.
                if not all(abs(v[1]-xy(0,1235.42)[1])<.00001 for v in (a,b)):
                    continue
                walls.append(dict(name='East gable eave fascia',src=fascia_src,material='roof',
                    vertices=[(a[0],a[1],a[2]-10.08/18),(b[0],b[1],b[2]-10.08/18),b,a]))
            from hank_facade import compile_hank_facades
            dormer_glazing=[row for row in dormer_walls if row.get('material')=='glass']
            walls.extend(compile_hank_facades(doc, house['floors'], facets, dormer_glazing))
            limitations.append('Hank: remaining roof and facade junctions require exterior sightline verification')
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
    return dict(facets=facets,walls=walls,members=members,errors=errors,limitations=limitations,areas=areas)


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
    for row in evidence['facets']+evidence['walls']+evidence.get('members',[])+evidence.get('details',[]):
        row['vertices']=[[*transform((x,y)),round(z+dz,6)] for x,y,z in row['vertices']]
    for band in evidence.get('story_bands',[]):
        band['bottom'] += dz
        band['top'] += dz
        if envelope := band.get('wall_envelope'):
            envelope['poly']=[transform(p) for p in envelope['poly']]
        for section in band['sections']:
            section['poly']=[transform(p) for p in section['poly']]
            section['holes']=[[transform(p) for p in ring] for ring in section['holes']]
    for slab in evidence.get('exterior_slabs',[]):
        slab['poly']=[transform(p) for p in slab['poly']]
        slab['holes']=[[transform(p) for p in ring] for ring in slab['holes']]
        slab['top']+=dz
    return evidence
