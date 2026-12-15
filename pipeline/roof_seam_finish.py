"""Close narrow, bounded drafting cracks in a covered permit roof."""
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon
from shapely.ops import unary_union

from permit_roof import height, plane

# Registration/rounding slivers only; never fill an exterior notch or a
# real roof opening, and never bridge unlike elevations with a sloped patch.
MAX_WIDTH = .02  # ft
MAX_HEIGHT_DELTA = .01  # ft


def seam_infill(facets):
    shapes = [Polygon([p[:2] for p in f['vertices']]) for f in facets]
    assembly = unary_union(shapes)
    # A sub-precision hole can disappear when noded with the other patches.
    # It is not a renderable mesh and does not need its own triangle.
    patches = []
    for part in getattr(assembly, 'geoms', [assembly]):
        for ring in part.interiors:
            crack = Polygon(ring)
            if (crack.area < 1e-8 or
                crack.minimum_rotated_rectangle.minimum_clearance > MAX_WIDTH):
                continue
            bounds = crack.boundary
            bordering = [(i, shape.boundary.intersection(bounds.buffer(1e-7)).length)
                         for i, shape in enumerate(shapes)]
            bordering = [(i, span) for i, span in bordering if span > MAX_WIDTH]
            if len(bordering) < 2 or any(facets[i].get('material') == 'glass' for i,_ in bordering):
                continue
            # For a narrow plan crack astride a vertical tier joint, the
            # low skin closes the bottom; the tier return remains intact.
            xy = list(ring.coords)[:-1]
            hosts = [(i, plane(facets[i]['vertices']), span) for i,span in bordering]
            center = crack.representative_point().coords[0]
            low = min(hosts, key=lambda row:height(row[1], center))[1]
            hosts = [row for row in hosts if abs(height(row[1],center)-height(low,center)) <= MAX_HEIGHT_DELTA]
            i, eq, _ = max(hosts,key=lambda row:row[2])
            if any(abs(height(eq,p)-height(other,p)) > MAX_HEIGHT_DELTA
                   for _,other,_ in hosts for p in xy):
                continue
            f = facets[i]
            source = '; '.join(dict.fromkeys(facets[k]['src'] for k,_ in bordering))
            for tri in constrained_delaunay_triangles(crack).geoms:
                if tri.area < 1e-8:
                    continue
                pts = list(tri.exterior.coords)[:-1]
                patches.append(dict(name='Roof seam infill', src=f'{source}; registered drafting seam',
                                    material=f.get('material','roof'), wall_level=f['wall_level'],
                                    vertices=[(*p,height(eq,p)) for p in pts]))
    return patches
