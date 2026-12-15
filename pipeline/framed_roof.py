"""Partial roof skin from co-registered framing, venting and opposing elevations.

The venting drawing provides the unobscured edges of the projected cells. It
can split a true plane or join several planes: a cell is not a plane unless a
whole eave-to-high-edge run is attributable in both opposing elevations.
"""
from collections import defaultdict
from math import dist, hypot
import re
from statistics import median

from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from auto_permit_roof import center, printed_scales, segments, text_rows
from permit_roof import height, plane


PLATE = re.compile(r'''(\d+)'-(\d+)"\s+(?:HGT\. [O0]F PLT\.|PLT\./S[O0]FFIT HGT\.)''')
HEIGHT_TOL = 3/12


def ink(page):
    return [(a,b,d['seqno'],d.get('width') or 0) for d in page.get_drawings()
            if d['type']=='s' and d.get('color')==(0,0,0) and d.get('dashes') in ('[] 0',None,'')
            for a,b in segments(d)]


def plan_cells(vent, frame, scale, bounds):
    # Bounds come from the plan viewport rather than the sheet border. The
    # co-scaled sheets use a consistent heavier pen for roof outline strokes.
    def drawing(rows):
        return [(LineString((a,b)),k) for a,b,k,w in rows if .039 <= w/scale <= .05
                and dist(a,b)>.44*scale and all(bounds.contains((x,y,x,y)) for x,y in (a,b))]
    a,b=drawing(ink(vent)),drawing(ink(frame))
    if not a or not b:
        return []
    grid=scale/75
    framing=unary_union([s for s,_ in b]).buffer(.03*scale)
    shared=[set_precision(s,grid) for s,_ in a if s.difference(framing).length<.04*scale]
    cells=[]
    for shape in polygonize(unary_union(shared)):
        if shape.area<6*scale**2 or shape.interiors:
            continue
        cells.append(shape.simplify(.018*scale, preserve_topology=True))
    return sorted(cells,key=lambda p:(p.centroid.x,p.centroid.y))


def side_views(doc, pages):
    for n in pages:
        page=doc[n-1]; rows=list(text_rows(page)); strokes=ink(page)
        scales=printed_scales(rows)
        if len(scales)!=1:
            continue
        scale,=scales
        titles=sorted({center(b)[1] for t,b in rows if re.fullmatch(r'(?:FRONT|REAR|NORTH|SOUTH|EAST|WEST|EXTERIOR) ELEVATION(?: @ .+)?',t)
                       and b[2]-b[0]>b[3]-b[1]})
        for idx,bottom in enumerate(titles):
            top=titles[idx-1]+2*scale if idx else 0
            datums=defaultdict(set)
            for t,box in rows:
                match=PLATE.fullmatch(t)
                if not match or not (top<center(box)[1]<bottom):
                    continue
                label_x,label_y=center(box)
                v=int(match[1])+int(match[2])/12
                for a,b,k,_ in strokes:
                    if abs(a[0]-b[0])>.03 or abs(a[0]-label_x)>.55*scale:
                        continue
                    y,z=sorted((a[1],b[1]))
                    if abs((z-y)/scale-v)<.035 and abs((y+z)/2-label_y)<.65*scale:
                        datums[round(z,1)].add((v,k))
            ranked=sorted([(len({v for v,_ in dims}),z,dims) for z,dims in datums.items() if any(v>15 for v,_ in dims)], reverse=True)
            if not ranked or ranked[0][0]<2 or (len(ranked)>1 and ranked[0][0]==ranked[1][0]):
                continue
            _,base,dims=ranked[0]
            profiles={}
            for a,b,k,w in strokes:
                a,b=sorted((a,b)); span=b[0]-a[0]; dy=a[1]-b[1]
                if not (.037 < w/scale < .05 and span>2*scale and top<min(a[1],b[1])
                        and (base-max(a[1],b[1]))/scale>7.5 and abs(dy)>scale):
                    continue
                if not any(abs(abs(dy/span)-p)<.008 for p in (6/12,8/12)):
                    continue
                row=tuple((round(x/scale,5),round((base-y)/scale,5)) for x,y in (a,b))
                profiles.setdefault(row,k)
            if profiles:
                yield dict(page=n,view=idx+1,datum_pt=base,datum_paths=sorted(k for _,k in dims),
                           profiles=profiles, scale=scale)


def projected_edges(poly, axis):
    ring=list(poly.exterior.coords)
    return {tuple(sorted((a[axis],b[axis]))) for a,b in zip(ring,ring[1:]) if abs(a[axis]-b[axis])>2}


def view_registration(cells, views):
    """Fit on dimensioned silhouette extrema, check other sloped stations.

    Opposed views must agree with multiple plan stations besides extrema.
    Registration itself grants no cell a height or pitch.
    """
    for view in views:
        profiles=view['profiles']
        px=[x for row in profiles for x,z in row]
        options=[]
        for axis in (0,1):
            lo=min(p.bounds[axis] for p in cells); hi=max(p.bounds[axis+2] for p in cells)
            if abs((hi-lo)-(max(px)-min(px)))>2/12:
                continue
            for sign in (-1,1):
                offsets=sorted((lo-sign*(min(px) if sign==1 else max(px)),hi-sign*(max(px) if sign==1 else min(px))))
                offset=median(offsets)
                projected=[(sorted(((sign*x+offset,z) for x,z in row)),k) for row,k in profiles.items()]
                witnesses={round((u+v)/2,1) for p in cells for u,v in projected_edges(p,axis)
                           if lo+.20<u<v<hi-.20 and any(max(abs(u-a),abs(v-b))<.12 for [(a,_),(b,_)],_ in projected)}
                if len(witnesses)>=2:
                    options.append((len(witnesses),axis,sign,offset,projected))
        options.sort(key=lambda r:-r[0])
        if options and (len(options)==1 or options[0][0]>options[1][0]):
            count,axis,sign,offset,profiles=options[0]
            yield {**view,'axis':axis,'sign':sign,'offset_ft':offset,'held_stations':count,'profiles':profiles}


def check_subset(facets, accepted):
    errors=[]
    by_id={f.get('face_id'):f for f in facets}
    if len(by_id)!=len(facets) or set(by_id)!={f['face_id'] for f in accepted}:
        errors.append('Missing, duplicate or unexpected roof face')
    for item in accepted:
        key=item['face_id']; facet=by_id.get(key)
        if facet is None:
            continue
        try:
            vertices=facet['vertices']; eq=plane(vertices)
            outline=Polygon([(x,y) for x,y,_ in vertices])
            expected=Polygon(item['outline'])
            if not outline.is_valid or expected.symmetric_difference(outline).area>.01:
                errors.append(f'{key}: projected roof boundary changed')
            if max(abs(height(eq,p)-p[2]) for p in vertices)>.005:
                errors.append(f'{key}: nonplanar roof face')
            if abs(hypot(*eq[:2])-item['pitch'])>.005 or abs(facet['pitch']-item['pitch'])>.005:
                errors.append(f'{key}: pitch differs from source')
            if max(abs(height(eq,p)-p[2]) for p in item['controls'])>HEIGHT_TOL:
                errors.append(f'{key}: elevation control exceeds 3 in')
        except (ValueError, KeyError, IndexError):
            errors.append(f'{key}: invalid roof face')
    return errors


def polygons(g):
    if g.geom_type=='Polygon' and not g.is_empty:
        yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:
            yield from polygons(p)


def install(doc, house, reference, elevation_pages):
    from shapely.affinity import scale as rescale
    audit=dict(status='unverified', accepted=[], withheld=0)
    if (reference.get('status')!='registered' or reference.get('source_sha256')!=house.get('source') or
            len(reference.get('links', []))!=2 or house.get('roof_facets') or len(house['floors'])!=2):
        return {**audit,'reason':'No compatible floor/framing registration'}
    from pathlib import Path
    from city_plans import sha
    if not doc.name or sha(Path(doc.name))!=reference['source_sha256']:
        return {**audit,'reason':'Framing and elevations must be from the registered Record Set'}
    n=reference['roof_page']; vent=reference['links'][0]['source_page']; sc=reference['points_per_ft']
    import pymupdf
    page=doc[n-1]
    notes=[b for t,b in text_rows(page) if t=='NOTE: ALL ROOFS SHOWN']
    if len(notes)!=1:
        return {**audit,'reason':'No unique default slope note on registered framing sheet'}
    l,t,r,b=notes[0]
    text=' '.join(page.get_text(clip=pymupdf.Rect(l-3,b,r+3,b+(b-t)*1.4),sort=True).upper().split())
    default=re.fullmatch(r'ARE\s+(\d+)\s*/12 SLOPE U\.N\.O\.',text)
    if not default:
        return {**audit,'reason':'No default slope note on registered framing sheet'}
    pitch=int(default[1])/12
    # Limit the upper-roof candidate bank to the registered upper-plan viewport.
    from witnessed_stack import window
    vw=window(doc[reference['links'][0]['target_page']-1],sc)
    if vw is None:
        return {**audit,'reason':'No dimension-backed upper viewport'}
    bounds=vw.rect
    cells=[rescale(p,1/sc,1/sc,origin=(0,0)) for p in plan_cells(doc[vent-1],page,sc,bounds)]
    audit.update(roof_page=n, vent_page=vent, cells=len(cells), withheld=len(cells))
    if not cells:
        return {**audit,'reason':'No closed corroborated roof-cell boundaries'}
    views=list(view_registration(cells,side_views(doc,elevation_pages)))
    audit['views']=[{k:v for k,v in view.items() if k!='profiles'} for view in views]
    old=house['floors']; upper=old[-1]; z0=old[0]['z']; plate=upper['z']+upper['ceiling']
    origin,x,y=reference['page_pt_to_site_ft']
    def xy(u,v):
        return tuple(origin[i]+sc*(u*(x[i]-origin[i])+v*(y[i]-origin[i])) for i in (0,1))
    facets=[]; covered=[]
    plan_ink=ink(doc[n-1]); outer=Polygon(upper.get('exterior_outline',upper['outline']))
    for index,p in enumerate(cells):
        options=[]
        for axis in (0,1):
            u,v=p.bounds[axis],p.bounds[axis+2]
            if v-u<2:
                continue
            # The framing sheet must show framing running along the slope at
            # both ends; a border, hip line or annotation is not a rafter.
            for g in (pitch,-pitch):
                if not all(any(abs(a[1-axis]-b[1-axis])<.02 and .85<abs(a[axis]-b[axis])/sc<1.5
                               and min(abs(q[axis]/sc-end) for q in (a,b))<.025
                               and p.buffer(.012).covers(LineString([(c/sc,d/sc) for c,d in (a,b)]))
                               for a,b,_,_ in plan_ink) for end in (u,v)):
                    continue
                fits=[]
                for view in views:
                    if view['axis']!=axis:
                        continue
                    for [(a,z),(b,w)],key in view['profiles']:
                        if max(abs(a-u),abs(b-v))<.12 and abs((w-z)-g*(b-a))<.035:
                            fits.append((view,a,z,b,w,key,((z-g*a)+(w-g*b))/2))
                if len({f[0]['sign'] for f in fits})<2 or len({f[0]['page'] for f in fits})<2:
                    continue
                e=median(f[-1] for f in fits)
                err=max(max(abs(e+g*a-z),abs(e+g*b-w)) for _,a,z,b,w,_,_ in fits)
                if err<=HEIGHT_TOL:
                    options.append((axis,g,e,err,fits))
        if len(options)!=1:
            continue
        axis,g,e,err,fits=options[0]
        outline=[xy(*q) for q in list(p.exterior.coords)[:-1]]; skin=Polygon(outline)
        if not skin.is_valid or skin.intersection(outer).area<skin.area*.4:
            continue
        vertices=[(*q,z0+e+g*r[axis]) for q,r in zip(outline,p.exterior.coords)]
        eq=plane(vertices)
        wall_hits=skin.intersection(outer.boundary)
        if wall_hits.length<2:
            continue
        # Check all upper wall centre lines as well as the exterior ring.
        runlist=[outer.boundary]+[LineString((w['a'],w['b'])) for w in upper['walls'] if not w.get('preview_excluded')]
        intersections=[r.intersection(skin) for r in runlist]
        pts=[q for r in intersections for line in getattr(r,'geoms',[r]) if line.geom_type in ('LineString','Point') for q in line.coords]
        if not pts or min(height(eq,q) for q in pts)<plate-.02:
            continue
        if any(skin.intersection(s).area>.001 for s in covered):
            continue
        other=(p.centroid.x,p.centroid.y)[1-axis]
        def control(u,z):
            uv=(u,other) if axis==0 else (other,u)
            return (*xy(*uv),z+z0)
        refs=[dict(page=view['page'],view=view['view'],path=k) for view,_,_,_,_,k,_ in fits]
        controls=[control(t,h) for _,a,z,b,w,_,_ in fits for t,h in ((a,z),(b,w))]
        face_id=f'framing-p{n}-cell-{index+1}'
        audit['accepted'].append(dict(face_id=face_id,outline=outline,pitch=pitch,profiles=refs,controls=controls,
                                     area_sqft=round(skin.area,2), max_height_error_in=round(err*12,3),
                                     height_above_ground_floor_ft=[round(min(v[2] for v in vertices)-z0,3),round(max(v[2] for v in vertices)-z0,3)]))
        source=f'pdf:p{n} framing and slope note; p{vent} venting perimeter; '+', '.join(
            f'p{r["page"]} view {r["view"]} line {r["path"]}' for r in refs)
        facets.append(dict(face_id=face_id,vertices=vertices,src=source,pitch=pitch,wall_level=upper['level'],name='Height-checked permit roof'))
        covered.append(skin)
    if not facets:
        return {**audit,'reason':'No unique cell passed opposing height, pitch and wall contact checks'}
    if errors:=check_subset(facets,audit['accepted']):
        return {**audit,'reason':'; '.join(errors),'accepted':[]}
    caps=[]
    for floor in old:
        for r in floor.get('preview_cap_faces',[dict(poly=floor['outline'])]):
            # A checked skin does not certify attic partitions or edge closure.
            # Keep the provisional ceiling until a complete assembly can replace it.
            shape=Polygon(r['poly'],r.get('holes',[])).buffer(0)
            for part in polygons(shape):
                caps.append(dict(level=floor['level'],poly=list(part.exterior.coords)[:-1],
                                 holes=[list(h.coords)[:-1] for h in part.interiors],
                                 src='Temporary flat cap; not part of the verified permit roof'))
    house.update(roof_facets=facets,roof_preview_caps=caps)
    return {**audit,'status':'partial','withheld':len(cells)-len(facets),
            'reason':'Unverified roof coverage retains a temporary flat cap; roof enclosure not certified'}
