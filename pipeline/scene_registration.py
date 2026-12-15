"""Permit-sheet registration in a shared local East/North/up frame."""
import itertools
import math
import re

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union

from generated_exterior import rigid

# County GIS is not a survey. Expose this tolerance and the withheld error.
LOT_LIMIT_FT = 3


def register_parcel(sheet, lot, points_per_ft):
    if len(sheet) != len(lot) or len(lot) < 4 or not math.isfinite(points_per_ft) or points_per_ft <= 0:
        raise ValueError('Need at least four corresponding corners and an independently determined scale')
    if len(set(map(tuple, sheet))) != len(sheet) or len(set(map(tuple, lot))) != len(lot):
        raise ValueError('Parcel correspondence repeats a corner')
    pairs = [((x/points_per_ft, -y/points_per_ft), (u,v)) for (x,y),(u,v) in zip(sheet,lot)]
    fit, err = rigid(pairs[:-1], pairs[-1:], LOT_LIMIT_FT)
    return lambda p:fit((p[0]/points_per_ft,-p[1]/points_per_ft)), err


BEARING = re.compile(r'''^([NS])\s*(\d+)\s*[°º]\s*(\d+)\s*[′']\s*(\d+)\s*[″"]\s*([EW])\s*(\d+(?:\.\d+)?)\s*[′']$''')
LENGTH_FIRST = re.compile(r"^(\d+(?:\.\d+)?\s*[′'])\s+([NS].*)$")
SITE = re.compile(r'\b(?:SITE\s*(?:&\s*TREE\s+PROTECTION\s+)?PLAN|PLOT PLAN)\b', re.I)
FFE = re.compile(r'''\b(?:PRIMARY\s+)?(?:F\.?\s*F\.?\s*E\.?|FINISHED FLOOR ELEVATION)\s*[:=]?\s*(\d{2,4}(?:\.\d+)?)\b''', re.I)


def bearing_label(text):
    text = ' '.join(text.split())
    if first := LENGTH_FIRST.fullmatch(text):
        text = f'{first[2]} {first[1]}'
    return BEARING.fullmatch(text)


def vector_lines(page, *, styled=False):
    for draw in page.get_drawings():
        if 's' not in draw['type']:
            continue
        for name, *pts in draw['items']:
            if name == 'l':
                line = LineString([tuple(p) for p in pts])
                yield ((draw.get("color"), draw.get("width")), line) if styled else line


def dashed_courses(segments, label, feet):
    """Recover exploded dashes, anchored to a nearby measured course label."""
    nearby = [v for v in segments if 7 <= v.length and v.distance(label) < 150]
    seeds = sorted(nearby, key=lambda v: v.distance(label))[:40]
    found = {}
    for seed in seeds:
        (x,y),(u,v) = seed.coords
        dx,dy = (u-x)/seed.length,(v-y)/seed.length
        def project(p):
            return (p[0]-x)*dx+(p[1]-y)*dy, (p[1]-y)*dx-(p[0]-x)*dy
        spans=[]
        for line in segments:
            p,q = map(project,line.coords)
            if max(abs(p[1]),abs(q[1])) <= 2:
                a,b=sorted((p[0],q[0]))
                if b-a >= 7:
                    spans.append((a,b))
        runs=[]
        for a,b in sorted(set(spans)):
            if runs and a < runs[-1][1]-.2:
                runs[-1]=(runs[-1][0],max(b,runs[-1][1]))
            else:
                runs.append((a,b))
        if len(runs) < 3:
            continue
        # The median dash anchors the acceptable gap across breaks for text/symbols.
        from statistics import median
        dash=median(b-a for a,b in runs)
        clusters=[]
        for a,b in runs:
            if clusters and a-clusters[-1][-1][1] <= 4.5*dash:
                clusters[-1].append((a,b))
            else:
                clusters.append([(a,b)])
        station,_=project(label.coords[0])
        for cluster in clusters:
            # An adjacent leader can continue along the same axis beyond a corner.
            # Retain sub-runs; endpoint closure and common scale select the course.
            for i,(a,_) in enumerate(cluster):
                if a>=station:
                    break
                ink=0
                for j,(u,b) in enumerate(cluster[i:],i):
                    ink+=b-u
                    if j-i<2 or not 2 <= (b-a)/feet <= 36 or b<=station or ink<.33*(b-a):
                        continue
                    ends=tuple(sorted(((x+a*dx,y+a*dy),(x+b*dx,y+b*dy))))
                    key=tuple(round(z,1) for p in ends for z in p)
                    found[key]=LineString(ends)
    return list(found.values())


def survey_edges(page, *, dashed=False):
    """Bind measured bearing/length text to nearby full-length linework."""
    styles = {}
    for style,line in vector_lines(page,styled=True):
        if line.length >= 7:
            styles.setdefault(style,[]).append(line)
    lines = [l for segments in styles.values() for l in segments if l.length >= 110]
    result = []
    for x0,y0,x1,y1,text,*_ in page.get_text('blocks'):
        m = bearing_label(text)
        if not m:
            continue
        ns,d,mn,s,ew,ft = m.groups()
        angle = math.radians(int(d)+int(mn)/60+int(s)/3600)
        feet = float(ft)
        if feet < 15:
            continue
        direction = (math.sin(angle)*(1 if ew=='E' else -1),math.cos(angle)*(1 if ns=='N' else -1))
        label = Point((x0+x1)/2,(y0+y1)/2)
        # Text lies adjacent to, rather than at the center of, a property line.
        courses = [l for segments in styles.values() for l in dashed_courses(segments,label,feet)] if dashed else []
        choices = [(l,(l.length/feet),l.distance(label)) for l in lines+courses if l.distance(label)<150
                   and .12 < l.project(label,normalized=True) < .88]
        if choices:
            result.append((feet,direction,choices))
    if len(result)<3:
        raise ValueError('Fewer than three dimensioned vector property lines')
    return result


def lot_on_sheet(page, lot, frontage=None, address=None, *, paving=None, origin=None, audit=None):
    """Register the design viewport, never substituting a separate survey inset."""
    from design_frontage import design_view, resolve_design_view
    if view := design_view(page):
        return resolve_design_view(page, lot, frontage, address, paving, origin, view, audit)
    for dashed in (False, True):
        try:
            return _lot_on_sheet(page, lot, frontage, address, dashed=dashed)
        except ValueError as exc:
            diagnostic = exc
    # Survey grids need not share the City's north reference. Only solve a
    # common bearing rotation with an independent, source-labeled street tie.
    street = right_of_way_control(page, frontage, address)
    if street is not None:
        for dashed in (False, True):
            try:
                return _lot_on_sheet(page, lot, frontage, address, dashed=dashed, street=street)
            except ValueError as exc:
                diagnostic = exc
    raise diagnostic


def right_of_way_control(page, frontage, address):
    if not frontage or not address:
        return None
    from city_plans import normalize, split_address
    base, _ = split_address(address)
    number, _, street = base.partition(' ')
    if not street or normalize(frontage['name']) != street:
        return None
    road = unary_union([LineString(path) for path in frontage['paths'] if len(path) >= 2])
    if road.is_empty:
        return None
    labels = []
    blocks = page.get_text('blocks')
    right_of_way = re.compile(r'''[\s(]*\d+(?:\.\d+)?\s*['′]\s*R\s*\.\s*O\s*\.\s*W\s*\.?\s*\)?\s*$''', re.I)
    for x0,y0,x1,y1,text,*_ in blocks:
        row = right_of_way.search(text)
        if not row:
            continue
        prefix = normalize(text[:row.start()].strip())
        if not prefix:
            # Some CAD exports break the street caption and R.O.W. onto
            # separate text blocks. Require aligned adjacent text above it.
            candidates = [(a,b,c,d) for a,b,c,d,label,*_ in blocks
                          if normalize(label.strip()) in (base,street)
                          and 0 <= y0-d <= 1.5*max(y1-y0,d-b)
                          and abs((a+c)-(x0+x1)) <= max(y1-y0,d-b)]
            if len(candidates)==1:
                a,b,c,d = candidates[0]
                labels.append(Point((a+c)/2,(b+y1)/2))
            continue
        if prefix != street and prefix != base:
            # A single missing letter in either dataset is admissible only if
            # the printed house number and street suffix match exactly.
            n, _, name = prefix.partition(' ')
            words, suffix = name.rsplit(' ', 1) if ' ' in name else ('', '')
            wanted, _, wanted_suffix = street.rpartition(' ')
            short, long = sorted((words, wanted), key=len)
            if (n != number or suffix != wanted_suffix or len(short) < 5
                    or len(long) != len(short)+1 or not any(long[:i]+long[i+1:] == short for i in range(len(long)))):
                continue
        labels.append(Point((x0+x1)/2,(y0+y1)/2))
    return (road, labels[0]) if len(labels) == 1 else None


def frontage_options(options, lot, road, street_label, curb_crossing, driveway):
    """Street and driveway are checks, never fit controls."""
    return [row for row in options if
            Polygon([row[1](p) for p in row[3]]).boundary.hausdorff_distance(lot.boundary) <= LOT_LIMIT_FT
            and road.distance(Point(row[1](street_label))) < 18
            and lot.boundary.distance(Point(row[1](curb_crossing))) <= LOT_LIMIT_FT
            and driveway.distance(Point(row[1](curb_crossing))) <= LOT_LIMIT_FT]


def curved_paths(page):
    """Recover the curved portion of a flattened CAD path with corner turns."""
    for draw in page.get_drawings():
        items = draw['items']
        if ('s' not in draw['type'] or len(items) < 4
                or any(v[0] != 'l' for v in items)
                or any(a[2] != b[1] for a,b in zip(items,items[1:]))):
            continue
        points = [tuple(items[0][1]), *(tuple(v[2]) for v in items)]
        cuts = [0]
        for i, (a,b,c) in enumerate(zip(points,points[1:],points[2:]), 1):
            turn = math.atan2(c[1]-b[1],c[0]-b[0])-math.atan2(b[1]-a[1],b[0]-a[0])
            if abs(math.remainder(turn, 2*math.pi)) > math.radians(25):
                cuts.append(i)
        cuts.append(len(points)-1)
        for i,j in zip(cuts,cuts[1:]):
            if j-i >= 4:
                line = LineString(points[i:j+1])
                if line.length > LineString([points[i],points[j]]).length + .01:
                    yield line


def _lot_on_sheet(page, lot, frontage, address, *, dashed, street=None):
    groups = survey_edges(page, dashed=dashed)
    actual_lot = Polygon(lot)
    lot = list(actual_lot.simplify(.65,preserve_topology=True).exterior.coords)[:-1]
    edges = list(zip(lot,lot[1:]+lot[:1]))
    curves = list(curved_paths(page))
    scales = sorted({round(ppf,1) for _,_, ls in groups for _,ppf,_ in ls if 2 <= ppf <= 36})
    attempts = []
    directed = edges + [(b,a) for a,b in edges]
    rotations = {0.}
    if street:
        # Fit the bearing-frame offset from one length-matched edge; all other
        # courses must agree with this same rotation and pass the geometric fit.
        rotations = {math.atan2(b[1]-a[1], b[0]-a[0])-math.atan2(y,x)
                     for feet,(x,y),_ in groups for a,b in directed
                     if abs(math.dist(a,b)-feet)<=LOT_LIMIT_FT}
        rotations = sorted({round(math.degrees(r)%360, 1) for r in rotations})
        rotations = [math.radians(r) for r in rotations]
    for scale, rotation in itertools.product(scales, rotations):
        options = []
        seen = []
        for feet, bearing, lines in groups:
            nearby = [(abs(ppf/scale-1)+dist/3000,l) for l,ppf,dist in lines if abs(ppf/scale-1)<.012]
            if not nearby:
                continue
            _, line = min(nearby,key=lambda t:t[0])
            if any(line.hausdorff_distance(old)<.3 for old in seen):
                continue
            eligible = []
            x,y = bearing
            c,s = math.cos(rotation),math.sin(rotation)
            bearing = (c*x-s*y,s*x+c*y)
            for a,b in directed:
                length = math.dist(a,b)
                dot = sum((b[i]-a[i])*bearing[i] for i in (0,1))/length
                if abs(length-feet)<=3 and dot>=math.cos(math.radians(5)):
                    eligible.append((a,b))
            if eligible:
                options.append([(line,*edge,feet) for edge in eligible])
                seen.append(line)
        if not 3 <= len(options) <= 6 or math.prod(map(len,options)) > 128:
            continue
        for matched in itertools.product(*options):
            if len({frozenset((tuple(a),tuple(b))) for _,a,b,_ in matched}) == len(matched):
                attempts.extend(fit_edges(matched,lot,curves,actual_lot))
    if not attempts:
        raise ValueError('Could not independently register all parcel corners; curved/complex lots may need control points')
    if street:
        road, label = street
        controlled = []
        for error, transform, ppf, probes, count in attempts:
            if road.distance(Point(transform(label.coords[0]))) >= 18:
                continue
            drawn = Polygon([transform(p) for p in probes])
            if not drawn.is_valid:
                continue
            residual = drawn.boundary.hausdorff_distance(actual_lot.boundary)
            if residual <= LOT_LIMIT_FT:
                controlled.append((max(error, residual), transform, ppf, probes, count))
        attempts = controlled
        if not attempts:
            raise ValueError('No parcel fit agrees with the mapped right of way and full boundary')
    elif frontage and address:
        from city_plans import normalize
        street = normalize(frontage['name'])
        street = re.sub(r'^\d+ ', '', street)
        if street and street in address:
            labels = [Point((a+c)/2,(b+d)/2) for a,b,c,d,text,*_ in page.get_text('blocks')
                      if street in normalize(text) and re.search(r'R\s*\.\s*O\s*\.\s*W',text,re.I)]
            if not labels:
                # A standalone exact street name can disambiguate an existing
                # survey fit, but must never authorize a new bearing rotation.
                labels = [Point((a+c)/2,(b+d)/2) for a,b,c,d,text,*_ in page.get_text('blocks')
                          if normalize(text) == street]
            if len(labels)==1:
                road = unary_union([LineString(line) for line in frontage['paths'] if len(line)>=2])
                attempts = [a for a in attempts if road.distance(Point(a[1](labels[0].coords[0])))<18]
                if not attempts:
                    raise ValueError('No parcel fit puts the labeled right of way on the mapped street')
    attempts.sort(key=lambda t:t[0])
    best = attempts[0]
    probes = best[3]
    if any(score-best[0]<.35 and max(math.dist(transform(p),best[1](p)) for p in probes)>2
           for score,transform,*_ in attempts[1:]):
        raise ValueError('Competing parcel registrations disagree')
    return best


def fit_edges(matched, lot, curves, actual_lot):
        # Fit corners of two adjacent lines. Withhold the remote endpoint of a third line.
        for first,second,third in itertools.permutations(matched,3):
            ppf = (first[0].length+second[0].length)/(first[3]+second[3])
            l,a,b,_ = first
            m,c,d,_ = second
            if len({tuple(a),tuple(b),tuple(c),tuple(d)})!=3 or l.distance(m)>3:
                continue
            for flip_l,flip_m,flip_n in itertools.product((False,True),repeat=3):
                pairs = {}
                for row,flip in zip((first,second,third),(flip_l,flip_m,flip_n)):
                    e,u,v,_ = row
                    p,q = list(e.coords)[::(-1 if flip else 1)]
                    pairs.setdefault(tuple(u),[]).append(p)
                    pairs.setdefault(tuple(v),[]).append(q)
                if len(pairs)<4 or any(len(ps)>1 and max(math.dist(*s) for s in itertools.combinations(ps,2))>3 for ps in pairs.values()):
                    continue
                # The third edge can validate a shared endpoint, but must not influence the fit.
                fitted = [ps[0] for ps in pairs.values()]
                try:
                    transform,error = register_parcel(fitted,list(pairs),ppf)
                except ValueError:
                    continue
                residuals = []
                for line,u,v,_ in matched:
                    projected = LineString([transform(p) for p in line.coords])
                    residuals.append(projected.hausdorff_distance(LineString([u,v])))
                if max(residuals)>LOT_LIMIT_FT:
                    continue
                by_corner = dict(zip(pairs,fitted))
                if all(tuple(p) in by_corner for p in lot):
                    sheet_lot = [by_corner[tuple(p)] for p in lot]
                    yield max(residuals+[error]),transform,ppf,sheet_lot,len(matched)
                    continue
                # With a curved frontage, require the independent drawn curve to close
                # both endpoints and agree with the entire county parcel perimeter.
                for curve in curves:
                    pts = list(curve.coords)
                    endpoints = []
                    for p in (pts[0],pts[-1]):
                        closest = sorted((math.dist(p,q),q) for q in fitted)
                        if closest[0][0] > 3:
                            break
                        endpoints.append(closest[0][1])
                    if len(endpoints)!=2 or endpoints[0]==endpoints[1]:
                        continue
                    fits = [LineString([by_corner[tuple(u)],by_corner[tuple(v)]]) for _,u,v,_ in matched]
                    fits.append(LineString([endpoints[0],*pts[1:-1],endpoints[1]]))
                    polygons = list(polygonize(fits))
                    if len(polygons)!=1:
                        continue
                    sheet_lot = list(polygons[0].exterior.coords)[:-1]
                    projected = Polygon([transform(p) for p in sheet_lot])
                    residual = projected.boundary.hausdorff_distance(actual_lot.boundary)
                    if projected.is_valid and residual <= LOT_LIMIT_FT:
                        yield max(residual,*residuals,error),transform,ppf,sheet_lot,len(matched)


def path_polygons(draw):
    """Only closed vector fill rings; open line or hatchwork is not an outline."""
    if not draw.get('fill') or min(draw['fill'])<.1 or max(draw['fill'])>.95:
        return []
    segments = [LineString([tuple(p) for p in pts]) for kind,*pts in draw['items'] if kind=='l']
    rects = [box(r.x0,r.y0,r.x1,r.y1) for kind,r,*_ in draw['items'] if kind=='re']
    return list(polygonize(segments))+rects


def site_outline_diagnostics(page, sheet_lot, ppf, *, geometry=False):
    """Identify closed mixed-area candidates, never promote them to wall geometry."""
    from shapely import set_precision
    from design_frontage import text_lines

    rows = list(text_lines(page))
    def table_value(title):
        values = {int(t.replace(',','')) for title_text,(x,y) in rows if title.fullmatch(title_text)
                  for t,(u,v) in rows if 0 < x-u < 28*ppf and abs(y-v)<.08*ppf
                  and re.fullmatch(r'-?\d[\d,]*', t)}
        return next(iter(values)) if len(values)==1 else None
    conditioned = table_value(re.compile(r'(?:FIRST|1ST) (?:LEVEL|FLOOR)'))
    exemption = table_value(re.compile(r'CARPORT EXEMPT(?:ION)?'))
    if not conditioned or not exemption:
        return None
    exemption = abs(exemption)
    lot = Polygon(sheet_lot)
    spans = {}
    for draw in page.get_drawings():
        r=draw['rect']
        short,long=sorted((r.width,r.height))
        if (draw.get('fill') != (0,0,0) or not .08*ppf<short<.17*ppf
                or not .14*ppf<long<4*ppf or not lot.covers(box(*r))):
            continue
        # The rectangle may be represented by two triangular subpaths sharing
        # a diagonal, or by one closed rectangle. Check its actual corners.
        corners = {(round(x,2),round(y,2)) for op,*items in draw['items'] if op=='l'
                   for x,y in items}
        expected = {(round(x,2),round(y,2)) for x in (r.x0,r.x1) for y in (r.y0,r.y1)}
        if corners!=expected and not (len(draw['items'])==1 and draw['items'][0][0]=='re'):
            continue
        h=r.width>r.height
        c=round((r.y0+r.y1 if h else r.x0+r.x1)/2,2)
        spans.setdefault((h,c),[]).append((r.x0,r.x1) if h else (r.y0,r.y1))
    lines=[]
    for (h,c),runs in spans.items():
        merged=[]
        for a,b in sorted(runs):
            if merged and a-merged[-1][1] <= 1.27*ppf:
                merged[-1][1]=max(b,merged[-1][1])
            else:
                merged.append([a,b])
        lines.extend(LineString([(a,c),(b,c)] if h else [(c,a),(c,b)]) for a,b in merged)
    audit=dict(conditioned_sqft=conditioned,carport_exemption_sqft=exemption)
    for grid_ft in (1/24,1/14.4):
        hits=[p for p in polygonize(unary_union([set_precision(line,grid_ft*ppf) for line in lines]))
              if not p.interiors and abs(p.area/ppf**2-(conditioned+exemption)) < .01*(conditioned+exemption)]
        if len(hits)==1:
            return {**audit,'mixed_outline_sqft':round(hits[0].area/ppf**2,2),
                    **({'polygon':hits[0]} if geometry else {}),
                    'status':'mixed-area candidate; not a wall footprint'}
    return {**audit,'status':'no unique outline matching conditioned plus carport'}


def ink_loops(page, scale, bounds):
    """Closed, solid black paths; node each pen width independently."""
    from collections import defaultdict
    from shapely import set_precision
    from auto_permit_roof import segments

    groups = defaultdict(list)
    for draw in page.get_drawings():
        if (draw['type'] != 's' or draw.get('color') != (0,0,0)
                or draw.get('dashes') not in (None, '', '[] 0')):
            continue
        for a,b in segments(draw):
            if math.dist(a,b) >= .15*scale and all(bounds.covers(Point(p)) for p in (a,b)):
                groups[round(draw.get('width') or 0,2)].append(set_precision(LineString((a,b)), scale/225))
    for width, lines in groups.items():
        for poly in polygonize(unary_union(lines)):
            if poly.is_valid and not poly.interiors and poly.area > 30*scale**2:
                yield width,poly


def proposed_site_unit(doc, page, lot, scale):
    """Tie an explicit proposed unit to independent ground-plan ink, not total GFA."""
    from auto_permit_roof import center, printed_scales, text_rows
    from shapely.affinity import scale as resize

    marks = []
    for x,y,u,v,text,*_ in page.get_text('blocks'):
        label = ' '.join(text.upper().split())
        # The CAD font can encode its D glyph as apostrophe. Limit the repair
        # to these exact phrases, not other text or status labels.
        match = re.fullmatch(r"(?:PROPOSE[D']|NEW) ([\d,]+)\s*(?:SF|SQ\.?\s*FT\.?) (?:A[D']U|ACCESSORY DWELLING UNIT)", label)
        if match and lot.covers(Point((x+u)/2,(y+v)/2)):
            marks.append((label,int(match[1].replace(',','')),Point((x+u)/2,(y+v)/2)))
    if len(marks)!=1:
        return None
    label,total,point = marks[0]
    loops = [(w,p) for w,p in ink_loops(page, scale, lot) if p.covers(point) and p.area <= total*scale**2]
    if not loops:
        return None
    candidates = []
    for floor in doc:
        rows = list(text_rows(floor))
        for title, rect in rows:
            if not re.fullmatch(r'(?:PROPOSED |NEW )?(?:GROUND|FIRST|1ST)(?: LEVEL)? FLOOR PLAN',title):
                continue
            x,y = center(rect)
            vertical = rect[3]-rect[1] > rect[2]-rect[0]
            scales = printed_scales([(t,r) for t,r in rows if math.dist((x,y),center(r)) <
                                     .14*max(floor.rect.width,floor.rect.height)
                                     and abs((center(r)[0]-x) if not vertical else (center(r)[1]-y)) <
                                     .16*min(floor.rect.width,floor.rect.height)])
            if len(scales)!=1:
                continue
            ppf, = scales
            # Use the ground viewport (exclude the neighbouring upper plan).
            others = [center(r)[int(vertical)] for t,r in rows if 'SECOND FLOOR PLAN' in t or '2ND FLOOR PLAN' in t]
            axis = int(vertical)
            station = (x,y)[axis]
            lo,hi = -1e5,1e5
            for v in others:
                if v>station: hi=min(hi,(station+v)/2)
                if v<station: lo=max(lo,(station+v)/2)
            bounds = box(-1e5,lo,1e5,hi) if vertical else box(lo,-1e5,hi,1e5)
            for _, outline in ink_loops(floor,ppf,bounds):
                source = resize(outline,1/ppf,-1/ppf,origin=(0,0))
                for pen,target in loops:
                    target_ft = resize(target,1/scale,-1/scale,origin=(0,0))
                    if abs(source.area/target_ft.area-1)>.01:
                        continue
                    try:
                        _,error = fit_footprint(list(source.exterior.coords)[:-1],target_ft)
                    except ValueError:
                        continue
                    if not any(target.equals(p['polygon']) for p in candidates):
                        candidates.append(dict(polygon=target, label=label, role='proposed_adu', floor_page=floor.number+1,
                                               reported_total_sqft=total, footprint_sqft=round(target_ft.area,2),
                                               floor_outline_sqft=round(source.area,2), shape_max_ft=round(error,4),
                                               site_line_weight=pen))
    return candidates[0] if len(candidates)==1 else None


def numbered_house_footprints(doc, page, lot, scale):
    """Recover complete site footprints, not floor or vertical placement, for a numbered group."""
    from auto_permit_roof import center, text_rows
    rows = list(text_rows(page))
    labels = [(t,Point(center(r))) for t,r in rows if re.fullmatch(r'HOUSE-\d+',t)]
    if len(labels)<2 or len({t for t,_ in labels})!=len(labels) or any(not lot.covers(p) for _,p in labels):
        return []
    areas = {}
    for sheet in doc:
        pieces = re.split(r'SQUARE FOOTAGE TABLE \(HOUSE-([\d &]+)\)\s*\n',sheet.get_text().upper())
        for ids, body in zip(pieces[1::2],pieces[2::2]):
            ground = re.match(r'LOWER LEVEL\s*\n([\d,]+)\s*S\.?F\.?',body)
            if not ground:
                continue
            # Stop at the end of the area table, never take an unrelated garage note.
            tail = re.match(r'(?:[A-Z0-9 &-]+\n[\d,]+\s*S\.?F\.?\n?)*',body[ground.end():].lstrip()).group()
            garage = re.search(r'(?m)^\d+ CAR GARAGE\n([\d,]+)\s*S\.?F\.?',tail)
            refs = [int(ground[1].replace(',',''))]
            if garage:
                refs.append(refs[0] + int(garage[1].replace(',','')))
            for n in re.findall(r'\d+',ids):
                areas.setdefault('HOUSE-'+n,set()).add((tuple(refs),sheet.number+1))
    loops = list(ink_loops(page,scale,lot))
    found = []
    for label,anchor in labels:
        if len(areas.get(label,()))!=1:
            return []
        refs, source = next(iter(areas[label]))
        matches = [(p,ref) for _,p in loops for ref in refs if p.covers(anchor) and abs(p.area/(scale**2*ref)-1)<=.01]
        if len(matches)!=1:
            return []
        polygon, expected = matches[0]
        if any(polygon.intersection(row['polygon']).area>.01 for row in found):
            return []
        ffe = {float(m[1]) for t,r in rows if (m:=re.fullmatch(r"F\.?F\.?E\.?[-:= ]+([\d.]+)'?",t)) and polygon.covers(Point(center(r)))}
        found.append(dict(label=label, polygon=polygon, area_sqft=round(polygon.area/scale**2,2),
                          area_page=source, expected_ground_sqft=expected,
                          ffe=next(iter(ffe)) if len(ffe)==1 else None))
    return found


def site_footprints(page, sheet_lot, ppf):
    inside = Polygon(sheet_lot)
    candidates = [poly for d in page.get_drawings() for poly in path_polygons(d)
                  if poly.area/ppf**2 > 80 and inside.buffer(ppf).covers(poly)]
    found = []
    for x0,y0,x1,y1,text,*_ in page.get_text('blocks'):
        label = ' '.join(text.split())
        if len(label)<105 and (FFE.match(label) or re.search(r'\b(?:RESIDENCE|PRIMARY (?:BLDG|BUILDING)|PROPOSED (?:HOUSE|ADU|GARAGE|CARPORT)|DETACHED GARAGE)\b',label,re.I)):
            hit = [p for p in candidates if p.covers(Point((x0+x1)/2,(y0+y1)/2))]
            if len(hit)==1:
                found.append((label,hit[0]))
    unique = []
    for label,shape in found:
        if not any(shape.equals(p) for _,p in unique):
            unique.append((label,shape))
    # A finished-floor label alone can fall on one fill patch of a fragmented
    # building. Do not claim the patch is the whole building.
    plan_text = page.get_text()
    areas = [float(s.replace(',','')) for s in re.findall(r'(?im)^\s*(?:1ST|FIRST|LOWER) FLOOR\s*\n\s*([\d,]+)\s*(?:SF|SQ\.?\s*FT\.?)\b', plan_text)]
    garage = [float(s.replace(',','')) for s in re.findall(r'(?im)^\s*GARAGE\s*\n\s*([\d,]+)\s*(?:SF|SQ\.?\s*FT\.?)\b', plan_text)]
    def plausible(poly):
        references = [areas[0]] if len(set(areas)) == 1 else []
        if references and len(set(garage)) == 1:
            references.append(areas[0] + garage[0])
        return any(.9 <= poly.area/(ppf**2 * ref) <= 1.15 for ref in references)
    filtered = [(label,poly) for label,poly in unique if not FFE.match(label) or plausible(poly)]
    # Some PDF exporters tessellate one hatch into several identical-color
    # polygons. Join only touching components with matching paint, retaining
    # the unique component at the FFE and checking it against the area table.
    if not filtered:
        groups = {}
        for draw in page.get_drawings():
            for poly in path_polygons(draw):
                if poly.area > 1 and inside.buffer(ppf).covers(poly):
                    groups.setdefault(draw['fill'], []).append(poly)
        matches = []
        labels = [(' '.join(t.split()), Point((x+u)/2,(y+v)/2)) for x,y,u,v,t,*_ in page.get_text('blocks')
                  if FFE.fullmatch(t.strip().rstrip("'"))]
        for label,point in labels:
            for patches in groups.values():
                union = unary_union([p.buffer(.06, join_style=2) for p in patches]).buffer(-.06, join_style=2)
                for p in getattr(union, 'geoms', [union]):
                    if isinstance(p, Polygon) and p.is_valid and not p.interiors and p.covers(point) and plausible(p):
                        matches.append((label,p))
        if len(matches)==1:
            return matches
    return filtered


def dimension_scale_control(page, ppf):
    """Require printed lengths centered on matching vector dimension lines in both axes."""
    lines = [[], []]
    for line in vector_lines(page):
        a,b = line.coords
        for axis in (0,1):
            u,v = sorted((a[axis],b[axis]))
            if v-u >= 7*ppf and abs(a[1-axis]-b[1-axis]) < .2:
                lines[axis].append((u,v,a[1-axis]))
    hits = {}
    for block in page.get_text('dict')['blocks']:
        for row in block.get('lines', []):
            text = ' '.join(s['text'].strip() for s in row['spans'])
            m = re.fullmatch(r'''(\d+)'\s*-\s*(\d+)(?:\s+(\d+)/(\d+))?"''', text.strip())
            if not m:
                continue
            ft,inch,n,d = m.groups()
            if n and not int(d):
                continue
            length = int(ft) + (int(inch)+(int(n)/int(d) if n else 0))/12
            if length < 8:
                continue
            axis = 0 if abs(row['dir'][0]) > .99 else 1 if abs(row['dir'][1]) > .99 else None
            if axis is None:
                continue
            x,y,u,v = row['bbox']; xy = ((x+u)/2,(y+v)/2)
            choices = {(lo,hi,s) for lo,hi,s in lines[axis] if abs((hi-lo)/ppf-length) <= .07
                       and abs((lo+hi)/2-xy[axis]) <= .16*(hi-lo) and abs(xy[1-axis]-s) <= 9}
            if len(choices) == 1:
                lo,hi,s = choices.pop()
                hit = dict(axis='x' if axis==0 else 'y', written=text, line=[lo,hi,s], error_in=round(abs((hi-lo)/ppf-length)*12,3))
                if axis not in hits or hits[axis][0] < length:
                    hits[axis] = length,hit
    return [hits[a][1] for a in (0,1)] if len(hits)==2 else None


def fit_floor_walls(walls, target):
    """Rigidly register architectural wall faces; the inferred slab is not a control.

    Site perimeter runs withheld from fitting must agree as well. The fit does not
    certify that every parsed wall belongs to the enclosed house.
    """
    from shapely import contains_xy
    from shapely.geometry.polygon import orient
    import numpy as np

    boundary = list(orient(target.simplify(.065)).exterior.coords)
    edges = [(a,b,math.dist(a,b)) for a,b in zip(boundary,boundary[1:]) if math.dist(a,b) > .25]
    longest = sorted(edges, key=lambda e:e[2], reverse=True)
    control = longest[1::3]
    fit_edges = [e for e in edges if e not in control]
    if len(control)<2:
        raise ValueError('Insufficient independent footprint runs')
    # Nearest approach between surveyed outside faces and a drawn wall solid.
    solids = unary_union([LineString((w['a'],w['b'])).buffer(w['t']/2, cap_style=3) for w in walls])
    wall_band = solids.buffer(.50)
    def samples(rows):
        return np.array([[(a[k]+(b[k]-a[k])*i/(n+1)) for k in (0,1)]
                         for a,b,length in rows for n in [max(1,round(length))] for i in range(1,n+1)])
    train,test = samples(fit_edges),samples(control)
    wall_lines=[(w['a'],w['b']) for w in walls if math.dist(w['a'],w['b'])>=4]
    u,v,_ = longest[0]
    base = math.atan2(v[1]-u[1],v[0]-u[0])
    attempts=[]
    for turn in range(4):
        a = base + turn*math.pi/2
        c,s = math.cos(a),math.sin(a)
        inv=np.array([[c,-s],[s,c]])
        rotated = train@inv
        offsets=[set(),set()]
        for p,q,length in fit_edges:
            if length < 5:
                continue
            x,y=np.array([p,q])@inv
            axis=int(abs(x[0]-y[0])>abs(x[1]-y[1]))
            if abs(x[axis]-y[axis]) > .12:
                continue
            for r,t in wall_lines:
                if abs(r[axis]-t[axis]) < .12:
                    offsets[axis].add(round(((x[axis]+y[axis])-(r[axis]+t[axis]))/.25)*.125)
        if not all(offsets) or len(offsets[0])*len(offsets[1])>150000:
            continue
        shifts=np.array(list(itertools.product(*[sorted(o) for o in offsets])))
        best=(0,None)
        for start in range(0,len(shifts),512):
            batch=shifts[start:start+512]
            coords=rotated[None,:,:]-batch[:,None,:]
            vals=contains_xy(wall_band,coords[:,:,0],coords[:,:,1]).mean(axis=1)
            i=int(vals.argmax())
            if vals[i]>best[0]: best=float(vals[i]),batch[i]
        if best[1] is not None:
            attempts.append((best[0],best[1],inv))
    attempts.sort(key=lambda row:row[0], reverse=True)
    if not attempts or attempts[0][0]<.92 or (len(attempts)>1 and attempts[0][0]-attempts[1][0]<.07):
        raise ValueError('Floor walls do not support one unambiguous rigid footprint fit')
    score,offset,inv=attempts[0]
    # Resolve the centerline-to-exterior-face offset by minimizing distances,
    # using fitting samples only. Holdouts participate only in acceptance.
    def distances(points):
        from shapely import distance, points as to_points
        return distance(solids,to_points(points))
    best=min((float(np.mean(distances(train@inv-offset-[i,j])**2)),i,j)
             for i,j in itertools.product(np.arange(-.375,.376,.0625),repeat=2))
    offset=offset+best[1:]
    d=distances(test@inv-offset)
    coverage=float(np.mean(d<=.5))
    if coverage<.87 or np.quantile(d,.90)>.65:
        raise ValueError(f'Withheld perimeter fails wall-face fit ({coverage:.0%} within 6 in)')
    return (lambda p:[round(float(v),4) for v in (np.asarray(p)+offset)@inv.T]), dict(
        wall_supported_fraction=round(coverage,4),fit_wall_supported_fraction=round(score,4),
        withheld_wall_p90_in=round(float(np.quantile(d,.9)*12),2), withheld_wall_max_in=round(float(max(d)*12),2),
        withheld_wall_samples=len(d), withheld_wall_runs=len(control))


def assign_footprints(plans, sites):
    """Complete one-to-one rigid assignment of category-equivalent outlines."""
    from shapely.affinity import affine_transform

    if not plans or len(plans) != len(sites):
        raise ValueError('No complete one-to-one footprint assignment')
    if len(plans) > 12:
        raise ValueError('Too many buildings for footprint assignment')
    for first, second in itertools.combinations(sites.values(), 2):
        if first.is_valid and second.is_valid and first.intersection(second).area > .01:
            raise ValueError('Site building footprints overlap')
    names, labels = list(plans), list(sites)
    edges = {}
    for i, name in enumerate(names):
        for j, label in enumerate(labels):
            target = sites[label]
            matches = []
            for source in plans[name]:
                if not source.is_valid or not target.is_valid or target.area <= 0 or abs(source.area/target.area-1) > .01:
                    continue
                try:
                    transform, error = fit_footprint(list(source.exterior.coords)[:-1], target, precise=True)
                except ValueError:
                    continue
                a, b, c = (transform(p) for p in ((0,0),(100,0),(0,100)))
                placed = affine_transform(source, [(b[0]-a[0])/100,(c[0]-a[0])/100,
                                                   (b[1]-a[1])/100,(c[1]-a[1])/100,*a])
                overlap = placed.intersection(target).area/placed.union(target).area
                if overlap >= .99:
                    matches.append(dict(site=label, transform=transform, error_ft=error, iou=overlap,
                                        floor_outline_sqft=source.area, site_outline_sqft=target.area))
            if matches:
                edges[i,j] = min(matches,key=lambda r:r['error_ft'])
    # Solve the assignment with a subset dynamic program. Keep the two best
    # solutions at each subset to detect a competing complete assignment.
    states = {0:[(0.,0,())]}
    for i, name in enumerate(names):
        upcoming = {}
        for mask, rows in states.items():
            for j,label in enumerate(labels):
                if mask & (1<<j) or (i,j) not in edges:
                    continue
                dest = upcoming.setdefault(mask | (1<<j), [])
                # Quantization is for tie-breaking only. It cannot make an
                # out-of-tolerance shape eligible or change a transform.
                cost = round(edges[i,j]['error_ft']*48)
                dest.extend((e+cost, n+int(name.casefold()!=label.casefold()), (*seq,j)) for e,n,seq in rows)
                dest.sort()
                del dest[2:]
        states = upcoming
    solutions = states.get((1<<len(names))-1, [])
    if not solutions:
        raise ValueError('No complete one-to-one footprint assignment')
    if len(solutions)>1 and solutions[0][:2]==solutions[1][:2]:
        raise ValueError('Footprint assignment is ambiguous')
    return {name:edges[i,j] for i,(name,j) in enumerate(zip(names,solutions[0][2]))}


def fit_footprint(outline, target, *, precise=False):
    """Rigid fit; reject different silhouettes, reflections and ambiguous rotations."""
    from shapely.affinity import rotate, translate
    from shapely.geometry.polygon import orient

    source = Polygon(outline)
    if not source.is_valid or source.area < 30 or abs(source.area/target.area-1) > .15:
        raise ValueError('Floor outline and site footprint disagree in area or are invalid')
    def directions(polygon):
        pts = list(orient(polygon,sign=1).simplify(.15).exterior.coords)
        edges = sorted(((math.dist(a,b),math.atan2(b[1]-a[1],b[0]-a[0])) for a,b in zip(pts,pts[1:])),reverse=True)
        return [a for _,a in edges[:6]]
    angles = {round((b-a)%(2*math.pi),4) for a in directions(source) for b in directions(target)}
    attempts = []
    tx, ty = target.centroid.coords[0]
    for angle in angles:
        rotated = rotate(source,angle,origin=(0,0),use_radians=True)
        x,y = rotated.centroid.coords[0]
        dx,dy = tx-x,ty-y
        position = translate(rotated,dx,dy)
        err = position.boundary.hausdorff_distance(target.boundary)
        if err<=1 and position.intersection(target).area/position.union(target).area>=.94:
            attempts.append((err,angle,dx,dy))
    if not attempts:
        raise ValueError('Floor contour fails footprint agreement (1 ft perimeter / 94% overlap)')
    err,a,x,y = min(attempts)
    if any(e-err<.3 and abs(math.remainder(b-a,2*math.pi))>.02 for e,b,*_ in attempts):
        raise ValueError('Footprint rotation is ambiguous')
    c,s = math.cos(a),math.sin(a)
    def transform(p):
        q = [c*p[0]-s*p[1]+x,s*p[0]+c*p[1]+y]
        return q if precise else [round(v,3) for v in q]
    return transform,err


def story_rise(doc, pages):
    """Cross-check printed elevation datum rows across separate sheets."""
    from statistics import median
    from parse_plan_pdf import scale_ppf

    candidates = {}
    for n in pages:
        page = doc[n-1]
        scale = scale_ppf(page.get_text())
        if not scale:
            continue
        rows = [(x,y,' '.join(t.lower().split())) for x,_,_,y,t,*_ in page.get_text('blocks')]
        hits = []
        for x,y,t in rows:
            if not FFE.match(t):
                continue
            neighbors = [(y-v)/scale for u,v,label in rows if abs(x-u)<scale
                         and label in ('2nd fin. flr.', 'fin. flr.', 'second floor') and 7<(y-v)/scale<16]
            if len(neighbors)==1:
                hits.extend(neighbors)
        if hits and max(hits)-min(hits)<.18:
            candidates[n] = median(hits)
    if len(candidates)>=2 and max(candidates.values())-min(candidates.values())<=.125:
        return {'rise_ft':round(median(candidates.values()),3), 'pages':list(candidates),
                'method':'scaled labeled elevation rows; not a written dimension'}
    return None


def terrain_perimeter(terrain, footprint):
    """Sample every corner and each edge at intervals of at most one foot."""
    w,h = terrain['grid_size']
    dx,dy = terrain['cell_ft']
    x0,y0,_ = terrain['vertices'][0]
    benchmark = terrain['origin_elevation_ft']
    def ground(x,y):
        u,v = (x-x0)/dx, (y0-y)/dy
        j,i = math.floor(u), math.floor(v)
        if not (0<=i<h-1 and 0<=j<w-1):
            raise ValueError('Footprint extends beyond DEM')
        a,b,c,d = [terrain['vertices'][idx][2] for idx in (i*w+j,i*w+j+1,(i+1)*w+j,(i+1)*w+j+1)]
        s,t = u-j,v-i
        return benchmark+(a+s*(b-a)+t*(c-a) if s+t<=1 else d+(1-s)*(c-d)+(1-t)*(b-d))
    stations=[]
    for a,b in zip(footprint,footprint[1:]+footprint[:1]):
        steps=math.ceil(math.dist(a,b))
        for i in range(steps):
            x,y=(u+(v-u)*i/steps for u,v in zip(a,b))
            stations.append([x,y,ground(x,y)])
    return stations


def grade_contact(terrain, footprint, ffe_ft):
    clearances = [ffe_ft-z for _,_,z in terrain_perimeter(terrain,footprint)]
    return {'samples':len(clearances),'min_clearance_ft':round(min(clearances),3),
            'max_clearance_ft':round(max(clearances),3), 'below_grade':min(clearances)<-1/12,
            'foundation_contact':'unverified; finished floor is not foundation bottom'}


def terrain_floor(terrain, footprint, ffe_ft, benchmark, average_clearance, minimum_clearance):
    from statistics import mean
    samples=terrain_perimeter(terrain,footprint)
    grades=[s[2] for s in samples]
    absolute=bool(benchmark and terrain.get('vertical_datum')=='NAVD88' and ffe_ft is not None)
    proposals=[]
    if average_clearance is not None:
        proposals.append(mean(grades)+average_clearance)
    if minimum_clearance is not None:
        proposals.append(max(grades)+minimum_clearance)
    floor=ffe_ft if absolute else max(proposals,default=None)
    if floor is None:
        return None, {'datum_verified':False,'estimated':False}
    audit=grade_contact(terrain,footprint,floor)
    return floor, {**audit,'datum_verified':absolute,'estimated':not absolute,'floor_elevation_ft':floor,
                   'permit_average_clearance_ft':average_clearance,'permit_min_clearance_ft':minimum_clearance}
