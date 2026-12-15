"""Derive a retained partition's top from a reviewed stair-over-wall crossing."""
from math import hypot

from shapely.geometry import Polygon, box


def clip_under_stair(floor, upper, stair, wall, flight, source):
    """Cut only the overlap in wall station coordinates; leave plan faces intact.

    Selection requires source evidence outside this geometry routine. A plan
    overlap alone cannot distinguish a wall under the flight from a bad fit.
    Use the lowest tread over each span (including the full wall thickness),
    with a provisional 10-inch structure allowance, not a measured soffit.
    """
    if (not source or not upper.get('stair_openings') or wall.get('exterior')
            or any(o['wall'] == wall['id'] for o in floor['openings'])):
        return False
    ax, ay = wall['a']
    bx, by = wall['b']
    length = hypot(bx-ax, by-ay)
    if length < .001 or flight['steps'] < 2:
        return False
    ux, uy = (bx-ax)/length, (by-ay)/length
    rx, ry = flight['run_dir']
    # Current source evidence is for transverse crossings, not wall-top
    # changes on longitudinal sidewalls or at the terminal landing.
    if abs(ux*rx + uy*ry) > .1:
        return False
    bank = Polygon(flight['poly'])
    base = stair.get('base_offset', 0)
    rise = (upper['z'] - floor['z'] - base) / stair['risers']
    if rise <= 0:
        return False
    half = wall['t']/2
    def world(s, t):
        return ax + ux*s - uy*t, ay + uy*s + ux*t
    def local(x, y):
        return (x-ax)*ux + (y-ay)*uy, -(x-ax)*uy + (y-ay)*ux
    band = Polygon([world(s,t) for s,t in ((0,-half),(length,-half),(length,half),(0,half))])
    crossing = bank.intersection(band)
    if crossing.area < .05:
        return False
    xy = list(crossing.exterior.coords)
    n = [local(x,y)[1] for x,y in xy]
    if min(n) > -half+.002 or max(n) < half-.002:
        return False
    start, end = (fn(local(x,y)[0] for x,y in xy) for fn in (min,max))
    # Do not change a segment which only grazes the start/end of the flight.
    stations = [x*rx+y*ry for x,y in flight['poly']]
    lo, hi = min(stations), max(stations)
    at = [x*rx+y*ry for x,y in xy]
    if min(at) <= lo+.01 or max(at) >= hi-.01:
        return False
    pitch = (hi-lo)/(flight['steps']-1)
    # Conservatively use the lowest tread covering the crossing. At an
    # exactly transverse wall this is constant across its entire cut span.
    bottom_step = int((min(at)-lo)/pitch) + flight['base_step'] + 1
    cap = base + bottom_step*rise - 10/12
    if not .1 < cap < floor['ceiling']:
        return False
    wall['under_stair'] = [dict(start=round(max(0,start),5), end=round(min(length,end),5),
                               top=round(cap,5), src=source)]
    return True


def apply_reviewed_under_stair(lower, upper, stair):
    """Raleigh review: p8 projected nosings on both sides of the fill, p9 bank.

    The compiler calls this only for the exact revision-pinned p8/p9 split
    assembly. Bind the partition to its native fill, not an unstable wall ID.
    """
    ox, oy = lower['_org']
    ppf = lower['_ppf']
    def matches(w):
        if w['src'] != 'pdf:p8:fill':
            return False
        x = sorted((p[0]+ox)*ppf for p in (w['a'], w['b']))
        y = [-(p[1]+oy)*ppf for p in (w['a'], w['b'])]
        return max(abs(x[0]-146.40), abs(x[1]-283.44),
                   *(abs(v-440.46) for v in y), abs(w['t']*ppf-4.20)) < .03
    walls = [w for w in lower['walls'] if matches(w)]
    if len(walls) == 1:
        return clip_under_stair(lower, upper, stair, walls[0], stair['flights'][1],
                                'pdf:p8:projected-nosings-over-fill;p9:matching-bank;under-stair-preview')
    return False
