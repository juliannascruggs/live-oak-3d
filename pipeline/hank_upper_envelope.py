"""Read independently traced upper-story bounds and balcony from the permit."""
from shapely.geometry import LineString, Point
from shapely.ops import polygonize


def source_envelopes(page, to_floor, selectors):
    drawings={row['seqno']:row for row in page.get_drawings()}
    for selector in selectors:
        row=drawings[selector]
        lines=[LineString([to_floor(*a),to_floor(*b)]) for k,*pts in row['items'] if k=='l' for a,b in [pts]]
        polys=list(polygonize(lines))
        if len(polys)!=1 or not polys[0].is_valid:
            raise ValueError(f'Upper envelope path {selector} is not a closed unique loop')
        yield polys[0]


def restrict_upper_ink(floor, conditioned, balcony, cut_tolerance=.38):
    """Bound structural parser ink to the independently drawn enclosure.

    Retain slab/railing area separately; a balcony is not a full-height wall.
    Walls touching the envelope are kept whole if within framing tolerance.
    """
    allowed=conditioned.buffer(cut_tolerance,join_style=2)
    kept=[]; dropped=[]; approved={}
    for row in floor['walls']:
        a,b=row['a'],row['b']; line=LineString((a,b))
        if line.length<.001 or not allowed.intersects(line):
            dropped.append(row['id']); continue
        hit=allowed.intersection(line)
        intervals=sorted((line.project(Point(q.coords[0])),line.project(Point(q.coords[-1])))
                         for q in getattr(hit,'geoms',[hit]) if q.geom_type=='LineString' and q.length>.05)
        if len(intervals)!=1:
            # An ambiguous crossing stays unresolved, not several inferred walls.
            dropped.append(row['id']); continue
        u,v=sorted(intervals[0]); c,d=line.interpolate(u),line.interpolate(v)
        kept.append({**row,'a':list(c.coords[0]),'b':list(d.coords[0])})
        approved[row['id']]=(u,v)
    rejected=[]; ops=[]
    for o in floor['openings']:
        host=approved.get(o['wall']); at=o['at']
        if host and at>=host[0]-.001 and at+o['width']<=host[1]+.001:
            ops.append({**o,'at':max(0,at-host[0])})
        else:
            rejected.append(o['id'])
    floor['walls']=kept; floor['openings']=ops
    rooms=[]
    from shapely.geometry import Polygon
    for r in floor['rooms']:
        shape=Polygon(r['poly'],r.get('holes',[])).buffer(0).intersection(conditioned)
        for i,p in enumerate(getattr(shape,'geoms',[shape])):
            if p.geom_type=='Polygon' and p.area>.1:
                rooms.append({**r,'id':r['id'] if i==0 else f'{r["id"]}-envelope-{i}',
                              'poly':list(p.exterior.coords)[:-1],'holes':[list(h.coords)[:-1] for h in p.interiors]})
    rooms.append(dict(id='permit-balcony',name='Balcony',poly=list(balcony.exterior.coords)[:-1],src='pdf:p4:A2 balcony outline'))
    floor['rooms']=rooms; floor['outline']=list(conditioned.exterior.coords)[:-1]
    floor['outline_src']='pdf:p4:upper enclosed perimeter'
    return dict(dropped_wall_ids=dropped, unresolved_opening_ids=rejected, conditioned_sqft=round(conditioned.area,2),balcony_sqft=round(balcony.area,2))
