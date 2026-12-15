"""Verify a mixed house/carport envelope without treating it as conditioned space."""
from itertools import product
import math

from shapely import segmentize
from shapely.affinity import scale as resize, translate
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import split, unary_union

from auto_permit_roof import center, floor_frame, loops, register_roof, segments, text_rows


def match_mixed_outline(floor, site, *, offset=None):
    """Translation only: both source sheets already share the permit axes."""
    if (not floor.is_valid or not site.is_valid or floor.is_empty or site.is_empty
            or abs(floor.area/site.area-1)>.01):
        raise ValueError('Mixed floor and site area differ by more than 1%')
    dx,dy = offset if offset is not None else (site.centroid.x-floor.centroid.x,site.centroid.y-floor.centroid.y)
    mapped = translate(floor,dx,dy)
    maximum = mapped.boundary.hausdorff_distance(site.boundary)
    errors = sorted(other.boundary.distance(Point(p)) for a,other in ((mapped,site),(site,mapped))
                    for p in segmentize(a.boundary,.25).coords)
    iou = mapped.intersection(site).area/mapped.union(site).area
    if maximum > 1 or iou<.94:
        raise ValueError('Mixed floor and site shapes disagree (1 ft perimeter / 94% overlap)')
    return lambda p:(p[0]+dx,p[1]+dy),dict(max_ft=round(maximum,4),p95_ft=round(errors[math.ceil(.95*len(errors))-1],4),
                                                iou=round(iou,6),floor_sqft=round(floor.area,2),site_sqft=round(site.area,2))


def cutouts(drawings, perimeter, scale):
    """A continuous detail line terminating on the perimeter can divide a slab."""
    for draw in drawings:
        if draw['type']!='s' or draw.get('dashes') not in (None,'','[] 0') or (draw.get('width') or 0)<.03*scale:
            continue
        runs=list(segments(draw))
        if not 1 <= len(runs)<=14 or any(math.dist(a[1],b[0])>.012*scale for a,b in zip(runs,runs[1:])):
            continue
        pts=[a for a,b in runs]+[runs[-1][1]]
        a,b=pts[:2];u,v=pts[-2:]
        eps=.02*scale
        if (min(math.dist(a,b),math.dist(u,v))<eps or
                any(Point(p).distance(perimeter.boundary)>eps for p in (a,v))):
            continue
        def extend(a,b):
            length=math.dist(a,b)
            return tuple(x+2*eps*(x-y)/length for x,y in zip(a,b))
        line=LineString([extend(a,b),*pts,extend(v,u)])
        if not perimeter.buffer(eps).covers(LineString(pts)):
            continue
        parts=split(perimeter,line).geoms
        if len(parts)==2:
            yield draw['seqno'],min(parts,key=lambda p:p.area)


def recover_cached_porches(doc, site, audit, structure):
    """Recreate old receipts' cuts from source IDs and the frozen rigid fit."""
    page = audit['slab_page']
    drawings = doc[page-1].get_drawings()
    scale = site['sheet_points_per_ft']
    from auto_permit_roof import printed_scales, text_rows
    scales = printed_scales(text_rows(doc[audit['floor_page']-1]))
    if len(scales) != 1:
        raise ValueError('Cached porch cuts lack a unique floor scale; refresh site registration')
    ppf = scales.pop()
    paths = [p for d in drawings if d['seqno']==audit['slab_path'] for p in loops(d,ppf/150)]
    if len(paths)!=1:
        raise ValueError('Cached porch slab path is ambiguous; refresh site registration')
    requested = audit['porch_paths']
    cuts = {k:p for k,p in cutouts(drawings,paths[0],ppf) if k in requested}
    if set(cuts)!=set(requested):
        raise ValueError('Cached porch cuts could not be confirmed')
    # The old receipt's mixed floor registration is composed with a centroid
    # shift. Recover the exact translation by matching the conditioned shape.
    pieces = unary_union(list(cuts.values()))
    carport = [p for k,p in cutouts(drawings,paths[0],ppf) if k==audit['carport_joint_path']]
    if len(carport)!=1:
        raise ValueError('Cached carport joint could not be confirmed')
    conditioned = paths[0].difference(pieces.union(carport[0]))
    a,b,c = site['sheet_to_local']
    def vec(x,y):
        return [(b[i]-a[i])*x*scale/ppf+(c[i]-a[i])*y*scale/ppf for i in range(2)]
    centroid = vec(conditioned.centroid.x,conditioned.centroid.y)
    target = Polygon(structure['footprint'])
    shift = [target.centroid.coords[0][i]-centroid[i] for i in range(2)]
    def mapped(poly):
        return [[x+u for x,u in zip(vec(*q),shift)] for q in list(poly.exterior.coords)[:-1]]
    if Polygon(mapped(conditioned)).symmetric_difference(target).area > .01*target.area:
        raise ValueError('Cached porch cuts do not reproduce the registered conditioned shape')
    return [dict(poly=mapped(cuts[k]), src=f'pdf:p{page}:slab cut {k}; p{site["site_page"]}:porch area schedule')
            for k in requested]


def recover_mixed_outline(doc, house, site_poly, site_scale, areas, site_page):
    """Read the independent slab drawing, separate drawn porch cuts and register it.

    A carport construction joint is a preview boundary, not proof of its tax-area
    convention. Report its discrepancy and keep it out of the conditioned shell.
    """
    from floor_viewports import Viewport
    from design_frontage import text_lines

    ground=house['floors'][0]
    pn,scale,origin=floor_frame(doc,house,ground)
    log=next(r for r in house['scale_log'] if r.get('ok') and r.get('level')==0)
    if not log.get('viewport_pt'):
        return None
    floor=Viewport(doc[pn-1],log['viewport_pt'])
    marks=[Point(center(r)) for t,r in text_rows(floor) if t=='CARPORT']
    if len(marks)!=1:
        return None
    floor_ink=floor.get_drawings()
    site=resize(site_poly,1/site_scale,-1/site_scale,origin=(0,0))
    # Porch rows are independent schedule targets. Do not arbitrarily carve
    # a ring until its area agrees: require the actual slab split paths.
    labels=list(text_lines(doc[site_page-1]))
    porch=set()
    for t,(x,y) in labels:
        if t in ('FRONT PORCH','REAR PORCH','COVERED PORCH','PORCH'):
            vals={int(v.replace(',','')) for v,(a,b) in labels if v.replace(',','').isdigit()
                  and 0<x-a<28*site_scale and abs(b-y)<.08*site_scale}
            porch.update(vals)
    if not porch or len(porch)>4:
        return None
    total=areas['conditioned_sqft']+areas['carport_exemption_sqft']+sum(porch)
    hits=[]
    for page in doc:
        if page.number+1 in (site_page,pn):
            continue
        drawings=page.get_drawings()
        for stroke in drawings:
            r=stroke['rect']
            if (stroke['type']!='s' or (stroke.get('width') or 0)<.06*scale or len(stroke['items'])<4
                    or abs(r.width/scale-(site.bounds[2]-site.bounds[0]))>2
                    or abs(r.height/scale-(site.bounds[3]-site.bounds[1]))>2):
                continue
            for perimeter in loops(stroke,scale/150):
                if perimeter.interiors or abs(perimeter.area/scale**2/total-1)>.01:
                    continue
                cuts=list(cutouts(drawings,perimeter,scale))
                options=[[ (seq,p) for seq,p in cuts if abs(p.area/scale**2/v-1)<.01] for v in sorted(porch)]
                for picks in product(*options):
                    merged=perimeter.difference(unary_union([p for _,p in picks]))
                    if merged.geom_type!='Polygon' or merged.interiors:
                        continue
                    try:
                        xy,reg=register_roof([(perimeter,)],origin,scale,scale,drawings,floor_ink)
                        candidate=Polygon([xy(p) for p in merged.exterior.coords])
                        fit,audit=match_mixed_outline(candidate,site)
                    except ValueError:
                        continue
                    mark_ft=Point((marks[0].x-origin[0])/scale,(origin[1]-marks[0].y)/scale)
                    def map_poly(poly):
                        return Polygon([xy(p) for p in poly.exterior.coords])
                    carports=[]
                    for seq,poly in cuts:
                        p=map_poly(poly)
                        if p.covers(mark_ft) and abs(p.area/areas['carport_exemption_sqft']-1)<.05:
                            carports.append((seq,p))
                    if len(carports)!=1:
                        continue
                    seq,carport=carports[0]
                    conditioned=candidate.difference(carport)
                    if (conditioned.geom_type!='Polygon' or conditioned.interiors or
                            abs(conditioned.area/areas['conditioned_sqft']-1)>.01):
                        continue
                    porches = [dict(polygon=map_poly(poly), path=seq,
                                     src=f'pdf:p{page.number+1}:slab cut {seq}; p{site_page}:porch area schedule')
                               for seq,poly in picks]
                    hits.append(dict(fit=fit,conditioned=conditioned,carport=carport,outline=candidate,
                                     porches=porches, audit={**reg,**audit,'floor_page':pn,'slab_page':page.number+1,
                                            'slab_path':stroke['seqno'],'porch_paths':[k for k,_ in picks],
                                            'carport_joint_path':seq,'conditioned_preview_sqft':round(conditioned.area,2),
                                            'carport_joint_sqft':round(carport.area,2)}))
    return hits[0] if len(hits)==1 else None
