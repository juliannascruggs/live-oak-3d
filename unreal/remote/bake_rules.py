"""House-independent lightmap rules (also usable without Blender)."""
from math import ceil, floor, isfinite


def ceiling_fill_power(lumens, normal_z, distance_m):
    """Bound invisible room fill and reject upward-facing or too-near hits."""
    if any(type(v) not in (int, float) or not isfinite(v) for v in (lumens, normal_z, distance_m)):
        return None
    if 0 < lumens <= 1500 and normal_z <= -.8 and .3 <= distance_m <= 3.5:
        return lumens / 35
    return None


def atlas_layer(chain):
    if any(n == 'roof' or 'Sloped roof and parapet' in n for n in chain):
        return 'roof'
    if any(n in ('Upper floor', 'floor1', 'floor2') for n in chain):
        return 'upper'
    if any(n in ('Ground floor', 'floor0') for n in chain):
        return 'ground'
    return 'site'


def missing_triangles(triangles, resolution):
    """Return triangle IDs with no covered texel center (not a brightness test)."""
    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def covered(points):
        a, b, c = [(x*resolution-.5, y*resolution-.5) for x,y in points]
        area = cross(a,b,c)
        if abs(area) < 1e-10:
            return False
        if area < 0:
            b,c = c,b
        for y in range(max(0,ceil(min(a[1],b[1],c[1]))), min(resolution-1,floor(max(a[1],b[1],c[1])))+1):
            lo,hi = 0,resolution-1
            for p,q in ((a,b),(b,c),(c,a)):
                dx,dy = q[0]-p[0],q[1]-p[1]
                if dy == 0:
                    if dx*(y-p[1]) < 0:
                        break
                else:
                    x = p[0]+dx*(y-p[1])/dy
                    if dy < 0: lo=max(lo,ceil(x))
                    else: hi=min(hi,floor(x))
            else:
                if lo <= hi:
                    return True
        return False
    return {identifier for identifier,points in triangles if not covered(points)}
