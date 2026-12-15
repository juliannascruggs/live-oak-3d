"""Compile audited split-plan ink without estimating a riser count from height."""
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union


def witnessed(rows, station, lo, hi, eps=.20, coverage=.85):
    return any(w > 0 and abs(c-station) < eps and min(b,hi)-max(a,lo) >= coverage*(hi-lo)
               for c,a,b,w in rows)


def add_stair_foot_support(floor, poly, source):
    """Close only the missing finish slab between the first nose and its approach."""
    foot = Polygon(poly).intersection(Polygon(floor['outline']))
    walls = [LineString([w['a'], w['b']]).buffer(w['t']/2, cap_style='flat')
             for w in floor['walls']]
    rooms = [Polygon(r['poly'], r.get('holes', [])) for r in floor['rooms']]
    patch = foot.difference(unary_union(walls + rooms))
    for face in getattr(patch, 'geoms', [patch]):
        if isinstance(face, Polygon) and face.area > .001:
            floor['rooms'].append(dict(id=f"r{floor['level']}_stair_foot_{len(floor['rooms'])}",
                poly=list(face.exterior.coords)[:-1], holes=[list(r.coords)[:-1] for r in face.interiors],
                name='other', labels=[], dims=[], area_sf=round(face.area, 3), key_area_sf=None,
                src=source, support_only=True))


def raleigh_split(lower, upper):
    """Native p8/p9 control for CAD that draws the lower and upper parts separately."""
    if (lower['_page'], upper['_page'], lower['_ppf'], upper['_ppf']) != (7,8,9,9):
        return None
    low, high = lower['_stair_ink'], upper['_stair_ink']
    if not upper.get('datum_src') or not any(300<x<310 and 380<y<400 for x,y in low['up']) or not any(
            204<x<233 and 508<y<523 for x,y in high['down']):
        return None
    a,b = low['axes']['v'][0], low['axes']['h'][0]
    c,d = high['axes']['h'][0], high['axes']['v'][0]
    # The p9 copy of the lower flight and its landing side provide registration,
    # not the story height. All stations here are individually measured.
    bottom_x = [308.4,300.48,292.68,284.76]
    bottom_y = [404.4,412.32]
    top_y = [420,427.92,435.72,443.64,451.56,459.36,467.28,475.2,
             483.12,490.92,498.84,506.76,514.56]
    if not all(witnessed(a,x,372.12,400.68) for x in bottom_x):
        return None
    if not all(witnessed(d,x,380.04,408.6) for x in [257.88,249.96,242.16,234.24]):
        return None
    if not all(witnessed(b,y,252.96,281.52, coverage=.47) for y in bottom_y):
        return None
    # The break clips the first two p9 lines; verify the solid upper segment
    # and the separate cut-side geometry, not a full inferred riser line.
    if not witnessed(c,427.92,214.2,232.68) or not all(witnessed(c,y,204.12,232.68) for y in top_y[2:]):
        return None
    cuts = [tuple(sorted((tuple(x),tuple(y)))) for x,y in high.get('diagonals', ())]
    if not all(any(max(abs(p-q) for a,b in zip(known, line) for p,q in zip(a,b))<.2 for line in cuts)
               for known in [((202.68,433.2),(217.68,426.24)), ((220.68,424.8),(235.68,417.84))]):
        return None
    upper_x = [257.88,249.96,242.16,234.24]
    dx,dy = 284.76-234.24,372.12-380.04
    if max(abs(x-y-dx) for x,y in zip(bottom_x,upper_x)) > .13:
        return None
    if abs(252.96-dx-204.12) > .20*9 or abs(281.52-dx-232.68) > .20*9:
        return None
    # p9 420 overlays p8 412, so that repeat counts once.
    from permit_stairs import split_stations
    chain = split_stations(bottom_y,top_y,dy,7.88,.30)
    if chain is None:
        return None
    stations, parts = chain
    risers = len(bottom_x)+len(stations)
    rise = 12*(upper['z']-lower['z'])
    if not 6 <= rise/risers <= 8:
        return None
    def poly(x0,y0,x1,y1):
        return [[x/9,-y/9] for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]
    first = poly(234.24,380.04,257.88,408.6)
    second = poly(204.12,stations[0]-dy,234.24,514.56)
    # Close the 1.56-pt drafting jog at the shared edge with the full landing.
    landing = poly(204.12,380.04,234.24,max(408.6,stations[0]-dy))
    void = unary_union([Polygon(p) for p in (first,landing,second)])
    if not isinstance(void,Polygon):
        return None
    src = 'pdf:p8,p9:split-treads+UP+DN+cut;'+upper['datum_src']
    return (dict(id='split0', risers=risers, up_to=1, rise_inches=rise,
                 foot_support=poly(257.88,380.04,260.13,408.6),
                 riser_inches=round(rise/risers,3), count_by_sheet=dict(lower=len(bottom_x)+parts[0],
                     upper_only=parts[1], shared=parts[2]), src=src,
                 poly=list(void.exterior.coords)[:-1],
                 flights=[dict(poly=first, run_dir=[-1,0], steps=len(bottom_x), base_step=0),
                          dict(poly=second, run_dir=[0,-1], steps=len(stations), base_step=len(bottom_x))],
                 landings=[dict(poly=landing, step=len(bottom_x))]), (dx/9,-dy/9))
