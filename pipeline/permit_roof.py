"""Validation and reconstruction helpers for reviewed vector permit roof evidence."""
import math
import re
from itertools import combinations

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union


def area_diagram(page, ppf):
    """Pair story-specific area labels with closed vector boundaries and measured areas."""
    kinds = {'1ST FLOOR': 'conditioned', 'FIRST FLOOR': 'conditioned', 'LOWER FLOOR': 'conditioned',
             'GARAGE': 'garage', 'COVERED PORCH': 'covered_porch', 'UNCOVERED PATIO': 'uncovered_patio',
             '2ND FLOOR': 'upper_conditioned', 'SECOND FLOOR': 'upper_conditioned', 'BALCONY': 'balcony'}
    polygons = {}
    for path in page.get_drawings():
        segments = [LineString([tuple(a), tuple(b)]) for k,*pts in path['items'] if k == 'l' for a,b in [pts]]
        polygons.update({p.wkb: p for p in polygonize(segments) if p.is_valid})
        for k,r,*_ in path['items']:
            if k in ('qu', 're'):
                p = Polygon([tuple(r.ul), tuple(r.ur), tuple(r.lr), tuple(r.ll)]) if k == 'qu' else Polygon([tuple(r.tl), tuple(r.tr), tuple(r.br), tuple(r.bl)])
                if p.is_valid:
                    polygons[p.wkb] = p
    rows = []
    for x,y,u,v,text,*_ in page.get_text('blocks'):
        match = re.fullmatch(r'(.+?)\s+([\d,]+)\s+SF', ' '.join(text.upper().split()))
        if not match or match[1] not in kinds:
            continue
        written = int(match[2].replace(',', ''))
        point = Point((x+u)/2, (y+v)/2)
        matches = [p for p in polygons.values() if abs(p.area/ppf**2-written) <= 2]
        candidates = [p for p in matches if p.covers(point)]
        if not candidates:
            # Leadered labels may sit just outside the diagram. Require a
            # unique area match in the immediate vicinity; never use a remote
            # same-sized hatch elsewhere on the sheet.
            candidates = [p for p in matches if p.distance(point) < 17 * ppf]
        unique = []
        for poly in sorted(candidates, key=lambda p: abs(p.area/ppf**2-written)):
            if not any(poly.symmetric_difference(p).area/ppf**2 < 1 for p in unique):
                unique.append(poly)
        # CAD commonly puts area text outside its polygon with a leader.
        # Preserve the written row even when a unique vector match isn't found.
        poly = unique[0] if len(unique)==1 else None
        rows.append(dict(kind=kinds[match[1]], written_sqft=written,
                         measured_sqft=round(poly.area/ppf**2,2) if poly is not None else None,
                         outline=list(poly.exterior.coords)[:-1] if poly is not None else None,
                         src=f'pdf:p{page.number+1}:area diagram:{match[1]}'))
    return rows


def plane(vertices):
    """Return dz/dx, dz/dy, intercept for a nonvertical polygon."""
    x,y,z = vertices[0]
    for (u,v,w),(p,q,r) in combinations(vertices[1:],2):
        det=(u-x)*(q-y)-(p-x)*(v-y)
        if abs(det)>1e-8:
            gx=((w-z)*(q-y)-(r-z)*(v-y))/det
            gy=((u-x)*(r-z)-(p-x)*(w-z))/det
            return gx,gy,z-gx*x-gy*y
    raise ValueError('degenerate roof facet')


def height(eq, p):
    return eq[0]*p[0]+eq[1]*p[1]+eq[2]


def roof_fragments(facets, *, supported=(), step_seams=(), tolerance=1/12):
    """Find isolated skins; independently wall-supported canopies are explicit roots."""
    shapes = [(Polygon([(x,y) for x,y,_ in f['vertices']]), plane(f['vertices'])) for f in facets]
    if not shapes:
        return []
    linked = {0, *supported}
    edges = [set() for _ in shapes]
    steps = unary_union([LineString(s) for s in step_seams]).buffer(.001)
    for (i,(a,ap)),(j,(b,bp)) in combinations(enumerate(shapes),2):
        common = a.boundary.intersection(b.boundary)
        for edge in getattr(common,'geoms',[common]):
            if edge.geom_type!='LineString' or edge.length<tolerance:
                continue
            if steps.covers(edge) or all(abs(height(ap,p)-height(bp,p)) <= tolerance for p in edge.coords):
                edges[i].add(j)
                edges[j].add(i)
    queue = list(linked)
    while queue:
        for neighbor in edges[queue.pop()] - linked:
            linked.add(neighbor)
            queue.append(neighbor)
    return [f"{f.get('name',i)}: detached roof facet" for i,f in enumerate(facets) if i not in linked]


def check_shell(footprint, facets, walls=(), ridge_controls=(), *, step_seams=(), tolerance=1/12):
    """Check geometry against an independent projected outline and elevation controls.

    Designed tier breaks are explicit line segments, never inferred from height gaps.
    A wall polygon's last edge chain (vertices after the first two) is its roof contact.
    """
    errors, valid = [], []
    expected = footprint if isinstance(footprint, Polygon) else Polygon(footprint)
    if not expected.is_valid or expected.area < tolerance**2:
        return ['invalid coverage control']
    for i, f in enumerate(facets):
        v=f['vertices']; poly=Polygon([(x,y) for x,y,z in v]); eq=plane(v) if poly.is_valid else None
        if not eq or not f.get('src') or not all(math.isfinite(c) for p in v for c in p):
            errors.append(f'facet {i}: invalid'); continue
        if max(abs(p[2]-height(eq,p)) for p in v) > .005:
            errors.append(f'facet {i}: nonplanar')
        if 'pitch' in f and abs(math.hypot(*eq[:2])-f['pitch']) > .01:
            errors.append(f'facet {i}: pitch mismatch')
        valid.append((poly,eq))
    merged=unary_union([p for p,_ in valid]); delta=expected.symmetric_difference(merged)
    if merged.is_empty or merged.geom_type != 'Polygon' or delta.area > tolerance**2 or expected.boundary.hausdorff_distance(merged.boundary)>tolerance:
        errors.append(f'coverage: {delta.area:.3f} sq ft unmatched or disconnected')
    steps = unary_union([LineString(s) for s in step_seams])
    for (i,(a,eq)),(j,(b,other)) in combinations(enumerate(valid),2):
        common=a.intersection(b)
        if common.area > .001:
            errors.append(f'facets {i}/{j}: overlap')
        if common.length <= .001 or common.area > .001:
            continue
        for edge in getattr(common,'geoms',[common]):
            if edge.geom_type != 'LineString' or edge.length < .001:
                continue
            if not steps.is_empty and steps.buffer(.005).covers(edge):
                continue
            if any(abs(height(eq,p)-height(other,p))>tolerance for p in edge.coords):
                errors.append(f'facets {i}/{j}: seam gap')
    def at(p):
        return [height(eq,p) for poly,eq in valid if poly.buffer(.0001).covers(Point(p[:2]))]
    for i, wall in enumerate(walls):
        upper=wall['vertices'][2:]
        samples=list(upper)
        for a,b in zip(upper,upper[1:]):
            samples.extend(tuple(x+(y-x)*k/8 for x,y in zip(a,b)) for k in range(1,8))
        if wall.get('name') == 'Roof tier wall':
            a,b = wall['vertices'][:2]
            samples.extend(tuple(x+(y-x)*k/8 for x,y in zip(a,b)) for k in range(9))
        if not wall.get('src') or any(not (heights:=at(p)) or min(abs(p[2]-z) for z in heights)>tolerance for p in samples):
            errors.append(f'wall {i}: wall contact')
    for p in ridge_controls:
        if not (heights:=at(p)) or abs(p[2]-max(heights)) > .25:
            errors.append(f'ridge control: {p}')
    return errors
