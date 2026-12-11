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
