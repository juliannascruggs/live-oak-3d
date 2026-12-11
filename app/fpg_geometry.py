"""Geometry operations on measured Floor Plan Graphics source linework (inches)."""
from collections import defaultdict
from math import ceil, floor, hypot


def registration(floors, radius=72, tolerance=.55, min_overlap=12):
    """Exhaustively score ±radius inches; count overlapping collinear wall faces.

    Only source-classified wall faces enter this function (never dimension lines,
    furniture or treads). Length breaks ties between equal match counts.
    """
    def axes(lines):
        for a, b in lines:
            for axis in (0, 1):
                if abs(a[axis] - b[axis]) < .01:
                    lo, hi = sorted([a[1-axis], b[1-axis]])
                    yield axis, (a[axis]+b[axis])/2, lo, hi
    pairs = defaultdict(list)
    for axis, c, a, b in axes(floors[0]):
        for other, C, A, B in axes(floors[1]):
            if axis != other or abs(c-C) > radius+tolerance:
                continue
            for delta in range(ceil(c-C-tolerance), floor(c-C+tolerance)+1):
                if abs(c-C-delta) <= tolerance:
                    pairs[axis, delta].append((a,b,A,B))
    overlaps = {}
    for (axis, delta), spans in pairs.items():
        for shift in range(-radius, radius+1):
            lengths = [min(b,B+shift)-max(a,A+shift) for a,b,A,B in spans]
            keep = [v for v in lengths if v >= min_overlap-.001]
            overlaps[axis,delta,shift] = (len(keep),sum(keep))

    def score(x,z):
        a,b = overlaps.get((0,x,z),(0,0))
        c,d = overlaps.get((1,z,x),(0,0))
        return a+c,round((b+d)/12,4)

    x,z = max(((x,z) for x in range(-radius,radius+1) for z in range(-radius,radius+1)),
              key=lambda p: (*score(*p), -hypot(*p)))
    def report(x,z):
        count, length = score(x,z)
        return dict(shiftIn=[x,z],count=count,overlapFt=length)
    return dict(applied=report(x,z),original=report(0,0),radiusIn=radius,
                toleranceIn=tolerance,minOverlapIn=min_overlap)


def jamb_openings(walls, jambs):
    """Match paired span marks to their actual, parallel wall faces."""
    matches = []
    for i, (source, a, b) in enumerate(jambs):
        for other, c, d in jambs[i+1:]:
            for axis in (0,1):
                p = 1-axis
                span = sorted([a[p], b[p]])
                if 16 <= span[1]-span[0] <= 72 and all(abs(u-v)<.01 for u,v in zip(span,sorted([c[p],d[p]]))) and abs(a[axis]-b[axis])+abs(c[axis]-d[axis])<.01 and 1 <= abs(a[axis]-c[axis]) <= 14:
                    faces = sorted([a[axis], c[axis]])
                    for wall in walls:
                        A,B = wall['ends']
                        if abs(A[axis]-B[axis])>.01:
                            continue
                        center = (sum(faces)/2)
                        if abs(A[axis]-center)>.02 or abs(wall['thickness']-(faces[1]-faces[0]))>.02:
                            continue
                        lower,upper = sorted([A[p],B[p]])
                        if lower-.01 <= span[0] and span[1] <= upper+.01:
                            start = span[0]-A[p] if B[p]>A[p] else A[p]-span[1]
                            matches.append(dict(wall=wall['handle'], source=[source,other], startIn=round(start,6), widthIn=round(span[1]-span[0],6), sillIn=0, headIn=84, angle=0))
    return matches


def exterior_spans(a, b, depth, lines, tolerance=.02):
    """Extract full-wall symbols or paired wall gaps, in facade-local inches.

    Input coordinates are feet; interior is to the right of directed a→b.
    Colored furniture lines merely near a wall are not an opening symbol.
    """
    length = hypot(b[0]-a[0], b[1]-a[1])
    if not length or not depth:
        return []
    ux, uz = ((y-x)/length for x,y in zip(a,b))
    length, depth = length*12, depth*12
    def point(p):
        x,z = p[0]-a[0],p[1]-a[1]
        return round(12*(x*ux+z*uz), 4), round(12*(x*uz-z*ux), 4)
    faces = [{}, {}]
    jambs = {}
    for handle, color, p, q in lines:
        (s,n),(t,m) = point(p),point(q)
        lo,hi = sorted((s,t))
        if abs(s-t)<=tolerance and abs(min(n,m))<=tolerance and abs(max(n,m)-depth)<=tolerance:
            jambs.setdefault(s,[]).append((color,handle))
        if abs(m-n)>tolerance or hi-lo<=tolerance:
            continue
        for i, offset in enumerate((0,depth)):
            if abs((n+m)/2-offset)<=tolerance:
                faces[i].setdefault(color,[]).append((lo,hi,handle))
    def near(x,y): return abs(x-y)<=tolerance
    def jamb(s, colors):
        return next((h for u,marks in jambs.items() if near(s,u) for color,h in marks if color in colors),None)
    def valid(lo,hi): return 0<=lo<hi<=length+tolerance
    def make(lo,hi,outer,inner,color):
        return dict(startIn=lo,widthIn=round(hi-lo,4),mark=outer,inside=inner,color=color)
    spans = {}
    for color in (4,13,255):
        for lo,hi,outer in faces[0].get(color,[]):
            if not valid(lo,hi) or not all(jamb(s,{color,0}) for s in (lo,hi)):
                continue
            inner = next((h for u,v,h in faces[1].get(color,[]) if near(lo,u) and near(hi,v)),None)
            if inner:
                spans[lo,hi] = make(lo,hi,outer,inner,color)
    def gaps(lines):
        merged = []
        for lo,hi,_ in sorted(lines):
            if merged and lo<=merged[-1][1]+tolerance:
                merged[-1][1] = max(hi,merged[-1][1])
            else:
                merged.append([lo,hi])
        return [(b,c) for (_,b),(c,_) in zip(merged,merged[1:])]
    inside_gaps = gaps(faces[1].get(0,[]))
    for lo,hi in gaps(faces[0].get(0,[])):
        if (lo,hi) not in spans and valid(lo,hi) and any(near(lo,u) and near(hi,v) for u,v in inside_gaps):
            first,last = jamb(lo,{0}),jamb(hi,{0})
            if first and last:
                spans[lo,hi] = make(lo,hi,first,last,0)
    return [spans[key] for key in sorted(spans)]


def tread_lines(lines, axis):
    """Deduplicate shared cell edges; keep cross-lines, sorted by station."""
    p = 1-axis
    unique = {}
    for handle,a,b in lines:
        if abs(a[axis]-b[axis])<.001:
            unique.setdefault((round(a[axis],6),*sorted([a[p],b[p]])),handle)
    stations = sorted(unique)
    if len(stations)<2 or len({s[1:] for s in stations})!=1:
        raise ValueError(f'Invalid stair treads: {stations}')
    return [(s,unique[(s,lo,hi)]) for s,lo,hi in stations], stations[0][1:]
