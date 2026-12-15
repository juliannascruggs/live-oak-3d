"""Owner-specific probes on cold editor geometry, in registered scene feet.

Room anchors are a QA interpretation of the FPG cells, not mesh group names.
Bounds for photo-only furniture are approximate and do not certify photo fidelity.
"""
from shapely.geometry import MultiPoint, Point, LineString, Polygon, box
from shapely.ops import unary_union
from plan_overlay import footprint, TOL


def check(source, rows, overlay):
    results = {}

    def record(key, **checks):
        results[key] = {'pass': all(checks.values()), 'checks': checks}

    def parts(f, region, y):
        return unary_union([footprint(r) for r in rows[f] if r['kind']=='wall'
                            and min(v[1] for v in r['pts']) < y < max(v[1] for v in r['pts'])]).intersection(region)

    def fit(f, name, region):
        return any(r['name'] == name and region.covers(footprint(r).centroid)
                   and footprint(r).area > .04 for r in rows[f] if r['kind']=='fixture')

    def doors(f, *keys):
        return all(overlay['planDoors'][('ground','upper')[f]]['details'].get(k,{}).get('pass',False) for k in keys)

    def wall(f, handles, y):
        actual = parts(f, box(-10,-25,61,5), y).buffer(TOL)
        # Window/door gaps are checked separately against their raw jambs.
        openings = unary_union(list(source.doors(f).values())).buffer(1e-5)
        return all(LineString(source.line(h,f)).difference(openings).difference(actual).length<=TOL for h in handles)

    ground_bath=box(54.17,-12.25,59.17,-.58)
    # FPG 116/117 cross the shower pan beyond the bath's glass divider.
    # Check the actual fixture against that symbol, not the dry-room cell.
    def symbol_bounds(f, *handles):
        return box(*MultiPoint([p for h in handles for p in source.line(h,f)]).bounds)

    def matches_symbol(f, name, *handles):
        target = symbol_bounds(f, *handles)
        return any(r['name'] == name and footprint(r).hausdorff_distance(target) <= TOL
                   for r in rows[f] if r['kind'] == 'fixture')
    powder=box(29.58,-14.9,32.75,-6.17)
    coat=box(33.33,-8.58,35.5,-5.67)
    primary=box(-2.33,-14.92,8.67,3.33)
    west_bath=box(9.08,-14.92,17.75,-3.58)
    east_bath=box(54.25,-14.92,59.25,-3.58)
    # Permit p11 W/D next to Bedroom 02 W.I.C. registers to the FPG
    # cell entered at A28/A2A. The 9D1/9D3 footprint is marked A/C (9D5).
    left, right = (source.line(h, 1)[0][0] for h in ('6DE', '74C'))
    back, front = (source.line(h, 1)[0][1] for h in ('658', '663'))
    laundry = box(left, back, right, front)
    bounds=box(-5,-24,61,5)
    y_up=min(y for r in rows[1] if r['kind']=='wall' for _,y,_ in r['pts'])+4
    # #13: the FPG back run starts past the refrigerator and ends at
    # the return (481). Test the visible base bodies, not the counter
    # or the hidden source body. Photo appearance is checked separately.
    end = round(source.line('481', 0)[0][0], 1)
    frontage = LineString([(13.9, -19.2), (end, -19.2)])
    bodies = [footprint(r) for r in rows[0] if r['kind'] == 'fixture'
              and r.get('cabinetRun') == 'Kitchen/Back base cabinets'
              and r.get('cabinetModule') and r.get('cabinetRole') != 'top']
    fronts = [LineString([(x, -19.2), (X, -19.2)]) for x, z, X, Z in
              (p.bounds for p in bodies) if abs(Z + 19.2) < TOL - 1e-5]
    cabinet_run = bool(bodies) and len(fronts) == len(bodies) and frontage.difference(
        unary_union(fronts).buffer(1e-5)).length < 1e-5
    # Island long axis runs parallel to the back run (photos 009–013).
    record('kitchenFit', noPartition=parts(0,box(25.9,-18.9,27.2,-10),5).area<.01,
           island=any(r['name']=='Island counter' and box(13.5,-16.5,25,-11.5).covers(p)
                      and p.bounds[2]-p.bounds[0]>2*(p.bounds[3]-p.bounds[1]) and p.area>20
                      for r in rows[0] if r['kind']=='fixture' for p in [footprint(r)]),
           cabinetRun=cabinet_run)
    stair=[r for r in rows[0] if r['kind']=='tread']
    start=footprint(stair[0]).centroid if stair else Point()
    finish=footprint(stair[-1]).centroid if stair else Point()
    record('stairCirculation', startsRightOfEntry=bool(stair and start.x>source.doors(0)['28A:28C'].centroid.x and start.y<-2),
           turnsLeft=bool(stair and finish.x<start.x-2),
           outsideBedrooms=bool(stair and all(footprint(r).intersection(box(43.17,-14.92,53.58,-.58)).area<.001 for r in stair)),
           sidePartition=wall(0,('4','5'),4), enclosurePartition=wall(0,('97','98','569','56A'),4))
    ensuite=source.permit_ensuite_opening()
    x,z,X,Z=ensuite.bounds
    centerline=LineString([((x+X)/2,z),((x+X)/2,Z)])
    ensuite_cut=parts(0,ensuite.buffer(-.03),4).area<1e-5
    ensuite_leaf=any(r['kind']=='door' and r.get('source','').startswith('permit:p10') and
                     footprint(r).hausdorff_distance(centerline)<=TOL for r in rows[0])
    record('groundBedroomSuite', doors=doors(0,'280:282'), bedroomToBath=ensuite_cut and ensuite_leaf,
           shower=matches_symbol(0,'Shower pan','116','117'),
           **{k:fit(0,n,ground_bath) for k,n in [('toilet','Toilet bowl'),('vanity','Vanity'),('closet','Bath closet shelving')]})
    record('powderAndCoat', doors=doors(0,'2A2:2A4','2AC:2AE'), shelf=fit(0,'Closet shelf',coat),
           toilet=fit(0,'Toilet bowl',powder), basin=fit(0,'Basin',powder),
           shortReturn=wall(0,('4C','4D','A3','A4','D0','CF'),4))
    living=box(-.6,-23,11.6,2)
    glazing=[footprint(r) for r in rows[0] if r['kind']=='glazing']
    # FPG 444/446 measures the separate 39-in sash, ending 6 in
    # before the continuous patio slider. Check both jambs, not a
    # centroid in the narrow wall pier between the openings.
    sash = symbol_bounds(0, '444', '446')
    _, a, _, b = sash.bounds
    separate_sash = any(r.get('openingId') == 'F1-W11-0' and
                        r.get('facadeWall') == 'Facade 12' and r['kind'] == 'glazing' and
                        p.intersects(sash) and max(abs(p.bounds[1]-a), abs(p.bounds[3]-b)) <= 2/12
                        for r in rows[0] if r['kind'] == 'glazing' for p in [footprint(r)])
    record('livingFit', fireplace=fit(0,'Low firebox',living), desk=fit(0,'Built-in desk top',living),
           skylight=any(r['name']=='Skylight glazing' and min(q[1] for q in r['pts'])>8
                        and any(d['name']=='Built-in desk top' and footprint(r).intersection(footprint(d)).area>2 for d in rows[0]) for r in rows[0]),
           fireplaceLeftWindow=any(p.distance(LineString(source.line('446',0)))<.26 for p in glazing),
           distinctLeftOfSliderWindow=separate_sash)
    record('upperRoomLayout', partitions=wall(1,('650','651','712','713','658','659','655','656','6AB','6AA'),y_up),
           openPrimary=parts(1,primary.buffer(-.25),y_up).area<.01,
           openDen=parts(1,box(26,-14.6,35.2,-7.6),y_up).area<.01)
    record('upperRoomDoors', bedroomEntries=doors(1,'79E:7A0','A32:A34','primary-bedroom-entry'),
           bathEntries=doors(1,'9B8:9BA','A46:A48'))
    record('primaryPartitionsClear', middle=parts(1,primary.buffer(-.25),y_up).area<.01,
           hall=parts(1,box(-2,-2.85,8.45,1.25),y_up).area<.01)
    # The permit locates the closet, not appliance jambs. Retain the 3-in
    # fit tolerance for the provisional 2-ft-square proxy against its far wall.
    far = right - 1/12
    middle = (back+front)/2
    envelope = box(far-2, middle-1, far, middle+1)

    def laundry_appliance(name):
        return next((r for r in rows[1] if r['kind']=='fixture' and r['name']==name
                     for p in [footprint(r)]
                     if laundry.covers(p) and p.hausdorff_distance(envelope)<=TOL), None)

    washer, dryer = (laundry_appliance(name) for name in ('Washer', 'Dryer'))
    record('laundryFit', door=doors(1,'A28:A2A'), washer=washer is not None, dryer=dryer is not None,
           stack=bool(washer and dryer and footprint(washer).hausdorff_distance(footprint(dryer))<=TOL
                      and abs(max(y for _,y,_ in washer['pts']) - min(y for _,y,_ in dryer['pts'])) < .05))
    record('primaryFurniture', builtin=matches_symbol(1,'Blocky built-in','B85','B86'),
           **{name: any(r['name']==name and primary.buffer(-.07).covers(footprint(r))
                        for r in rows[1] if r['kind']=='fixture') for name in ('Desk top','Desk base')})
    desk_parts = [r for r in rows[1] if r['kind'] == 'fixture' and
                 r['name'] in ('Desk top', 'Desk base') and 'P22:' in (r.get('source') or '')]
    tops = [r for r in desk_parts if r['name'] == 'Desk top']
    supports = sorted((r for r in desk_parts if r['name'] == 'Desk base'),
                      key=lambda r: footprint(r).bounds[0])
    slab = next(r for r in rows[1] if r['kind'] == 'slab')
    ff = max(y for _, y, _ in slab['pts'])
    desk_ok = False
    if len(tops) == 1 and len(supports) == 2:
        top = tops[0]
        underside = min(y for _, y, _ in top['pts'])
        desk_ok = all(primary.buffer(-.07).covers(footprint(r)) for r in desk_parts) and all(
            footprint(top).covers(footprint(r)) and
            abs(min(y for _, y, _ in r['pts'])-ff) < .002 and
            abs(max(y for _, y, _ in r['pts'])-underside) < .002 for r in supports
        ) and footprint(supports[1]).bounds[0]-footprint(supports[0]).bounds[2] > 3
    record('primaryDeskConstruction', supportedWithOpenKneeSpace=desk_ok)
    record('upperBathPlacement',
           westTub=matches_symbol(1,'Freestanding tub','945','966','992','94D'),
           westShower=matches_symbol(1,'Shower pan','8B9','8BA','8CA'),
           westToilet=matches_symbol(1,'Toilet bowl','800','819','81A','824'),
           westVanity=matches_symbol(1,'Vanity','7E8','7E9'),
           eastTub=matches_symbol(1,'Tub','A6E','A70'),
           eastShower=any(r['name']=='Shower glass over tub' and footprint(r).hausdorff_distance(LineString(source.line('A70',1)))<=TOL for r in rows[1]),
           eastToilet=matches_symbol(1,'Toilet bowl','B21','B24','B23'),
           eastVanity=matches_symbol(1,'Vanity','A77','A78'))
    record('upperBathFit', **{f'{side}{kind}':fit(1,name,region) for side,region,names in [
        ('west',west_bath,('Freestanding tub','Shower pan','Toilet bowl','Vanity')),
        ('east',east_bath,('Tub','Shower glass over tub','Toilet bowl','Vanity'))]
        for kind,name in zip(('Tub','Shower','Toilet','Vanity'),names)})
    # Flood the actual wall cut with leaves treated as operable. Shrink
    # usable floor by a 6-inch body radius; narrow accidental cracks do not
    # count as room connections. This is layout connectivity, not a UI walk test.
    extra = []
    for f, start, rooms, cut in [
        (0,(33,-2),{'bedroom':(47,-5),'ensuite':(56,-8),'powder':(31,-11),'coat':(34.6,-7)},4),
        (1,(37.5,-6),{'primary':(4,-8),'west bath':(12,-12),'den':(29,-11),
                      'east bedroom':(47,-8),'east bath':(56,-8),'laundry':(24,-4.6)},y_up),
    ]:
        slab=next(r for r in rows[f] if r['kind']=='slab')
        top=max(p[1] for p in slab['pts'])
        triangles=[slab['pts'][i:i+3] for i in range(0,len(slab['pts']),3)]
        floor_shape=unary_union([Polygon([(x,z) for x,_,z in tri]) for tri in triangles
                                if len(tri)==3 and all(abs(y-top)<1e-5 for _,y,_ in tri)])
        empty=floor_shape.buffer(-.5).difference(parts(f,bounds,cut).buffer(.5))
        components=list(empty.geoms) if empty.geom_type=='MultiPolygon' else [empty]
        accessible=next((s for s in components if s.covers(Point(start))),None)
        extra += [name for name,xy in rooms.items() if accessible is None or not accessible.covers(Point(xy))]
    results['roomReachability']={'pass':not extra,'unreachable':extra}
    return results
