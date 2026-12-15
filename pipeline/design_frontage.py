"""Independent registration of a design viewport alongside a survey inset."""
import itertools
import math
import re

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from city_plans import normalize, split_address

TITLE = re.compile(r'(?:PROPOSED )?SITE PLAN')
INSET = re.compile(r'(?:EXISTING )?(?:BOUNDARY |PROPERTY )?SURVEY')
SCALE = re.compile(r'''1\s*"\s*=\s*(\d+)\s*'\s*-\s*0\s*"''')


def text_lines(page):
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            x, y, u, v = line['bbox']
            yield ' '.join(''.join(s['text'] for s in line['spans']).upper().split()), ((x+u)/2,(y+v)/2)


def design_view(page):
    """Only the layout with distinct, side-by-side, explicitly scaled captions."""
    rows = list(text_lines(page))
    design = [p for text,p in rows if TITLE.fullmatch(text)]
    survey = [p for text,p in rows if INSET.fullmatch(text)]
    if len(design)!=1 or len(survey)!=1:
        return None
    (x,y),(u,v) = design[0],survey[0]
    if abs(x-u)<page.rect.width*.2 or abs(y-v)>page.rect.height*.04:
        return None
    divider = (x+u)/2
    def inside(p):
        return (p[0]-divider)*(x-divider)>0 and p[1]<y+page.rect.height*.025
    scales = [72/int(m[1]) for text,p in rows if abs(p[1]-y)<page.rect.height*.025
              and (p[0]-divider)*(x-divider)>0 and (m:=SCALE.fullmatch(text)) and int(m[1])]
    if len(set(scales))!=1:
        return None
    return inside, scales[0], [(t,p) for t,p in rows if inside(p)]


def property_rings(lines, scale):
    """Rejoin thick exploded dash runs, without creating unobserved endpoints."""
    for segments in lines.values():
        axes = {}
        for line in segments:
            (x,y),(u,v) = line.coords
            if line.length < scale*3 or min(abs(x-u),abs(y-v))>.1:
                continue
            horizontal = abs(x-u)>abs(y-v)
            c, a, b = (y,x,u) if horizontal else (x,y,v)
            axes.setdefault((horizontal,round(c,1)),set()).add(tuple(sorted((a,b))))
        edges=[]
        for (horizontal,c),spans in axes.items():
            merged=[]
            for a,b in sorted(spans):
                if merged and a-merged[-1][1]<=scale*12:
                    merged[-1][1]=max(b,merged[-1][1])
                else:
                    merged.append([a,b])
            for a,b in merged:
                if b-a>=scale*15 and len([s for s in spans if a<=s[0]<b])>=3:
                    edges.append((horizontal,c,a,b))
        snapped=[]
        for h,c,a,b in edges:
            endpoints=[]
            for p in (a,b):
                perpendicular={q for j,q,r,s in edges if h!=j and abs(p-q)<scale*.2
                               and min(abs(c-r),abs(c-s))<scale*.2}
                if len(perpendicular)!=1:
                    break
                q=perpendicular.pop()
                endpoints.append((q,c) if h else (c,q))
            if len(endpoints)==2:
                snapped.append(LineString(endpoints))
        for poly in polygonize(snapped):
            points=list(poly.exterior.coords)[:-1]
            if len(points)==4:
                yield points


def mapped_drives(paving, origin, lot):
    ox,oy=origin
    for row in paving.get('rows', []):
        attrs=row.get('attributes',{})
        rings=row.get('geometry',{}).get('rings',[])
        if attrs.get('FEATURE')!='Paved Driveway' or len(rings)!=1 or len(rings[0])<4:
            continue
        shape=Polygon([(x-ox,y-oy) for x,y,*_ in rings[0]])
        if shape.is_valid and shape.intersection(lot).area>10 and shape.boundary.intersects(lot.boundary):
            yield attrs.get('OBJECTID'),shape


def resolve_design_view(page, lot, frontage, address, paving, origin, view, audit):
    from scene_registration import LOT_LIMIT_FT, register_parcel, vector_lines

    inside,scale,rows=view
    base,_=split_address(address or '')
    street=base.partition(' ')[2]
    if not street or not frontage or normalize(frontage['name'])!=street:
        raise ValueError('Design viewport needs a matched GIS street')
    labels = [Point(p) for t,p in rows if normalize(t.rstrip('.'))==street]
    driveway_labels=[Point(p) for t,p in rows if t in ('CONCRETE DRIVEWAY','PAVED DRIVEWAY','ASPHALT DRIVEWAY','DRIVEWAY')]
    if len(labels)!=1 or not driveway_labels:
        raise ValueError('Design viewport does not have unique street and driveway labels')
    if paving is None or origin is None:
        raise ValueError('Design viewport requires independent mapped driveway evidence')
    road=unary_union([LineString(p) for p in frontage['paths'] if len(p)>=2])
    lot=Polygon(lot)
    corners=list(lot.simplify(.65,preserve_topology=True).exterior.coords)[:-1]
    if len(corners)!=4 or road.is_empty:
        raise ValueError('Design viewport rectangle fit unsupported for this mapped boundary')
    drives=list(mapped_drives(paving,origin,lot))
    groups={}
    for style,line in vector_lines(page,styled=True):
        if style[1] and style[1]>=.10*scale and all(inside(p) for p in line.coords):
            groups.setdefault(style,[]).append(line)
    fits=[]
    for ring in property_rings(groups,scale):
        sheet=Polygon(ring)
        markers=[p for p in driveway_labels if sheet.covers(p)]
        if abs(sheet.area/scale**2/lot.area-1)>.07 or sheet.covers(labels[0]) or len(markers)!=1:
            continue
        for order in (corners,corners[::-1]):
            for i in range(len(order)):
                try:
                    transform, held=register_parcel(ring,order[i:]+order[:i],scale)
                except ValueError:
                    continue
                full=Polygon([transform(p) for p in ring]).boundary.hausdorff_distance(lot.boundary)
                if full<=LOT_LIMIT_FT and not any(max(math.dist(transform(p),old[1](p)) for p in ring)<.15 for old in fits):
                    fits.append((max(full,held),transform,scale,ring,4))
    return judge_frontage(page, lot, road, labels[0], driveway_labels, drives, fits, scale, frontage, paving, audit)


def judge_frontage(page, lot, road, label, driveway_labels, drives, fits, scale, frontage, paving, audit):
    """Use held-out street and driveway evidence, never just a better fit score."""
    from scene_registration import LOT_LIMIT_FT
    # Driveway perimeter is a separate, closed CAD path. Restrict the check to
    # the crossing of the street-facing lot edge, not a label inside the lot.
    from auto_permit_roof import loops
    drawings=page.get_drawings()
    result=[]
    diagnostics=[]
    for fit in fits:
        error,tf,_,ring,_=fit
        sides=[LineString((a,b)) for a,b in zip(ring,ring[1:]+ring[:1])]
        front=min(sides,key=lambda line:line.distance(label))
        marker,=[p for p in driveway_labels if Polygon(ring).covers(p)]
        drive_ink=[]
        for d in drawings:
            px,py=marker.coords[0]
            r=d['rect']
            if r.x0-5*scale<=px<=r.x1+5*scale and r.y0<=py<=r.y1 and r.width*r.height<scale**2*2500:
                for poly in loops(d):
                    if poly.distance(marker)>5*scale or not 60<poly.area/scale**2<2000:
                        continue
                    clipped=front.intersection(poly.buffer(.12))
                    if clipped.geom_type=='LineString' and 6*scale<clipped.length<36*scale:
                        drive_ink.append(clipped.interpolate(.5,normalized=True))
        unique=[]
        for p in drive_ink:
            if not any(p.distance(q)<.5*scale for q in unique):
                unique.append(p)
        street_ft=road.distance(Point(tf(label.coords[0])))
        cross=Point(tf(unique[0].coords[0])) if len(unique)==1 else None
        matches=sorted((g.distance(cross),str(i)) for i,g in drives) if cross is not None else []
        accepted=(street_ft<18 and cross is not None and lot.boundary.distance(cross)<=LOT_LIMIT_FT
                  and sum(d<=LOT_LIMIT_FT for d,_ in matches)==1)
        diagnostics.append(dict(parcel_ft=round(error,3),street_ft=round(street_ft,3),
            driveway_ft=round(matches[0][0],3) if matches else None,
            driveway_feature=matches[0][1] if matches else None,accepted=accepted))
        if accepted:
            result.append(fit)
    if audit is not None:
        audit.update(method='design viewport + street + driveway',candidates=diagnostics,
                     street_src=frontage['src'],driveway_src=paving.get('src'))
    if len(result)!=1 or any(not d['accepted'] and
            (d['street_ft']<26 or d['driveway_ft'] is None or d['driveway_ft']<8) for d in diagnostics):
        raise ValueError('Design viewport orientation not uniquely supported by street and driveway')
    return result[0]
