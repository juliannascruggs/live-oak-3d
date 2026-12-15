"""Register a two-bank return stair using the shared lower flight on both sheets.

Coordinates inside detection are PDF points in (travel, across) order. A
candidate needs an UP end, a DN end on the adjacent bank, and drawn landing
edges. A partial flight alone never sets the story rise or the opening.
"""
from bisect import bisect_left
import re
import statistics

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union


def detect_tread_banks(horizontal, vertical, ppf, *, minimum=6):
    """Find repeated stations on both axes without treating interleaved ink as treads."""
    result = []
    for axis, lines in (('h', horizontal), ('v', vertical)):
        rows = sorted({(c, a, b) for c, a, b, _ in lines if 2.5*ppf <= b-a <= 5*ppf})
        candidates = set()
        end_tol = .12*ppf
        station_tol = .045*ppf
        for i, (c, a, b) in enumerate(rows):
            first = bisect_left(rows, (c+.75*ppf,), i+1)
            stop = bisect_left(rows, (c+1.05*ppf+1e-8,), first)
            for d, da, db in rows[first:stop]:
                pitch = d-c
                if abs(da-a)>end_tol or abs(db-b)>end_tol:
                    continue
                run = [(c,a,b), (d,da,db)]
                while True:
                    station = c+len(run)*pitch
                    j = bisect_left(rows, (station-station_tol,))
                    matches = []
                    while j < len(rows) and rows[j][0] <= station+station_tol:
                        r = rows[j]
                        if abs(r[1]-a)<=end_tol and abs(r[2]-b)<=end_tol:
                            matches.append(r)
                        j += 1
                    if not matches:
                        break
                    run.append(min(matches, key=lambda r: (abs(r[0]-station), abs(r[1]-a)+abs(r[2]-b))))
                if len(run) >= minimum:
                    candidates.add(tuple(run))
        selected = []
        for run in sorted(candidates, key=lambda r: (-len(r), r)):
            # Suppress shorter alternate sequences through substantially the
            # same bank, not adjacent parallel flights of a return staircase.
            a,b,lo,hi = bounds(run)
            if any(min(b,d)-max(a,c) > .5*(b-a) and min(hi,y)-max(lo,x) > .8*(hi-lo)
                   for c,d,x,y in selected):
                continue
            selected.append((a,b,lo,hi))
            result.append((axis,list(run)))
    return sorted(result, key=lambda r: (r[0], r[1][0]))


def bounds(run):
    return (run[0][0], run[-1][0], statistics.median(x[1] for x in run),
            statistics.median(x[2] for x in run))


def terminal_markers(page, pattern):
    return [((x0+x1)/2, (y0+y1)/2) for x0,y0,x1,y1,t,*_ in page.get_text('words')
            if re.fullmatch(pattern, t, re.I)]


def dashed_nosings(page, ppf):
    """Recover repeated short, equally spaced dash ink, only as stair evidence."""
    from collections import defaultdict

    cols = defaultdict(set)
    for path in page.get_drawings():
        w = path.get('width') or 0
        if path['type'] != 's' or not 0 < w < .08*ppf:
            continue
        for op, *args in path['items']:
            if op != 'l':
                continue
            a, b = args
            for axis, ((c,d),(e,f)) in (('v',(tuple(a),tuple(b))),
                                         ('h',(tuple(a)[::-1],tuple(b)[::-1]))):
                if abs(c-e) <= .005*ppf and .22*ppf <= abs(d-f) <= .65*ppf:
                    cols[axis,round((c+e)/2,2),round(w,3)].add(tuple(sorted((round(d,2),round(f,2)))))
    out = {'v': [], 'h': []}
    for (axis, at, w), group in cols.items():
        group = sorted(group)
        for i,(a,b) in enumerate(group[:-3]):
            dash = b-a
            gap = group[i+1][0]-b
            if not .10*ppf <= gap <= .35*ppf:
                continue
            end = b
            for j,(c,d) in enumerate(group[i+1:],2):
                if abs(c-end-gap)>.02*ppf or abs(d-c-dash)>.02*ppf:
                    break
                end = d
                if j >= 4 and 2.5*ppf <= end-a <= 5*ppf:
                    out[axis].append((at,a,end,w))
    return out


def upper_return(lower, upper):
    result = _upper_return(lower, upper)
    if result is not None:
        return result
    if not lower.get('_stair_ink', {}).get('dashed') or not upper.get('_stair_ink', {}).get('dashed'):
        return None
    patched = []
    for floor in (lower,upper):
        ink = floor['_stair_ink']
        ppf = floor['_ppf']
        primary = ink['runs']
        dash = ink['dashed']
        runs = detect_tread_banks(dash['h'],dash['v'],ppf)
        axes = dict(ink['axes'])
        supported = []
        for axis, run in runs:
            a,b,c,d = bounds(run)
            pitch = statistics.median(v[0]-u[0] for u,v in zip(run,run[1:]))
            perp,along = ink['axes'][axis]
            if not any(o==axis and min(b,t)-max(a,s) >= .65*(b-a)
                       and -.05*ppf <= max(c,u)-min(d,v) <= .65*ppf
                       for o,r in primary for s,t,u,v in (bounds(r),)):
                continue
            # Dashing can stop at a continuous cut/landing edge. Admit a
            # terminal only if its actual stroke spans both sides of the bank.
            for at in (a-pitch,b+pitch):
                matches = [s for s,u,v,_ in perp if abs(s-at)<.04*ppf
                           and abs(u-c)<.08*ppf and abs(v-d)<.08*ppf]
                if matches and max(matches)-min(matches)<.02*ppf:
                    run = sorted([*run,(statistics.median(matches),c,d)])
            supported.append((axis,run))
            axes[axis] = (list(axes[axis][0])+[(s,u,v,1) for s,u,v in run],along)
        if not supported:
            return None
        patched.append({**floor,'_stair_ink':{**ink,'runs':primary+supported,'axes':axes,
                                               'projected_runs':supported}})
    result = _upper_return(*patched, projected=True)
    if result:
        result[0]['src'] += '; solid and projected dashed nosings on both views'
    return result


def _upper_return(lower, upper, *, projected=False):
    """Return a unique assembly and plan shift, or leave the original evidence unresolved."""
    if not upper.get('datum_src') or not lower.get('_stair_ink') or not upper.get('_stair_ink'):
        return None
    ppf = lower['_ppf']
    if ppf != upper['_ppf']:
        return None
    ground, top = lower['_stair_ink'], upper['_stair_ink']
    matches = []
    for o, run in ground['runs']:
        if projected and (o,run) in ground['projected_runs']:
            continue
        a,b,c,d = bounds(run)
        pitch = statistics.median(v[0]-u[0] for u,v in zip(run,run[1:]))
        uv = lambda xy: tuple(xy) if o == 'v' else tuple(reversed(xy))
        starts = {s for xy in ground['up'] for u,v in [uv(xy)] for s,e in ((1,a),(-1,b))
                  if abs(u-e)<.9*ppf and c-.1*ppf<=v<=d+.1*ppf}
        if len(starts)!=1:
            continue
        sign, = starts
        # Search the drawing in ascending coordinates even for a reversed stair.
        def bank(r):
            return sorted([(sign*u,v,w) for u,v,w in r])
        base = bank(run)
        for i,(oi,ri) in enumerate(top['runs']):
            if oi!=o:
                continue
            r0=bank(ri)
            ua,ub,va,vb=bounds(r0)
            shift_u=ua-base[0][0]
            shift_v=vb-d   # use coincident edge; opposite edge may step around framing
            if (abs((vb-va)-(d-c))>.4*ppf or
                any(not any(abs(u+shift_u-x)<.08*ppf for x,_,_ in r0) for u,_,_ in base)):
                continue
            for j,(oj,rj) in enumerate(top['runs']):
                if i==j or oj!=o:
                    continue
                r1=bank(rj)
                wa,wb,vc,vd=bounds(r1)
                if not -.05*ppf <= max(va,vc)-min(vb,vd)<=.65*ppf:
                    continue
                if not any(abs(sign*u-wa)<2*ppf and vc<=v<=vd for u,v in map(uv,top['down'])):
                    continue
                strokes_perp, strokes_along = top['axes'][o]
                # The two visible pitch chains can break at the trim of a wall.
                # Follow actual aligned riser strokes up to the common landing edge.
                end=max(ub,wb)
                if abs(end-min(ub,wb))>4*pitch:
                    continue
                def extend(last, lo, hi):
                    while last+pitch<end+.08*ppf:
                        candidates={round(sign*x,2) for x,y,z,_ in strokes_perp
                                    if abs(sign*x-last-pitch)<.1*pitch and min(hi,z)-max(lo,y)>.85*(hi-lo)}
                        if len(candidates)!=1:
                            break
                        last=candidates.pop()
                    return last
                if abs(extend(ub,va,vb)-end)>.08*ppf or abs(extend(wb,vc,vd)-end)>.08*ppf:
                    continue
                # Require drawn sides across the whole landing depth. There may
                # be two coplanar-looking halves (the middle line is a riser).
                lo,hi=min(va,vc),max(vb,vd)
                far_candidates=set()
                for v,x,y,_ in strokes_along:
                    start,far=sorted((sign*x,sign*y))
                    if (abs(v-hi)<.11*ppf and start<=end+.05*ppf and 2.5*ppf<far-end<4.5*ppf):
                        if any(abs(k-lo)<.36*ppf and min(sign*f,sign*g)<=end+.05*ppf and
                               max(sign*f,sign*g)>=far-.12*ppf for k,f,g,_ in strokes_along):
                            far_candidates.add(round(far,1))
                if not far_candidates or max(far_candidates)-min(far_candidates)>.14*ppf:
                    continue
                far=max(far_candidates)
                split_edges = [v for v,x,y,_ in strokes_along
                               if min(vb,vd)-.06*ppf<=v<=max(va,vc)+.06*ppf
                               and abs(min(sign*x,sign*y)-end)<.11*ppf
                               and abs(max(sign*x,sign*y)-far)<.11*ppf]
                split = statistics.median(split_edges) if split_edges else None
                # Each bank has a marked riser at both ends. An additional
                # riser may divide the landing only when its edge is drawn.
                n0,n1 = round((end-ua)/pitch)+1,round((end-wa)/pitch)+1
                risers=n0+n1+(split is not None)
                note = [int(t) for t in top.get('riser_notes', [])]
                if note and risers not in note:
                    continue
                if not 6<=12*(upper['z']-lower['z'])/risers<=8:
                    continue
                # The upper foot of the lower bank must coincide with the
                # measured ground bank, not a bbox-centered story offset.
                def rect(u0,u1,v0,v1):
                    return [[round(x/ppf,4),round(-y/ppf,4)] for x,y in
                            (uv((sign*u0,v0)),uv((sign*u1,v0)),uv((sign*u1,v1)),uv((sign*u0,v1)))]
                def asvec(u,v):
                    x,y=uv((sign*u,v))
                    return [x,-y]
                direction=asvec(1,0)
                ascend_low = va<vc
                landings=[dict(poly=rect(end,far,lo,hi), step=n0)] if split is None else [
                    dict(poly=rect(end,far,lo if ascend_low else split,split if ascend_low else hi),step=n0),
                    dict(poly=rect(end,far,split if ascend_low else lo,hi if ascend_low else split),step=n0+1)]
                # Last tread on the descending symbol is the finished floor
                # edge itself. Its slab is not part of the void.
                flights=[dict(poly=rect(ua,end,va,vb),run_dir=direction,steps=n0,base_step=0),
                         dict(poly=rect(end,wa,vc,vd),run_dir=[-v for v in direction],steps=n1,base_step=risers-n1)]
                # The two banks can start at different stations: preserve
                # the top approach on the short bank instead of cutting it out.
                hole=rect(max(ua,wa),far,lo,hi)
                if abs(ua-wa)>.01:
                    longer=rect(min(ua,wa),max(ua,wa),va,vb) if ua<wa else rect(min(ua,wa),max(ua,wa),vc,vd)
                    footprint=Polygon(hole).union(Polygon(longer))
                    if not isinstance(footprint,Polygon):
                        continue
                    hole=[list(p) for p in footprint.exterior.coords[:-1]]
                matches.append((dict(flights=flights,landings=landings,risers=risers,up_to=upper['level'],
                                     id=f"return{lower['level']}", poly=hole,
                                     src=f"pdf:p{lower['_page']+1},p{upper['_page']+1}:registered-treads+UP+DN+landing;{upper['datum_src']}"),
                                [v/ppf for v in asvec(-shift_u,-shift_v)]))
    return matches[0] if len(matches)==1 else None


def diagonal_strokes(page, ppf):
    """Straight diagonal pen strokes, not the sides of filled paths."""
    return [tuple(sorted((tuple(a), tuple(b)))) for path in page.get_drawings()
            if not path.get('fill') and path.get('width') and path.get('color') == (0,0,0)
            and path.get('dashes') in (None, '', '[] 0')
            for kind,*pts in path['items'] if kind=='l' for a,b in [pts]
            if min(abs(a.x-b.x),abs(a.y-b.y)) > .12*ppf]


def corner_treads(landing, incoming, outgoing, diagonals, eps):
    """Split a measured landing only on continuous, boundary-to-boundary ink.

    Return pieces in ascending order. Disconnected slivers, crossings and
    hatching that doesn't form a simple chain cannot determine riser count.
    All inputs here are in sheet points.
    """
    rim = landing.boundary
    edges = [LineString([a,b]) for a,b in zip(landing.exterior.coords, list(landing.exterior.coords)[1:])]
    cuts = set()
    for a,b in diagonals:
        line = LineString([a,b])
        if not landing.buffer(eps).covers(line) or line.length < landing.area**.5*.4:
            continue
        ends = [Point(q) for q in (a,b)]
        if any(rim.distance(q)>eps for q in ends):
            continue
        def snap(q):
            for v in landing.exterior.coords[:-1]:
                if q.distance(Point(v))<=eps:
                    return v
            edge = min(edges,key=lambda e:e.distance(q))
            return tuple(edge.interpolate(edge.project(q)).coords[0])
        coords = tuple(sorted(snap(q) for q in ends))
        cut = LineString(coords)
        if landing.contains(cut.interpolate(.5, normalized=True)):
            cuts.add(coords)
    if not cuts:
        return [landing]
    if len(cuts)>2:
        return None
    parts = list(polygonize(unary_union([rim, *(LineString(c) for c in cuts)])))
    if len(parts)!=len(cuts)+1 or any(p.area<.08*landing.area for p in parts):
        return None
    def touching(segment):
        return [p for p in parts if p.boundary.intersection(segment).length > .8*segment.length]
    first,last = touching(incoming),touching(outgoing)
    if len(first)!=1 or len(last)!=1 or first==last:
        return None
    ordered = [first[0], *(p for p in parts if p not in (first[0],last[0])), last[0]]
    if any(a.boundary.intersection(b.boundary).length<=eps for a,b in zip(ordered,ordered[1:])):
        return None
    return ordered


def quarter_turn(lower, upper):
    """Register an L stair with a drawn landing and shared foot-side treads."""
    ppf = lower['_ppf']
    ground, top = (f.get('_stair_ink', {}) for f in (lower, upper))
    if (ppf != upper['_ppf'] or not upper.get('datum_src') or not ground.get('up')
            or not top.get('down') or not top.get('axes')):
        return None
    axes = top['axes']
    short = detect_tread_banks(axes['h'][0], axes['v'][0], ppf, minimum=5)
    eps = .20*ppf
    matches = []
    for axis, first in short:
        uv = lambda p: tuple(p) if axis=='v' else tuple(reversed(p))
        raw, sides = axes[axis]
        pitch = (first[-1][0]-first[0][0])/(len(first)-1)
        a,b,c,d = bounds(first)
        for other, second in short:
            if axis == other:
                continue
            e,f,g,h = bounds(second)
            q = (second[-1][0]-second[0][0])/(len(second)-1)
            if abs(q-pitch)>.055*ppf:
                continue
            for sign, start, turn, contact, outside in ((1,a,b,g,h),(-1,b,a,h,g)):
                if abs(turn-contact)>eps:
                    continue
                for exit_sign, join, exit_at, inner, outer in ((1,e,f,d,c),(-1,f,e,c,d)):
                    # A partial bank may stop at the landing-defining riser;
                    # recover an adjacent station only if the full stroke exists.
                    def stroke(rows, station, lo, hi, tol):
                        return any(w>0 and abs(n-station)<tol and x<=lo+eps and y>=hi-eps
                                   for n,x,y,w in rows)
                    if abs(join-inner)>eps:
                        if abs(join-exit_sign*q-inner)>eps or not stroke(sides,inner,g,h,eps):
                            continue
                        extra = 1
                    else:
                        extra = 0
                    down = [(u,v) for u,v in map(uv,top['down']) if g-eps<u<h+eps]
                    if not any(abs(v-exit_at)<ppf for _,v in down):
                        terminal = exit_at+exit_sign*q
                        edges = {n for n,x,y,w in sides if w>0 and abs(n-terminal)<.10*ppf
                                 and abs(x-g)<eps and abs(y-h)<eps and any(abs(v-n)<ppf for _,v in down)}
                        if len(edges)!=1:
                            continue
                        exit_at = edges.pop()
                        extra += 1
                    if not (stroke(raw,outside,min(c,d),max(c,d),eps)
                            and stroke(sides,outer,min(turn,outside),max(turn,outside),eps)
                            and stroke(sides,inner,g,h,eps)):
                        continue
                    starts = [(start,len(first))]
                    before = start-sign*pitch
                    witness = [n for n,x,y,w in raw if w>0 and abs(n-before)<.10*ppf
                               and abs(x-c)<eps and abs(y-d)<eps]
                    if witness:
                        starts = [(min(witness,key=lambda n:abs(n-before)),len(first)+1)]
                    for start_at, n0 in starts:
                        n1 = len(second)+extra
                        corner = Polygon([(turn,c),(outside,c),(outside,d),(turn,d)])
                        pieces = corner_treads(corner, LineString([(turn,c),(turn,d)]),
                                               LineString([(turn,inner),(outside,inner)]),
                                               [(uv(a),uv(b)) for a,b in top.get('diagonals', ())], .055*ppf)
                        if pieces is None:
                            continue
                        risers = n0+n1+len(pieces)-1
                        if top.get('riser_notes') and str(risers) not in top['riser_notes']:
                            continue
                        marks = [start_at]+[x[0] for x in first if abs(x[0]-start_at)>.1]
                        low_raw = ground.get('axes',{}).get(axis,([],[]))[0]
                        for u,x,y,w in low_raw:
                            if not w or abs((y-x)-(d-c))>eps:
                                continue
                            du,dv = u-start_at,y-d
                            if not any(abs(s-u)<ppf and x-eps<t<y+eps for s,t in map(uv,ground['up'])):
                                continue
                            if sum(any(k>0 and abs(j-(n+du))<.10*ppf and
                                       ((abs(l-(c+dv))<eps and r-l>.3*(d-c)) or
                                        (abs(r-(d+dv))<eps and r-l>.3*(d-c)))
                                       for j,l,r,k in low_raw) for n in marks[:4])<3:
                                continue
                            # Snap the corner to the first flight's terminal, within
                            # the measured tolerance, so the meshes share a seam.
                            def rect(i,j,k,l):
                                return [[round(x/ppf,4),round(-y/ppf,4)]
                                        for x,y in map(uv,((i,k),(j,k),(j,l),(i,l)))]
                            def direction(u,v):
                                x,y=uv((u,v)); return [x,-y]
                            flights=[dict(poly=rect(start_at,turn,c,d),run_dir=direction(sign,0),steps=n0,base_step=0),
                                     dict(poly=rect(turn,outside,inner,exit_at),run_dir=direction(0,exit_sign),steps=n1,base_step=risers-n1)]
                            landing=rect(turn,outside,c,d)
                            treads=[dict(poly=[[round(x/ppf,4),round(-y/ppf,4)]
                                               for x,y in map(uv,p.exterior.coords[:-1])],step=n0+k)
                                    for k,p in enumerate(pieces)]
                            turn_source = 'quarter-winders' if len(pieces)>1 else 'quarter-landing'
                            hole=Polygon(flights[0]['poly']).union(Polygon(landing)).union(Polygon(flights[1]['poly']))
                            if not isinstance(hole,Polygon):
                                continue
                            dx,dy=uv((du,dv))
                            assembly=dict(id=f"turn{lower['level']}",risers=risers,up_to=upper['level'],flights=flights,
                                          landings=treads,poly=[list(p) for p in hole.exterior.coords[:-1]],
                                          src=f"pdf:p{lower['_page']+1},p{upper['_page']+1}:registered-treads+UP+DN+{turn_source};{upper['datum_src']}")
                            shift=(dx/ppf,-dy/ppf)
                            base = lower.get('_stair_base', {}).get('offset', 0)
                            rise = upper['z'] - lower['z'] - base
                            if not 6 <= 12*rise/risers <= 8:
                                continue
                            if base:
                                # The separate split-level hall must meet the actual foot.
                                foot = rect(start_at, start_at-sign*ppf/4, c, d)
                                approach = Polygon(foot).buffer(.025)
                                shifted = Polygon([(x+shift[0], y+shift[1]) for x,y in foot])
                                supports = [Polygon(s['poly']) for s in lower.get('local_steps', ())
                                            if abs(s['rise']-base)<.001]
                                if not supports or unary_union(supports).intersection(shifted).area < .3*approach.area:
                                    continue
                                assembly.update(base_offset=base, rise_inches=round(12*rise,3),
                                                riser_inches=round(12*rise/risers,3))
                                assembly['src'] += ';'+lower['_stair_base']['src']
                            if not any(s['poly']==assembly['poly'] and max(abs(a-b) for a,b in zip(shift,t))<.035
                                       for s,t in matches):
                                matches.append((assembly,shift))
    return matches[0] if len(matches)==1 else None


def stair_breaks(page, runs, ppf):
    """Find the two parts of a zigzag cut interrupting a tread bank."""
    ink = {tuple(sorted((tuple(a),tuple(b)))) for path in page.get_drawings()
           if not path.get('fill') and path.get('width') and path.get('color') == (0,0,0)
           for k,*points in path['items'] if k=='l' for a,b in [points]}
    result = []
    for axis, run in runs:
        a,b,lo,hi = bounds(run)
        for end, sign in [(a,-1),(b,1)]:
            tips = [[],[]]
            for line in ink:
                (u,v),(x,y) = line if axis=='v' else [p[::-1] for p in line]
                if not (.16*ppf < abs(x-u) < .85*ppf and .19*(hi-lo)<abs(y-v)<.65*(hi-lo)):
                    continue
                for along, across, other in ((u,v,y),(x,y,v)):
                    if not -.1*ppf <= sign*(along-end) <= 2.1*ppf:
                        continue
                    for i, side in enumerate((lo,hi)):
                        if abs(across-side)<.06*ppf and lo<other<hi:
                            tips[i].append(along)
            for u in tips[0]:
                for v in tips[1]:
                    if .4*ppf<abs(u-v)<1.9*ppf:
                        result.append((axis,min(u,v),max(u,v),lo,hi))
    return sorted(set(result))


def split_stations(lower, upper, upper_to_lower, pitch, tolerance):
    """Merge two witnessed sets in a common ascending plan frame.

    The shift comes from registration, not the pitch grid or desired count.
    Entries include the upper finished-floor edge (last rise), and lower
    entries begin at the first nosing, not at the bottom floor datum.
    """
    bottom = sorted(lower)
    top = sorted(x+upper_to_lower for x in upper)
    if not bottom or not top or bottom[0] >= top[0] or bottom[-1] >= top[-1]:
        return None
    unique = bottom.copy()
    shared = 0
    for x in top:
        if any(abs(x-y)<=tolerance for y in bottom):
            shared += 1
        else:
            unique.append(x)
    unique.sort()
    if any(abs(b-a-pitch)>tolerance for a,b in zip(unique,unique[1:])):
        return None
    return unique, [len(bottom), len(top)-shared, shared]


def straight_stair(lower, upper):
    """Match a complete straight flight to a bay interrupted by a cut mark."""
    ppf = lower['_ppf']
    ground, top = lower.get('_stair_ink'), upper.get('_stair_ink')
    if not upper.get('datum_src') or ppf!=upper['_ppf'] or not ground or not top:
        return None
    eps=.10*ppf
    matches=[]
    for o, run in ground['runs']:
        a,b,c,d=bounds(run)
        pitch=statistics.median(v[0]-u[0] for u,v in zip(run,run[1:]))
        n=len(run)
        if not 6 <= 12*(upper['z']-lower['z'])/n <= 8:
            continue
        uv=lambda p: tuple(p) if o=='v' else tuple(reversed(p))
        marked=lambda marks, end, lo, hi: any(lo-eps<v<hi+eps and abs(u-end)<ppf for u,v in map(uv,marks))
        for axis, bank in top['runs']:
            if axis!=o or len(bank)>=n:
                continue
            e,f,g,h=bounds(bank)
            if abs((h-g)-(d-c))>eps:
                continue
            q=statistics.median(v[0]-u[0] for u,v in zip(bank,bank[1:]))
            if abs(pitch-q)>eps/3:
                continue
            for sign, departure, terminal, exit_u, other in [(1,a,b,f,e),(-1,b,a,e,f)]:
                cut=[(x,y) for ax,x,y,l,r in top.get('breaks',()) if ax==o and abs(g-l)<eps and abs(h-r)<eps
                     and -.10*ppf <= (other-(x+y)/2)*sign <= 2*ppf]
                if len(cut)!=1:
                    continue
                if ground.get('up') and not marked(ground['up'], departure,c,d):
                    continue
                if top.get('down') and not marked(top['down'],exit_u,g,h):
                    continue
                du,dv=terminal-exit_u,c-g
                # A cut line sets the extent in the upper story; its deeper
                # corner is used so no part of the void is covered by a slab.
                end=min(cut[0]) if sign==1 else max(cut[0])
                if (end+du-departure)*sign < -eps:
                    continue
                if any(min(abs(u+du-v) for v,_,_ in run)>eps for u,_,_ in bank):
                    continue
                def rect(u,x,v,y):
                    return [[round(j/ppf,4),round(-k/ppf,4)] for j,k in map(uv,((u,v),(x,v),(x,y),(u,y)))]
                hole=rect(end,exit_u,g,h)
                flight=rect(departure-du,exit_u,g,h)
                dx,dy=uv((du,dv))
                rx,ry=uv((sign,0))
                matches.append((dict(id=f"straight{lower['level']}",poly=hole,up_to=upper['level'],risers=n,
                                     flights=[dict(poly=flight,run_dir=[rx,-ry],steps=n,base_step=0)],landings=[],
                                     src=f"pdf:p{lower['_page']+1},p{upper['_page']+1}:registered-treads+stair-cut;{upper['datum_src']}"),
                                (dx/ppf,-dy/ppf)))
    return matches[0] if len(matches)==1 else None


def reconcile_stair_ink(floor, stair, upper):
    """Discard wall pairs explained by ink inside the registered clear stair.

    Retain perimeter walls and the lower under-stair enclosure. A wall pair
    spanning the clear flight/landing is not a wall even if its ink is thick.
    """
    if len(stair['flights']) == 1:
        flight = Polygon(stair['flights'][0]['poly'])
        clear = Polygon(stair['poly']) if upper else flight
        # Below the upper void, a cross-stroke can be a real under-stair
        # partition. Do not erase side walls or hosts on either story.
        protected = {o['wall'] for o in floor['openings'] if o['kind'] != 'window'}
        rx,ry = stair['flights'][0]['run_dir']
        rejected = set()
        for w in floor['walls']:
            if w['id'] in protected or w['exterior']:
                continue
            line = LineString([w['a'],w['b']])
            dx,dy = w['b'][0]-w['a'][0],w['b'][1]-w['a'][1]
            if abs(dx*rx+dy*ry)<.03 and clear.buffer(.04).covers(line) and line.length>=1.5:
                rejected.add(w['id'])
        floor['walls'] = [w for w in floor['walls'] if w['id'] not in rejected]
        floor['openings'] = [o for o in floor['openings'] if o['wall'] not in rejected]
        return rejected
    if upper:
        clear = Polygon(stair['poly'])
    else:
        clear = Polygon(stair['flights'][0]['poly']).union(Polygon(stair['landings'][0]['poly']))
        # A single unsplit landing is clear across both banks.
    core = clear.buffer(-.20)
    return_flight = stair['flights'][1]
    bank = Polygon(return_flight['poly'])
    rx,ry=return_flight['run_dir']
    stations = [x*rx+y*ry for x,y in return_flight['poly']]
    start,end=min(stations),max(stations)
    pitch=(end-start)/(return_flight['steps']-1)
    protected = {o['wall'] for o in floor['openings'] if o['kind'] != 'window'}
    bad = set()
    replacements = {}
    if upper and floor.get('_stair_ink'):
        # A top riser is drawn across the flight at its terminal station.
        # Pairing it with parallel ink on the landing can extrude a wall
        # across the exit. The two raw strokes must explain the wall faces:
        # one ends at the flight edges, the other continues beside the exit.
        perpendicular, _ = floor['_stair_ink']['axes']['v' if rx else 'h']
        ppf = floor['_ppf']
        ox, oy = floor['_org']
        cross = 1 if rx else 0
        axis = 1-cross
        lo, hi = sorted({p[cross] for p in return_flight['poly']})
        terminal = max(p[axis] for p in return_flight['poly']) if rx+ry>0 else min(p[axis] for p in return_flight['poly'])
        direction = rx+ry
        def model(c, a, b):
            if rx:
                return c/ppf-ox, -b/ppf-oy, -a/ppf-oy
            return -c/ppf-oy, a/ppf-ox, b/ppf-ox
        ink = [model(c,a,b) for c,a,b,w in perpendicular if w>0]
        for w in floor['walls']:
            if w['id'] in protected or w.get('exterior'):
                continue
            t = w['t']
            n = w['a'][axis]
            if abs(n-w['b'][axis])>.002 or not .1 < direction*(n-terminal) < .7:
                continue
            a,b = sorted((w['a'][cross],w['b'][cross]))
            if a > lo+.04 or b < hi-.04:
                continue
            close = lambda n1,n2: abs(n1-n2)<.045
            if not any(close(c,terminal) and close(l,lo) and close(h,hi) for c,l,h in ink):
                continue
            edge = n+direction*t/2
            # Merge may retain thickness from a narrower neighboring pair.
            # Reject the repair if both reported faces actually span the exit.
            inner = n-direction*t/2
            if any(close(c,inner) and l<=lo+.04 and h>=hi-.04 for c,l,h in ink):
                continue
            if not any(close(c,edge) and (l<lo-.3 or h>hi+.3) for c,l,h in ink):
                continue
            bad.add(w['id'])
            pieces=[]
            for idx,(s,e) in enumerate(((a,lo),(hi,b))):
                if e-s<.08:
                    continue
                p,q=w['a'].copy(),w['b'].copy()
                p[cross],q[cross]=(s,e) if w['a'][cross]<w['b'][cross] else (e,s)
                pieces.append(dict(w,a=p,b=q,id=f"{w['id']}.exit{idx}"))
            replacements[w['id']]=pieces
    for wall in floor['walls']:
        if wall['id'] in protected:
            continue
        line=LineString([wall['a'],wall['b']])
        a,b=[x*rx+y*ry for x,y in line.coords]
        at=(a+b)/2
        # The lower drawing may show the upper flight overhead. Pairs of
        # consecutive riser marks in that bank become pitch-thick walls.
        overhead = (not upper and abs(a-b)<.02 and start<at<end and
                    abs(wall['t']-pitch)<.04 and
                    abs((at-start)/pitch % 1-.5)<.06 and bank.buffer(.03).covers(line))
        # Some CAD exports paint the projected treads as gray bands. In a
        # split plan, discard those only where the two-sheet count corroborates
        # the perpendicular run and the band is contained in its measured bay.
        projected = (not upper and stair.get('count_by_sheet') and
                     wall['src'].endswith(':fill') and not wall.get('exterior') and
                     abs(a-b)<.02 and start-.65<at<start+2*pitch and
                     abs(wall['t']-pitch)<.16 and bank.buffer(.30).covers(line))
        if overhead or projected or (line.intersection(core).length > .65*line.length and
                        line.intersection(clear).length > .92*line.length):
            bad.add(wall['id'])
    floor['walls'] = [piece for w in floor['walls']
                      for piece in replacements.get(w['id'], [] if w['id'] in bad else [w])]
    floor['openings'] = [o for o in floor['openings'] if o['wall'] not in bad]
    return bad


def preview_cap_faces(outline, openings):
    """Clip the provisional ceiling cap against witnessed stair openings."""
    rings = [Polygon(o['poly']) for o in openings if o.get('src')]
    if not rings:
        return None
    clipped = Polygon(outline).difference(unary_union(rings))
    encode = lambda ring: [list(p) for p in list(ring.coords)[:-1]]
    return [dict(poly=encode(p.exterior), holes=[encode(r) for r in p.interiors])
            for p in getattr(clipped, 'geoms', [clipped]) if isinstance(p, Polygon) and not p.is_empty]


def cut_room_void(floor, hole):
    """Subtract the void before room serialization; preserve actual islands and holes."""
    out=[]
    for r in floor['rooms']:
        cut=Polygon(r['poly'],r.get('holes',[])).difference(hole)
        pieces=sorted([p for p in getattr(cut,'geoms',[cut]) if isinstance(p,Polygon) and p.area>.01],
                      key=lambda p:-p.area)
        for i,p in enumerate(pieces):
            labels=[l['text'] for l in floor['labels'] if l['text'] in r['labels'] and p.covers(Point(l['at']))]
            encode=lambda ring:[[round(x,4),round(y,4)] for x,y in list(ring.coords)[:-1]]
            out.append(dict(r,id=r['id'] if not i else f"{r['id']}.{i}",labels=labels,poly=encode(p.exterior),
                            holes=[encode(h) for h in p.interiors],area_sf=round(p.area,1)))
    floor['rooms']=out
