"""Finish the exposed eaves of a reviewed roof without moving the roof skin."""
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon
from shapely.ops import unary_union
from permit_roof import height, plane


def polygon_parts(g):
    return [p for p in getattr(g, 'geoms', [g]) if p.geom_type=='Polygon' and p.area>1e-6]


def lines(g):
    if g.geom_type in ('LineString','LinearRing'):
        if not g.is_empty:
            yield g
    else:
        for part in getattr(g, 'geoms', []):
            yield from lines(part)


def finish_eaves(facets, envelopes, depth, src):
    """Use the outer boundary, not triangulation edges, hips or skylight perimeters."""
    shapes=[Polygon([p[:2] for p in f['vertices']]) for f in facets]
    outer=unary_union(shapes).boundary
    fascia, soffits = [], []
    for f,shape in zip(facets,shapes):
        if f.get('material')=='glass':
            continue
        eq = plane(f['vertices'])
        source = f"{f['src']}; {src}"
        z = lambda p: height(eq,p)
        for edge in lines(shape.boundary.intersection(outer)):
            for a,b in zip(edge.coords, list(edge.coords)[1:]):
                if a==b: continue
                fascia.append(dict(name='Permit fascia', material='metal_black', src=source,
                                   vertices=[(*a,z(a)-depth),(*b,z(b)-depth),(*b,z(b)),(*a,z(a))]))
        # A pitched underside terminates at the verified wall envelope. No
        # added overhang, and no soffit faces across skylight glazing.
        for part in polygon_parts(shape.difference(envelopes[f['wall_level']])):
            pieces = polygon_parts(constrained_delaunay_triangles(part)) if part.interiors else [part]
            for p in pieces:
                soffits.append(dict(name='Permit soffit', kind='roof-detail', material='stucco_white', src=source,
                                    wall_level=f['wall_level'],
                                    vertices=[(*a,z(a)-depth) for a in list(p.exterior.coords)[:-1]]))
    return fascia, soffits
